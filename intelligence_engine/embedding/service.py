"""
Embedding service — converts embedding_text strings to dense L2-normalized vectors.

Backend: sentence-transformers (all-MiniLM-L6-v2, 384-dim).
Interface is generic — swap backend by changing only this file.
"""
import logging
from typing import List
import numpy as np

logger = logging.getLogger("intelligence_engine.embedding")
_MODEL_NAME = "all-MiniLM-L6-v2"
_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        logger.info(f"[Embedding] Loading model: {_MODEL_NAME}")
        _model = SentenceTransformer(_MODEL_NAME)
        logger.info("[Embedding] Model ready")
    return _model


def embed(texts: List[str]) -> np.ndarray:
    """Embed a list of texts. Returns (N, D) float32 ndarray, L2-normalized."""
    if not texts:
        return np.empty((0, 384), dtype=np.float32)
    model = _get_model()
    logger.info(f"[Embedding] Embedding {len(texts)} texts")
    vectors = model.encode(
        texts, batch_size=32, show_progress_bar=False,
        normalize_embeddings=True, convert_to_numpy=True,
    ).astype(np.float32)
    logger.info(f"[Embedding] Done — shape={vectors.shape}")
    return vectors


def embed_single(text: str) -> np.ndarray:
    return embed([text])[0]


def model_name() -> str:
    return _MODEL_NAME
