"""
Cluster confidence scorer — 4-component composite score.

Components:
  1. Embedding cohesion    (weight 0.40) — mean intra-cluster cosine similarity
  2. Recipe hash consistency (weight 0.30) — top hash count / cluster size
  3. Taxonomy consistency  (weight 0.20) — dominant field coverage
  4. HDBSCAN probability   (weight 0.10) — mean soft-membership
"""
from typing import Dict, List, Tuple

import numpy as np

from intelligence_engine.models.cluster import SimilarityStatistics, ClusterQualityMetrics
from intelligence_engine.models.recipe import CreativeRecipe

_WEIGHTS = {
    "embedding_cohesion":    0.40,
    "recipe_hash_consistency": 0.30,
    "taxonomy_consistency":  0.20,
    "hdbscan_probability":   0.10,
}

_TAXONOMY_FIELDS = ["creative_framework", "hook_type", "primary_emotion", "cta_strategy"]


def compute_confidence(
    vectors: np.ndarray,
    member_indices: List[int],
    recipes: List[CreativeRecipe],
    hdbscan_probabilities: np.ndarray,
    sim_mean: float,
    sim_min: float,
    sim_max: float,
) -> Tuple[float, SimilarityStatistics]:
    """
    Returns (confidence_score: float, SimilarityStatistics).
    confidence_score is in [0.0, 1.0].
    """
    n = len(member_indices)

    # ── Component 1: Embedding cohesion ───────────────────────────────────────
    embedding_cohesion = max(0.0, min(1.0, sim_mean))

    # ── Component 2: Recipe hash consistency ──────────────────────────────────
    hashes = [recipes[idx].recipe_hash for idx in member_indices if recipes[idx].recipe_hash]
    if hashes:
        top_count = max(v for v in _count(hashes).values())
        recipe_hash_consistency = top_count / n
    else:
        recipe_hash_consistency = 0.0

    # ── Component 3: Taxonomy consistency ─────────────────────────────────────
    field_consistencies = []
    for field in _TAXONOMY_FIELDS:
        vals = []
        for idx in member_indices:
            v = recipes[idx].get_taxonomy_value(field)
            if isinstance(v, list):
                vals.extend(v)
            elif v:
                vals.append(str(v))
        if vals:
            counts = _count(vals)
            top = max(counts.values())
            field_consistencies.append(top / n)
    taxonomy_consistency = float(np.mean(field_consistencies)) if field_consistencies else 0.0

    # ── Component 4: HDBSCAN soft probability ─────────────────────────────────
    probs = [float(hdbscan_probabilities[idx]) for idx in member_indices]
    hdbscan_mean_probability = float(np.mean(probs)) if probs else 0.0

    # ── Composite score ───────────────────────────────────────────────────────
    confidence = (
        _WEIGHTS["embedding_cohesion"]      * embedding_cohesion     +
        _WEIGHTS["recipe_hash_consistency"] * recipe_hash_consistency +
        _WEIGHTS["taxonomy_consistency"]    * taxonomy_consistency    +
        _WEIGHTS["hdbscan_probability"]     * hdbscan_mean_probability
    )
    confidence = round(max(0.0, min(1.0, confidence)), 4)

    stats = SimilarityStatistics(
        mean_cosine_similarity=round(sim_mean, 4),
        min_cosine_similarity=round(sim_min, 4),
        max_cosine_similarity=round(sim_max, 4),
        recipe_hash_consistency=round(recipe_hash_consistency, 4),
        taxonomy_consistency=round(taxonomy_consistency, 4),
        embedding_cohesion=round(embedding_cohesion, 4),
        hdbscan_mean_probability=round(hdbscan_mean_probability, 4),
    )

    return confidence, stats


