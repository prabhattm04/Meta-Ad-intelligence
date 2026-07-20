"""
Dashboard aggregator — pure aggregation, zero business logic, zero LLM calls.

Converts a completed AnalysisResult into a DashboardData object that the
React frontend can consume directly with no additional processing.
"""
import logging
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List

from intelligence_engine.models.analysis import (
    AnalysisResult, BrandStrategyEntry, DashboardData, OverviewSection
)
from intelligence_engine.models.cluster import ClusterObject

logger = logging.getLogger("intelligence_engine.dashboard")


def build_dashboard(result: AnalysisResult) -> DashboardData:
    """Assemble DashboardData from a completed AnalysisResult."""
    clusters = result.clusters
    recipes = []  # We'll derive top-level taxonomy from cluster data

    total = result.total_ads
    noise_ads = sum(c.number_of_ads for c in clusters if c.is_noise_cluster)

    # ── Overview ──────────────────────────────────────────────────────────────
    real_clusters = [c for c in clusters if not c.is_noise_cluster]
    top_cluster = real_clusters[0] if real_clusters else None
    cross_sim = (
        result.multi_brand_insights.cross_brand_similarity
        if result.multi_brand_insights else 0.0
    )

    overview = OverviewSection(
        total_ads=total,
        brands_analyzed=result.brands_analyzed,
        total_strategies_discovered=len(real_clusters),
        top_strategy=top_cluster.strategy_name if top_cluster else "",
        top_strategy_percentage=top_cluster.frequency_percentage if top_cluster else 0.0,
        cross_brand_similarity=cross_sim,
        noise_ads=noise_ads,
        ads_with_embeddings=result.ads_embedded,
    )

    # ── Strategy distribution ─────────────────────────────────────────────────
    strategy_distribution = [
        BrandStrategyEntry(
            name=c.strategy_name,
            ads=c.number_of_ads,
            percentage=c.frequency_percentage,
        )
        for c in real_clusters
    ]

    # ── Global top-N taxonomy values (aggregate across all clusters) ──────────
    top_hooks       = _aggregate_top(clusters, "dominant_hook", n=5)
    top_frameworks  = _aggregate_top(clusters, "dominant_framework", n=5)
    top_psychology  = _aggregate_list(clusters, "dominant_psychology", n=5)
    top_cta         = _aggregate_top(clusters, "dominant_cta", n=5)
    top_emotions    = _aggregate_top(clusters, "dominant_emotion", n=5)
    top_visual      = _aggregate_list(clusters, "dominant_visual_style", n=5)

    # ── Representative ads — top 6 globally (closest to their centroids) ──────
    all_rep_ads: List[Dict[str, Any]] = []
    for c in real_clusters[:6]:
        for ra in c.representative_ads[:1]:   # top ad per cluster
            all_rep_ads.append({
                "ad_id":              ra.ad_id,
                "brand":              ra.brand,
                "strategy_name":      c.strategy_name,
                "similarity_to_centroid": ra.similarity_to_centroid,
                "thumbnail":          ra.thumbnail,
                "recipe_hash":        ra.recipe_hash,
                "cluster_id":         c.cluster_id,
            })

    return DashboardData(
        analysis_id=result.analysis_id,
        generated_at=datetime.now(timezone.utc).isoformat(),
        overview=overview,
        strategy_distribution=strategy_distribution,
        creative_clusters=real_clusters,
        top_hooks=top_hooks,
        top_frameworks=top_frameworks,
        top_psychology=top_psychology,
        top_cta=top_cta,
        top_emotions=top_emotions,
        top_visual_styles=top_visual,
        brand_comparison=result.brand_insights,
        cross_brand_analysis=result.multi_brand_insights,
        representative_ads=all_rep_ads,
        brand_playbook=result.brand_playbook,
        executive_summary=result.executive_summary,
    )


# ── Aggregation helpers ───────────────────────────────────────────────────────

def _aggregate_top(clusters: List[ClusterObject], field: str, n: int = 5) -> List[str]:
    """Weighted top values from a single-value field, weighted by cluster size."""
    counter: Counter = Counter()
    for c in clusters:
        val = getattr(c, field, "")
        if val:
            counter[val] += c.number_of_ads
    return [v for v, _ in counter.most_common(n)]


def _aggregate_list(clusters: List[ClusterObject], field: str, n: int = 5) -> List[str]:
    """Weighted top values from a list-value field, weighted by cluster size."""
    counter: Counter = Counter()
    for c in clusters:
        vals = getattr(c, field, [])
        for v in vals:
            if v:
                counter[v] += c.number_of_ads
    return [v for v, _ in counter.most_common(n)]
