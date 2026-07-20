"""
AnalysisService — main pipeline orchestrator (v2).

Revised pipeline (10 steps):
  run() →
    1. Load recipes from disk
    2. Generate embeddings
    3. Store vectors (FAISS)
    4. Build similarity graph (all-pairs cosine)
    5. HDBSCAN cluster
    6. Build ClusterObjects (taxonomy + confidence + Gemini strategy)
    7. Brand analysis (per-brand + multi-brand + overlap matrix)
    8. Brand playbook (Gemini)
    9. Executive summary (Gemini, fallback on quota)
   10. Dashboard aggregation (pure Python)
   11. Persist to disk

Designed for synchronous execution (fast for small datasets).
Each step is an isolated method — any step can be converted to an async
background task without touching the service implementations.
"""
import json
import logging
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ..models.analysis import AnalysisResult, AnalysisStatus, BrandPlaybook
from ..models.cluster import ClusterObject, RepresentativeAd, SimilarityStatistics, ClusterMarketingReport, ClusterQualityMetrics
from ..models.recipe import CreativeRecipe
from ..clustering.confidence import compute_confidence, compute_quality_metrics
from .loader import load_recipes

from ..embedding.service import embed
from ..vector_store.service import VectorStore
from ..similarity.service import build_similarity_graph, build_cross_brand_similarity_matrix
from ..clustering.service import (
    cluster_recipes, dominant_taxonomy_values, dominant_taxonomy_single,
    common_recipe_flow, recipe_hash_frequency, intra_cluster_similarity,
)
from ..clustering.confidence import compute_confidence
from ..strategy_generation.service import generate_strategy
from ..brand_analysis.service import build_brand_insights, build_multi_brand_insights
from ..brand_playbook.service import generate_playbook
from ..dashboard.aggregator import build_dashboard
from ..summary.service import generate_executive_summary

logger = logging.getLogger("intelligence_engine.analysis_service")

ANALYSES_DIR = Path(__file__).parent.parent / "data" / "analyses"
ANALYSES_DIR.mkdir(parents=True, exist_ok=True)

# ── Storage root for thumbnails ───────────────────────────────────────────────
_STORAGE_ROOT = Path(__file__).parent.parent.parent / "collector_agent" / "storage" / "brands"


