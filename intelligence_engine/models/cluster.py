"""
Cluster model — one cluster = one discovered creative strategy.
Expanded for production: confidence scoring, similarity statistics,
when_to_use/avoid fields, representative ads with thumbnails.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class SimilarityStatistics(BaseModel):
    """Composite quality metrics for a cluster."""
    mean_cosine_similarity: float = 0.0
    min_cosine_similarity: float = 0.0
    max_cosine_similarity: float = 0.0
    recipe_hash_consistency: float = 0.0   # top_hash_count / cluster_size
    taxonomy_consistency: float = 0.0       # mean dominant-field coverage
    embedding_cohesion: float = 0.0         # same as mean cosine (explicit alias)
    hdbscan_mean_probability: float = 0.0   # mean soft-membership from HDBSCAN


class RepresentativeAd(BaseModel):
    """An advertisement representative of its cluster."""
    ad_id: str
    brand: str
    similarity_to_centroid: float
    recipe_hash: str = ""
    thumbnail: str = ""                              # relative path inside ad folder
    creative_recipe: Dict[str, Any] = Field(default_factory=dict)


class ClusterObject(BaseModel):
    """One cluster = one discovered reusable creative strategy."""
    cluster_id: str

    # AI-generated strategy fields (Gemini)
    strategy_name: str = "Unnamed Strategy"
    strategy_description: str = ""
    copy_strategy: str = ""
    when_to_use: str = ""
    when_not_to_use: str = ""
    ideal_business_types: List[str] = []
    marketing_goal: str = ""

    # Size & frequency
    number_of_ads: int
    frequency_percentage: float             # % of total ads analyzed
    cluster_confidence: float = 0.0         # 0.0–1.0 composite score

    # Composition
    brands: List[str] = []
    is_noise_cluster: bool = False          # True for HDBSCAN noise group

    representative_ads: List[RepresentativeAd] = []   # top-3 for cluster card previews
    all_ads: List[RepresentativeAd] = []              # every ad in cluster for verification grid

    # Dominant taxonomy (majority vote across cluster members)
    dominant_framework: str = ""
    dominant_hook: str = ""
    dominant_visual_style: List[str] = []
    dominant_psychology: List[str] = []
    dominant_emotion: str = ""
    dominant_cta: str = ""

    # Recipe aggregation
    common_recipe_flow: List[str] = []
    recipe_hashes: Dict[str, int] = Field(default_factory=dict)   # hash → count
    dominant_features: List[str] = []

    # Full creative recipe object
    creative_recipe: Dict[str, Any] = Field(default_factory=dict)

    # Embedding geometry
    centroid: Optional[List[float]] = None
    similarity_statistics: Optional[SimilarityStatistics] = None
