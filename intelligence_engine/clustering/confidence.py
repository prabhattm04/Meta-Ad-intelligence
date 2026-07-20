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

from intelligence_engine.models.cluster import SimilarityStatistics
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


def _count(items: List[str]) -> Dict[str, int]:
    result: Dict[str, int] = {}
    for item in items:
        result[item] = result.get(item, 0) + 1
    return result