class AnalysisService:
    """
    Orchestrates the full Creative Intelligence pipeline (v2).

    Usage:
        service = AnalysisService(brands=["nike", "samsung"])
        result = service.run()
    """

    def __init__(self, brands: List[str], analysis_id: Optional[str] = None):
        self.brands = brands
        self.analysis_id = analysis_id or str(uuid.uuid4())
        self.result = AnalysisResult(
            analysis_id=self.analysis_id,
            brands_analyzed=brands,
            created_at=_now(),
        )

    # ── Public entry point ────────────────────────────────────────────────────

    def run(self) -> AnalysisResult:
        logger.info(f"[AnalysisService] START | id={self.analysis_id} | brands={self.brands}")
        self.result.status = AnalysisStatus.RUNNING

        try:
            # Step 1 — Load
            recipes = self._step_load()
            if not recipes:
                return self._fail("No valid recipes found for the selected brands.")

            # Step 2 — Embed
            vectors, valid_recipes, incomplete_recipes = self._step_embed(recipes)

            clusters = []
            if len(valid_recipes) > 0:
                # Step 3 — Store vectors
                store = self._step_store(vectors, valid_recipes)

                # Step 4 — Similarity graph
                sim_graph, overlap_matrix, cross_sim = self._step_similarity(
                    vectors, valid_recipes
                )
                self.result.similarity_graph = sim_graph

                # Step 5 — HDBSCAN cluster
                labels, centroids, cluster_map, probabilities = self._step_cluster(
                    valid_recipes, vectors
                )

                # Step 6 — Build ClusterObjects
                clusters = self._step_build_clusters(
                    valid_recipes, vectors, labels, centroids, cluster_map, probabilities, sim_graph
                )
            else:
                self.result.similarity_graph = {"nodes": [], "links": []}
                overlap_matrix = {}
                cross_sim = 0.0

            # Step 6b — Build Incomplete/Uncategorized Cluster if any exist
            if len(incomplete_recipes) > 0:
                incomplete_cluster = self._build_incomplete_cluster(incomplete_recipes, len(recipes))
                clusters.append(incomplete_cluster)

            self.result.clusters = clusters

            # Step 7 — Brand analysis
            brand_insights = build_brand_insights(valid_recipes, clusters, vectors)
            multi_insight = build_multi_brand_insights(
                valid_recipes, clusters, brand_insights, cross_sim, overlap_matrix
            )
            self.result.brand_insights = brand_insights
            self.result.multi_brand_insights = multi_insight

            # Step 8 — Brand playbook
            real_clusters = [c for c in clusters if not c.is_noise_cluster and c.cluster_id != "incomplete"]
            playbook_data = generate_playbook(
                total_ads=len(valid_recipes),
                top_clusters=real_clusters,
                top_hooks=multi_insight.dominant_hooks,
                top_frameworks=multi_insight.dominant_frameworks,
                top_psychology=multi_insight.dominant_psychology,
                top_visual_styles=_aggregate_visual(clusters),
                top_ctas=multi_insight.dominant_cta,
                dominant_recipe=multi_insight.dominant_recipe,
            )
            self.result.brand_playbook = BrandPlaybook(**playbook_data)

            # Step 9 — Executive summary
            self.result.executive_summary = generate_executive_summary(
                brands=self.brands,
                total_ads=len(valid_recipes),
                clusters=real_clusters,
                multi_brand_insights=multi_insight,
            )

            # Step 10 — Dashboard aggregation
            self.result.dashboard = build_dashboard(self.result)
            self.result.status = AnalysisStatus.COMPLETED

        except Exception as e:
            logger.exception(f"[AnalysisService] FAILED: {e}")
            return self._fail(str(e))

        return self._finalize()

    # ── Pipeline steps ────────────────────────────────────────────────────────

    def _step_load(self) -> List[CreativeRecipe]:
        logger.info("[Pipeline] Step 1: Load recipes")
        recipes = load_recipes(self.brands)
        self.result.total_ads = len(recipes)
        return recipes

    def _step_embed(self, recipes: List[CreativeRecipe]):
        logger.info("[Pipeline] Step 2: Generate embeddings")
        valid = [r for r in recipes if not getattr(r, "is_incomplete", False) and r.has_usable_embedding()]
        incomplete = [r for r in recipes if r not in valid]
        self.result.ads_skipped = len(incomplete)
        self.result.ads_embedded = len(valid)

        reasons = Counter()
        for r in incomplete:
            err = r.full_raw.get("error", "no_embedding") if hasattr(r, "full_raw") and isinstance(r.full_raw, dict) else "no_embedding"
            reasons[err] += 1
        self.result.skipped_reasons = dict(reasons)

        if len(incomplete) > 0:
            logger.warning(f"[Pipeline] Found {len(incomplete)} incomplete ads — failure breakdown: {dict(reasons)}")
        
        if len(valid) > 0:
            vectors = embed([r.embedding_text for r in valid])
        else:
            vectors = np.empty((0, 384), dtype=np.float32)
        return vectors, valid, incomplete

    def _step_store(self, vectors: np.ndarray, recipes: List[CreativeRecipe]) -> VectorStore:
        logger.info("[Pipeline] Step 3: Store vectors")
        store = VectorStore(dim=vectors.shape[1])
        ids = [r.ad_id or f"ad_{i}" for i, r in enumerate(recipes)]
        store.add(vectors, ids)
        store.save(self.analysis_id)
        return store

    def _step_similarity(self, vectors: np.ndarray, recipes: List[CreativeRecipe]):
        logger.info("[Pipeline] Step 4: Build similarity graph")
        ad_ids = [r.ad_id or "" for r in recipes]
        brands  = [r.brand for r in recipes]
        hashes  = [r.recipe_hash for r in recipes]
        thumbs  = [self._resolve_thumbnail(r) for r in recipes]
        strat_names = [""] * len(recipes)   # filled after clustering

        sim_graph = build_similarity_graph(
            vectors=vectors, ad_ids=ad_ids, brands=brands,
            recipe_hashes=hashes, thumbnails=thumbs, strategy_names=strat_names,
        )
        overlap_matrix = build_cross_brand_similarity_matrix(vectors, brands)
        cross_sim = _mean_off_diagonal(vectors)
        return sim_graph, overlap_matrix, cross_sim

    def _step_cluster(self, recipes, vectors):
        logger.info("[Pipeline] Step 5: HDBSCAN cluster")
        return cluster_recipes(recipes, vectors)

    def _step_build_clusters(
        self,
        recipes: List[CreativeRecipe],
        vectors: np.ndarray,
        labels: np.ndarray,
        centroids: np.ndarray,
        cluster_map: Dict[int, List[int]],
        probabilities: np.ndarray,
        sim_graph: Dict,
    ) -> List[ClusterObject]:
        logger.info("[Pipeline] Step 6: Build cluster objects")
        total = len(recipes)
        clusters: List[ClusterObject] = []

        for cid, member_indices in cluster_map.items():
            if not member_indices:
                continue

            is_noise = (cid == -1)

            # ── Taxonomy dominance ────────────────────────────────────────────
            dom_framework = dominant_taxonomy_single(recipes, member_indices, "creative_framework")
            dom_hook      = dominant_taxonomy_single(recipes, member_indices, "hook_type")
            dom_psychology= dominant_taxonomy_values(recipes, member_indices, "psychological_triggers")
            dom_emotion   = dominant_taxonomy_single(recipes, member_indices, "primary_emotion")
            dom_visual    = dominant_taxonomy_values(recipes, member_indices, "visual_style")
            dom_cta       = dominant_taxonomy_single(recipes, member_indices, "cta_strategy")
            recipe_flow   = common_recipe_flow(recipes, member_indices)
            hash_freq     = recipe_hash_frequency(recipes, member_indices)
            dom_features  = recipes[member_indices[0]].dominant_features if member_indices else []

            # ── Modal fingerprint ─────────────────────────────────────────────
            all_tags: List[str] = []
            for idx in member_indices:
                all_tags.extend(recipes[idx].recipe_fingerprint)
            modal_fingerprint = [t for t, _ in Counter(all_tags).most_common(8)]

            # ── Intra-cluster similarity ───────────────────────────────────────
            sim_mean, sim_min, sim_max = intra_cluster_similarity(vectors, member_indices)

            # ── Centroid (for noise cluster, use mean of members) ─────────────
            if cid >= 0 and cid < len(centroids):
                centroid_vec = centroids[cid]
            else:
                centroid_vec = vectors[member_indices].mean(axis=0).astype(np.float32)

            centroid_norm = np.linalg.norm(centroid_vec)
            centroid_unit = (centroid_vec / centroid_norm) if centroid_norm > 1e-6 else centroid_vec

            # ── Confidence score ──────────────────────────────────────────────
            confidence, sim_stats = compute_confidence(
                vectors=vectors, member_indices=member_indices,
                recipes=recipes, hdbscan_probabilities=probabilities,
                sim_mean=sim_mean, sim_min=sim_min, sim_max=sim_max,
            )

            # ── All ads sorted by similarity (for full verification grid) ─────
            centroid_q = centroid_unit.reshape(1, -1)
            member_vecs = vectors[member_indices]
            sims = (member_vecs @ centroid_q.T).flatten()
            sorted_pairs = sorted(zip(member_indices, sims), key=lambda x: -x[1])
            all_ads = [
                RepresentativeAd(
                    ad_id=recipes[idx].ad_id,
                    brand=recipes[idx].brand,
                    similarity_to_centroid=round(float(sim), 4),
                    recipe_hash=recipes[idx].recipe_hash,
                    thumbnail=self._resolve_thumbnail(recipes[idx]),
                    creative_recipe={
                        "dominant_framework": recipes[idx].get_taxonomy_value("creative_framework") or "Unknown",
                        "dominant_hook": recipes[idx].get_taxonomy_value("hook_type") or "Unknown",
                        "dominant_psychology": recipes[idx].get_taxonomy_value("psychological_triggers") or [],
                        "dominant_emotion": recipes[idx].get_taxonomy_value("primary_emotion") or "Unknown",
                        "dominant_cta": recipes[idx].get_taxonomy_value("cta_strategy") or "Unknown",
                        "recipe_flow": [s.get("stage", "") for s in recipes[idx].recipe_flow if s.get("stage")],
                    },
                )
                for idx, sim in sorted_pairs   # every member, not just top 3
            ]
            rep_ads = all_ads[:3]  # top-3 for cluster card thumbnail strip


            brands_in_cluster = sorted(set(recipes[idx].brand for idx in member_indices))
            member_summaries = [recipes[idx].recipe_summary for idx in member_indices if recipes[idx].recipe_summary]
            ad_copy_snippets = [
                recipes[idx].taxonomy_raw.get("copy") or recipes[idx].full_raw.get("copy", "")
                for idx in member_indices
            ]

            # ── Quality metrics evaluation ────────────────────────────────────
            q_metrics = compute_quality_metrics(
                vectors=vectors, member_indices=member_indices,
                recipes=recipes, centroids=centroids, cluster_id=cid,
                sim_mean=sim_mean, dom_framework=dom_framework,
                dom_hook=dom_hook, dom_cta=dom_cta,
            )

            # ── AI strategy & marketing report ────────────────────────────────
            if not is_noise:
                strat = generate_strategy(
                    dominant_hook=dom_hook, dominant_framework=dom_framework,
                    dominant_emotion=dom_emotion, dominant_psychology=dom_psychology,
                    dominant_visual_style=dom_visual, dominant_cta=dom_cta,
                    common_recipe_flow=recipe_flow, recipe_fingerprint=modal_fingerprint,
                    n_ads=len(member_indices), n_brands=len(brands_in_cluster),
                    member_summaries=member_summaries, ad_copy_snippets=ad_copy_snippets,
                )
            else:
                strat = {
                    "strategy_name": "Uncategorized",
                    "executive_summary": "Advertisements that did not fit into a distinct creative strategy cluster.",
                    "why_grouped_together": "High variance across creative framework, hook, and visual execution.",
                    "visual_pattern": "Diverse visual styles.",
                    "storytelling_pattern": "Variable narrative structure.",
                    "psychology": "Mixed psychological motivators.",
                    "marketing_goal": "Consideration",
                    "how_to_replicate": ["Test different creative frameworks to find an optimal pattern."],
                }

            report_obj = ClusterMarketingReport(
                strategy_name=strat.get("strategy_name", "Unnamed"),
                executive_summary=strat.get("executive_summary", ""),
                why_grouped_together=strat.get("why_grouped_together", ""),
                visual_pattern=strat.get("visual_pattern", ""),
                storytelling_pattern=strat.get("storytelling_pattern", ""),
                psychology=strat.get("psychology", ""),
                marketing_goal=strat.get("marketing_goal", "Consideration"),
                how_to_replicate=strat.get("how_to_replicate", []),
            )

            cluster = ClusterObject(
                cluster_id="noise" if is_noise else f"cluster_{cid}",
                strategy_name=report_obj.strategy_name,
                strategy_description=report_obj.executive_summary,
                copy_strategy=report_obj.why_grouped_together,
                when_to_use="\n".join(report_obj.how_to_replicate),
                when_not_to_use="",
                ideal_business_types=[],
                marketing_goal=report_obj.marketing_goal,
                marketing_report=report_obj,
                quality_metrics=q_metrics,
                number_of_ads=len(member_indices),
                frequency_percentage=round((len(member_indices) / total) * 100, 1),
                cluster_confidence=confidence,
                brands=brands_in_cluster,
                is_noise_cluster=is_noise,
                representative_ads=rep_ads,
                all_ads=all_ads,
                dominant_framework=dom_framework,
                dominant_hook=dom_hook,
                dominant_visual_style=dom_visual,
                dominant_psychology=dom_psychology,
                dominant_emotion=dom_emotion,
                dominant_cta=dom_cta,
                common_recipe_flow=recipe_flow,
                recipe_hashes=hash_freq,
                dominant_features=dom_features,
                creative_recipe={
                    "dominant_framework": dom_framework,
                    "dominant_hook": dom_hook,
                    "dominant_psychology": dom_psychology,
                    "dominant_emotion": dom_emotion,
                    "dominant_cta": dom_cta,
                    "recipe_flow": recipe_flow,
                },
                centroid=centroid_vec.tolist(),
                similarity_statistics=sim_stats,
            )
            clusters.append(cluster)

        clusters.sort(key=lambda c: (c.is_noise_cluster, -c.number_of_ads))
        logger.info(f"[Pipeline] {len(clusters)} cluster objects built")
        return clusters

    # ── Persistence ───────────────────────────────────────────────────────────

    def _fail(self, error: str) -> AnalysisResult:
        self.result.status = AnalysisStatus.FAILED
        self.result.error = error
        return self._finalize()

    def _finalize(self) -> AnalysisResult:
        self.result.completed_at = _now()
        out_path = ANALYSES_DIR / f"{self.analysis_id}.json"
        try:
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(self.result.model_dump(), f, indent=2, ensure_ascii=False)
            logger.info(f"[Pipeline] Saved → {out_path}")
        except Exception as e:
            logger.error(f"[Pipeline] Save failed: {e}")
        return self.result

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _resolve_thumbnail(self, recipe: CreativeRecipe) -> str:
        """Return relative path to ad thumbnail (or empty string if missing)."""
        if not recipe.ad_id:
            return ""
        
        # Try to resolve using brand metadata first
        if recipe.brand:
            thumb = _STORAGE_ROOT / recipe.brand / "ads" / recipe.ad_id / "thumbnail.jpg"
            if thumb.exists():
                return str(thumb)

        # Fallback: scan all brand directories to locate the ad folder
        for brand_dir in _STORAGE_ROOT.iterdir():
            if brand_dir.is_dir():
                thumb = brand_dir / "ads" / recipe.ad_id / "thumbnail.jpg"
                if thumb.exists():
                    return str(thumb)
        return ""

    def _build_incomplete_cluster(self, recipes: List[CreativeRecipe], total_ads: int) -> ClusterObject:
        logger.info(f"[Pipeline] Building incomplete cluster for {len(recipes)} ads")
        ads = []
        for r in recipes:
            ads.append(
                RepresentativeAd(
                    ad_id=r.ad_id,
                    brand=r.brand,
                    similarity_to_centroid=0.0,
                    recipe_hash="",
                    thumbnail=self._resolve_thumbnail(r),
                    creative_recipe={
                        "dominant_framework": "Incomplete",
                        "dominant_hook": "Incomplete",
                        "dominant_psychology": [],
                        "dominant_emotion": "Incomplete",
                        "dominant_cta": "Incomplete",
                        "recipe_flow": [],
                    }
                )
            )
        return ClusterObject(
            cluster_id="incomplete",
            strategy_name="Analysis Incomplete",
            strategy_description="These advertisements did not complete creative extraction successfully (typically due to API rate-limit quotas).",
            copy_strategy="No strategy available.",
            ideal_business_types=[],
            marketing_goal="Awareness",
            number_of_ads=len(recipes),
            frequency_percentage=round((len(recipes) / total_ads) * 100, 2) if total_ads > 0 else 0.0,
            cluster_confidence=0.0,
            brands=sorted(list(set(r.brand for r in recipes))),
            is_noise_cluster=True,
            representative_ads=ads[:3],
            all_ads=ads,
        )


# ── Module-level helpers ───────────────────────────────────────────────────────

def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _mean_off_diagonal(vectors: np.ndarray) -> float:
    n = vectors.shape[0]
    if n < 2:
        return 0.0
    sim = vectors @ vectors.T
    return float((sim.sum() - np.trace(sim)) / (n * (n - 1)))


def _aggregate_visual(clusters: List[ClusterObject]) -> List[str]:
    counter: Counter = Counter()
    for c in clusters:
        for v in c.dominant_visual_style:
            counter[v] += c.number_of_ads
    return [v for v, _ in counter.most_common(5)]


def load_analysis(analysis_id: str) -> Optional[AnalysisResult]:
    """Load a previously saved analysis from disk."""
    path = ANALYSES_DIR / f"{analysis_id}.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return AnalysisResult.model_validate(data)
