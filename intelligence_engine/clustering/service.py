"""
HDBSCAN clustering service — replaces KMeans.

Uses sklearn.cluster.HDBSCAN (available since scikit-learn 1.3).
- Discovers clusters automatically (no predefined k)
- Operates on L2-normalized vectors (cosine distance = euclidean on unit sphere)
- Noise points (label = -1) are captured in an "Uncategorized" group
- Centroids computed as mean of member vectors
"""
import logging
from collections import Counter
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.cluster import HDBSCAN

from intelligence_engine.models.recipe import CreativeRecipe

logger = logging.getLogger("intelligence_engine.clustering")

_MIN_CLUSTER_SIZE = 2   # minimum ads per cluster
_MIN_SAMPLES = 1        # maximum sensitivity (good for small datasets)


def cluster_recipes(
    recipes: List[CreativeRecipe],
    vectors: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, Dict[int, List[int]], np.ndarray]:
    """
    Cluster ad embeddings with HDBSCAN.

    Returns:
        labels              — (N,) int array; -1 = noise
        centroids           — (k, D) centroid vectors per cluster
        cluster_map         — {cluster_id: [recipe_indices]}  (-1 key = noise)
        probabilities       — (N,) HDBSCAN soft-membership probabilities
    """
    n = len(recipes)
    logger.info(f"[Clustering] HDBSCAN | n_ads={n} | min_cluster_size={_MIN_CLUSTER_SIZE}")

    if n < 2:
        # Trivial single-cluster case
        labels = np.zeros(n, dtype=int)
        centroids = vectors.mean(axis=0, keepdims=True).astype(np.float32)
        cluster_map = {0: list(range(n))}
        probabilities = np.ones(n, dtype=float)
        return labels, centroids, cluster_map, probabilities

    hdb = HDBSCAN(
        min_cluster_size=_MIN_CLUSTER_SIZE,
        min_samples=_MIN_SAMPLES,
        metric="euclidean",           # cosine ≡ euclidean on L2-normalized vectors
        cluster_selection_method="eom",
        store_centers="centroid",
        allow_single_cluster=True,    # allow 1 big cluster on small datasets
    )
    hdb.fit(vectors)

    labels: np.ndarray = hdb.labels_
    probabilities: np.ndarray = hdb.probabilities_

    # Build cluster_map
    unique_labels = sorted(set(labels.tolist()))
    cluster_map: Dict[int, List[int]] = {lbl: [] for lbl in unique_labels}
    for idx, lbl in enumerate(labels):
        cluster_map[int(lbl)].append(idx)

    for lbl, members in cluster_map.items():
        tag = "NOISE" if lbl == -1 else f"Cluster {lbl}"
        logger.info(f"[Clustering] {tag}: {len(members)} ads")

    # Centroids
    n_clusters = max(unique_labels) + 1 if max(unique_labels) >= 0 else 0
    centroids = np.zeros((max(n_clusters, 1), vectors.shape[1]), dtype=np.float32)
    for lbl, members in cluster_map.items():
        if lbl >= 0:
            centroids[lbl] = vectors[members].mean(axis=0)

    return labels, centroids, cluster_map, probabilities


# ── Taxonomy helpers ──────────────────────────────────────────────────────────

def dominant_taxonomy_values(
    recipes: List[CreativeRecipe], member_indices: List[int], field: str, n: int = 3
) -> List[str]:
    counts: Counter = Counter()
    for idx in member_indices:
        val = recipes[idx].get_taxonomy_value(field)
        if isinstance(val, list):
            for v in val:
                if v:
                    counts[str(v)] += 1
        elif val:
            counts[str(val)] += 1
    return [v for v, _ in counts.most_common(n)]


def dominant_taxonomy_single(
    recipes: List[CreativeRecipe], member_indices: List[int], field: str
) -> str:
    vals = dominant_taxonomy_values(recipes, member_indices, field)
    return vals[0] if vals else ""


def common_recipe_flow(
    recipes: List[CreativeRecipe], member_indices: List[int]
) -> List[str]:
    stage_lists = []
    for idx in member_indices:
        stages = [s.get("stage", "") for s in recipes[idx].recipe_flow if s.get("stage")]
        if stages:
            stage_lists.append(tuple(stages))
    if not stage_lists:
        return []
    most_common_tuple, _ = Counter(stage_lists).most_common(1)[0]
    return list(most_common_tuple)


def recipe_hash_frequency(
    recipes: List[CreativeRecipe], member_indices: List[int]
) -> Dict[str, int]:
    return dict(Counter(
        recipes[idx].recipe_hash
        for idx in member_indices
        if recipes[idx].recipe_hash
    ))


def intra_cluster_similarity(
    vectors: np.ndarray, member_indices: List[int]
) -> Tuple[float, float, float]:
    """
    Returns (mean, min, max) cosine similarity within a cluster.
    """
    if len(member_indices) <= 1:
        return 1.0, 1.0, 1.0
    vecs = vectors[member_indices]
    sim_matrix = vecs @ vecs.T
    n = len(member_indices)
    # Off-diagonal mask
    mask = ~np.eye(n, dtype=bool)
    off_diag = sim_matrix[mask]
    return float(off_diag.mean()), float(off_diag.min()), float(off_diag.max())