def compute_quality_metrics(
    vectors: np.ndarray,
    member_indices: List[int],
    recipes: List[CreativeRecipe],
    centroids: np.ndarray,
    cluster_id: int,
    sim_mean: float,
    dom_framework: str,
    dom_hook: str,
    dom_cta: str,
) -> ClusterQualityMetrics:
    """
    Compute explicit quality evaluation metrics & plain-English strength rationale.
    """
    n = len(member_indices)
    if n == 0:
        return ClusterQualityMetrics()

    # 1. Internal cohesion
    cohesion = round(max(0.0, min(1.0, sim_mean)), 4)

    # 2. Cross-cluster separation (distance to nearest other centroid)
    sep = 1.0
    if centroids is not None and len(centroids) > 1 and cluster_id >= 0 and cluster_id < len(centroids):
        my_centroid = centroids[cluster_id]
        distances = []
        for other_id, other_centroid in enumerate(centroids):
            if other_id != cluster_id and np.any(other_centroid):
                cos_sim = float(my_centroid @ other_centroid)
                distances.append(1.0 - cos_sim)
        if distances:
            sep = round(max(0.0, min(1.0, float(min(distances)))), 4)

    # 3. Dominant brand percentage
    brands = [recipes[idx].brand for idx in member_indices if recipes[idx].brand]
    top_brand_pct = 1.0
    if brands:
        top_brand_count = max(_count(brands).values())
        top_brand_pct = round(top_brand_count / n, 4)

    # 4. Recipe & Visual Diversity
    hashes = set(recipes[idx].recipe_hash for idx in member_indices if recipes[idx].recipe_hash)
    recipe_div = round(len(hashes) / n, 4) if n else 0.0

    visual_styles = set()
    for idx in member_indices:
        vs = recipes[idx].get_taxonomy_value("visual_style")
        if isinstance(vs, list):
            visual_styles.update(vs)
        elif vs:
            visual_styles.add(str(vs))
    visual_div = round(len(visual_styles) / n, 4) if n else 0.0

    # 5. Narrative similarity & Psychological consistency
    flows = [tuple(s.get("stage", "") for s in recipes[idx].recipe_flow if s.get("stage")) for idx in member_indices]
    top_flow_count = max(_count(flows).values()) if flows else 0
    narrative_sim = round(top_flow_count / n, 4) if n else 0.0

    psych_counts: Dict[str, int] = {}
    for idx in member_indices:
        p_list = recipes[idx].get_taxonomy_value("psychological_triggers")
        if isinstance(p_list, list):
            for p in p_list:
                psych_counts[p] = psych_counts.get(p, 0) + 1
        elif p_list:
            psych_counts[str(p_list)] = psych_counts.get(str(p_list), 0) + 1
    top_psych_count = max(psych_counts.values()) if psych_counts else 0
    psych_cons = round(top_psych_count / n, 4) if n else 0.0

    # 6. Plain-English Strength Explanation
    reasons = []
    if cohesion >= 0.7:
        reasons.append("High semantic cohesion across ad copy & visual descriptions")
    elif cohesion >= 0.5:
        reasons.append("Moderate semantic alignment")

    if narrative_sim >= 0.5:
        reasons.append(f"Consistent storytelling pattern ({int(narrative_sim * 100)}% share identical stage flow)")

    if dom_cta:
        reasons.append(f"Identical Call-To-Action strategy ('{dom_cta}')")

    if dom_framework:
        reasons.append(f"Unified creative framework ('{dom_framework}')")

    if psych_cons < 0.5:
        reasons.append("Psychological motivators differ slightly across member ads")

    strength_explanation = f"This cluster is strong because: {'. '.join(reasons)}."

    return ClusterQualityMetrics(
        internal_cohesion=cohesion,
        cross_cluster_separation=sep,
        dominant_brand_percentage=top_brand_pct,
        recipe_diversity=recipe_div,
        visual_diversity=visual_div,
        narrative_similarity=narrative_sim,
        psychological_consistency=psych_cons,
        strength_explanation=strength_explanation,
    )


def _count(items: List[str]) -> Dict[str, int]:
    result: Dict[str, int] = {}
    for item in items:
        result[item] = result.get(item, 0) + 1
    return result
