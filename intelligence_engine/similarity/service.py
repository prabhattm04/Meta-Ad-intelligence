"""
Similarity service — builds a queryable similarity graph from ad embeddings.

Computes all-pairs cosine similarity (O(N²)) at analysis time so that
individual ad similarity lookups are O(1) at query time.
"""
import logging
from typing import Any, Dict, List

import numpy as np

logger = logging.getLogger("intelligence_engine.similarity")

_TOP_K_NEIGHBORS = 10


def build_similarity_graph(
    vectors: np.ndarray,
    ad_ids: List[str],
    brands: List[str],
    recipe_hashes: List[str],
    thumbnails: List[str],
    strategy_names: List[str],
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Build an all-pairs cosine similarity graph.

    Returns: {ad_id: [{"ad_id": ..., "brand": ..., "score": ..., ...}, ...]}
    Each entry is sorted descending by score. Self-similarity excluded.
    """
    n = len(ad_ids)
    if n == 0:
        return {}

    logger.info(f"[Similarity] Building similarity graph for {n} ads")

    # L2-normalized vectors → inner product = cosine similarity
    sim_matrix: np.ndarray = vectors @ vectors.T   # (N, N)

    graph: Dict[str, List[Dict[str, Any]]] = {}
    k = min(_TOP_K_NEIGHBORS, n - 1)

    for i, ad_id in enumerate(ad_ids):
        row = sim_matrix[i].copy()
        row[i] = -1.0   # exclude self

        top_indices = np.argsort(row)[::-1][:k]
        neighbors = []
        for j in top_indices:
            score = float(row[j])
            if score < 0:
                continue
            neighbors.append({
                "ad_id":         ad_ids[j],
                "brand":         brands[j],
                "similarity_score": round(score, 4),
                "recipe_hash":   recipe_hashes[j],
                "thumbnail":     thumbnails[j],
                "strategy_name": strategy_names[j],
            })
        graph[ad_id] = neighbors

    logger.info(f"[Similarity] Graph built — {len(graph)} nodes")
    return graph


def find_similar(
    graph: Dict[str, List[Dict[str, Any]]],
    ad_id: str,
    k: int = 10,
) -> List[Dict[str, Any]]:
    """O(1) lookup of similar ads from the pre-computed graph."""
    neighbors = graph.get(ad_id, [])
    return neighbors[:k]


def build_cross_brand_similarity_matrix(
    vectors: np.ndarray,
    brands: List[str],
) -> Dict[str, Dict[str, float]]:
    """
    Mean cosine similarity between every pair of brands.
    Returns: {brand_a: {brand_b: mean_cosine, ...}, ...}
    """
    unique_brands = sorted(set(brands))
    brand_indices: Dict[str, List[int]] = {b: [] for b in unique_brands}
    for i, b in enumerate(brands):
        brand_indices[b].append(i)

    sim_matrix = vectors @ vectors.T
    result: Dict[str, Dict[str, float]] = {}

    for ba in unique_brands:
        result[ba] = {}
        for bb in unique_brands:
            idxs_a = brand_indices[ba]
            idxs_b = brand_indices[bb]
            if ba == bb:
                # Self-similarity: mean off-diagonal within brand
                if len(idxs_a) < 2:
                    result[ba][bb] = 1.0
                    continue
                sub = sim_matrix[np.ix_(idxs_a, idxs_a)]
                n = len(idxs_a)
                val = (sub.sum() - np.trace(sub)) / (n * (n - 1))
            else:
                sub = sim_matrix[np.ix_(idxs_a, idxs_b)]
                val = float(sub.mean())
            result[ba][bb] = round(float(val), 4)

    return result
