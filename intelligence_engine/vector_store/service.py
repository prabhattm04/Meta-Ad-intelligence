"""
Vector store service — FAISS wrapper (IndexFlatIP on L2-normalized vectors = cosine).
"""
import logging
import pickle
from pathlib import Path
from typing import List, Tuple

import numpy as np

logger = logging.getLogger("intelligence_engine.vector_store")

try:
    import faiss
except ImportError:
    raise RuntimeError("faiss-cpu is not installed. Run: pip install faiss-cpu")

DATA_DIR = Path(__file__).parent.parent / "data" / "vectors"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class VectorStore:
    def __init__(self, dim: int = 384):
        self.dim = dim
        self.index = faiss.IndexFlatIP(dim)
        self.id_map: List[str] = []

    def add(self, vectors: np.ndarray, ids: List[str]) -> None:
        assert vectors.shape[0] == len(ids)
        assert vectors.dtype == np.float32
        self.index.add(vectors)
        self.id_map.extend(ids)
        logger.info(f"[VectorStore] Added {len(ids)} vectors — total={self.index.ntotal}")

    def search(self, query_vector: np.ndarray, k: int = 10) -> List[Tuple[str, float]]:
        k = min(k, self.index.ntotal)
        if k == 0:
            return []
        q = query_vector.reshape(1, -1).astype(np.float32)
        scores, indices = self.index.search(q, k)
        return [
            (self.id_map[idx], float(score))
            for score, idx in zip(scores[0], indices[0])
            if idx >= 0
        ]

    def get_all_vectors(self) -> np.ndarray:
        if self.index.ntotal == 0:
            return np.empty((0, self.dim), dtype=np.float32)
        return faiss.rev_swig_ptr(
            self.index.get_xb(), self.index.ntotal * self.dim
        ).reshape(self.index.ntotal, self.dim).copy()

    def cosine_similarity_matrix(self) -> np.ndarray:
        vecs = self.get_all_vectors()
        if vecs.shape[0] == 0:
            return np.array([])
        return vecs @ vecs.T

    def save(self, analysis_id: str) -> None:
        faiss.write_index(self.index, str(DATA_DIR / f"{analysis_id}.faiss"))
        with open(DATA_DIR / f"{analysis_id}.pkl", "wb") as f:
            pickle.dump(self.id_map, f)
        logger.info(f"[VectorStore] Saved {analysis_id}")

    @classmethod
    def load(cls, analysis_id: str, dim: int = 384) -> "VectorStore":
        store = cls(dim=dim)
        store.index = faiss.read_index(str(DATA_DIR / f"{analysis_id}.faiss"))
        with open(DATA_DIR / f"{analysis_id}.pkl", "rb") as f:
            store.id_map = pickle.load(f)
        return store

    @staticmethod
    def exists(analysis_id: str) -> bool:
        return (DATA_DIR / f"{analysis_id}.faiss").exists()

    def __len__(self) -> int:
        return self.index.ntotal
