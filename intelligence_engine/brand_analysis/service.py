"""
Brand analysis service — per-brand and cross-brand strategic summaries.
Expanded with: top_visual_styles, top_recipe_hashes, recommended_strategy,
brand_similarity_score, creative_overlap_matrix.
"""
import logging
from collections import Counter
from typing import Dict, List

import numpy as np

from intelligence_engine.models.analysis import (
    BrandInsight, BrandStrategyEntry, MultiBrandInsight, SharedStrategy
)
from intelligence_engine.models.cluster import ClusterObject
from intelligence_engine.models.recipe import CreativeRecipe

logger = logging.getLogger("intelligence_engine.brand_analysis")


def build_brand_insights(
    recipes: List[CreativeRecipe],
    clusters: List[ClusterObject],
    vectors: np.ndarray,
) -> Dict[str, BrandInsight]:
    """Build per-brand insights with taxonomy dominance and similarity scores."""

    # Group recipes by brand
    brand_recipes: Dict[str, List[CreativeRecipe]] = {}
    brand_indices: Dict[str, List[int]] = {}
    for i, r in enumerate(recipes):
        brand_recipes.setdefault(r.brand, []).append(r)
        brand_indices.setdefault(r.brand, []).append(i)

    insights: Dict[str, BrandInsight] = {}
    for brand, recs in brand_recipes.items():
        insight = BrandInsight(brand=brand, total_ads=len(recs))
        insight.top_frameworks = _top_values(recs, "creative_framework")
        insight.top_hooks = _top_values(recs, "hook_type")
        insight.top_psychology = _top_values(recs, "psychological_triggers")
        insight.top_emotions = _top_values(recs, "primary_emotion")
        insight.top_visual_styles = _top_values(recs, "visual_style")
        insight.top_cta = _top_values(recs, "cta_strategy")
        insight.top_recipe_hashes = [
            h for h, _ in Counter(r.recipe_hash for r in recs if r.recipe_hash).most_common(5)
        ]

        # Legacy aliases
        insight.dominant_hooks = insight.top_hooks
        insight.dominant_frameworks = insight.top_frameworks
        insight.dominant_psychology = insight.top_psychology
        insight.dominant_emotions = insight.top_emotions
        insight.dominant_cta = insight.top_cta

        # Brand similarity score — mean intra-brand cosine
        idxs = brand_indices[brand]
        if len(idxs) > 1:
            vecs = vectors[idxs]
            sim = vecs @ vecs.T
            n = len(idxs)
            off = (sim.sum() - np.trace(sim)) / (n * (n - 1))
            insight.brand_similarity_score = round(float(off), 4)
        else:
            insight.brand_similarity_score = 1.0

        insights[brand] = insight

    # Attach strategy distribution from clusters
    for cluster in clusters:
        for rep_ad in cluster.representative_ads:
            brand = rep_ad.brand
            if brand in insights:
                _upsert_strategy(insights[brand], cluster.strategy_name)

    # Set recommended_strategy = strategy with most ads for each brand
    for brand, insight in insights.items():
        if insight.creative_strategies:
            best = max(insight.creative_strategies, key=lambda e: e.ads)
            insight.recommended_strategy = best.name
        total = insight.total_ads
        for entry in insight.creative_strategies:
            entry.percentage = round((entry.ads / total) * 100, 1) if total else 0.0

    logger.info(f"[BrandAnalysis] Built insights for {len(insights)} brands")
    return insights


def build_multi_brand_insights(
    recipes: List[CreativeRecipe],
    clusters: List[ClusterObject],
    brand_insights: Dict[str, BrandInsight],
    cross_brand_similarity: float,
    overlap_matrix: Dict[str, Dict[str, float]],
) -> MultiBrandInsight:
    """Build cross-brand strategic summary with overlap matrix."""
    brands = sorted(set(r.brand for r in recipes))
    total = len(recipes)

    strategy_counter: Counter = Counter()
    for c in clusters:
        strategy_counter[c.strategy_name] += c.number_of_ads

    strategy_dist = [
        BrandStrategyEntry(
            name=name,
            ads=count,
            percentage=round((count / total) * 100, 1) if total else 0.0,
        )
        for name, count in strategy_counter.most_common()
    ]

    shared = [
        SharedStrategy(strategy_name=c.strategy_name, brands=c.brands, total_ads=c.number_of_ads)
        for c in clusters if len(c.brands) > 1
    ]

    unique: Dict[str, List[str]] = {b: [] for b in brands}
    for c in clusters:
        if len(c.brands) == 1:
            unique[c.brands[0]].append(c.strategy_name)

    dominant_recipe = Counter(
        r.recipe_hash for r in recipes if r.recipe_hash
    ).most_common(1)

    return MultiBrandInsight(
        total_ads=total,
        brands=brands,
        creative_strategy_distribution=strategy_dist,
        shared_strategies=shared,
        unique_brand_strategies=unique,
        dominant_psychology=_top_values(recipes, "psychological_triggers"),
        dominant_hooks=_top_values(recipes, "hook_type"),
        dominant_frameworks=_top_values(recipes, "creative_framework"),
        dominant_cta=_top_values(recipes, "cta_strategy"),
        dominant_recipe=dominant_recipe[0][0] if dominant_recipe else "",
        cross_brand_similarity=round(cross_brand_similarity, 4),
        creative_overlap_matrix=overlap_matrix,
    )


# ── Helpers ───────────────────────────────────────────────────────────────────

def _top_values(recipes: List[CreativeRecipe], field: str, n: int = 5) -> List[str]:
    counter: Counter = Counter()
    for r in recipes:
        val = r.get_taxonomy_value(field)
        if isinstance(val, list):
            for v in val:
                if v:
                    counter[str(v)] += 1
        elif val:
            counter[str(val)] += 1
    return [v for v, _ in counter.most_common(n)]


def _upsert_strategy(insight: BrandInsight, strategy_name: str) -> None:
    for entry in insight.creative_strategies:
        if entry.name == strategy_name:
            entry.ads += 1
            return
    insight.creative_strategies.append(
        BrandStrategyEntry(name=strategy_name, ads=1, percentage=0.0)
    )
