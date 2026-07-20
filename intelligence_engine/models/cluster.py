"""
Cluster model — one cluster = one discovered creative strategy.
Expanded for production: confidence scoring, similarity statistics,
when_to_use/avoid fields, representative ads with thumbnails.
"""
from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


class ClusterQualityMetrics(BaseModel):
    """Explicit cluster evaluation metrics with human-readable strength rationale."""
    internal_cohesion: float = 0.0          # Mean intra-cluster cosine similarity
    cross_cluster_separation: float = 0.0   # Distance to nearest cluster centroid
    dominant_brand_percentage: float = 0.0  # % of ads from top brand in cluster
    recipe_diversity: float = 0.0          # Unique recipe hashes / total ads
    visual_diversity: float = 0.0          # Unique visual styles / total ads
    narrative_similarity: float = 0.0       # Flow match consistency ratio
    psychological_consistency: float = 0.0  # Dominant psychology coverage
    strength_explanation: str = ""         # Plain-English explanation of why cluster is strong


class ClusterMarketingReport(BaseModel):
    """Streamlined 8-section marketing case study."""
    strategy_name: str = ""                 # Deterministic rule-based title
    executive_summary: str = ""             # 2-3 sentences
    why_grouped_together: Any = ""          # Shared characteristics & AI grouping rationale
    visual_pattern: Any = ""                # Visual execution & camera style
    storytelling_pattern: Any = ""          # Story structure & narrative flow
    psychology: Any = ""                    # Core motivators & emotional triggers
    marketing_goal: str = ""                # Funnel goal (Awareness/Consideration/Conversion/Retention)
    how_to_replicate: List[str] = []        # Actionable recommendations for marketers

    @field_validator("why_grouped_together", "visual_pattern", "storytelling_pattern", "psychology", "executive_summary", mode="before")
    @classmethod
    def _coerce_to_str(cls, v: Any) -> str:
        if isinstance(v, list):
            return "\n".join(f"• {str(item).lstrip('• ')}" for item in v)
        return str(v or "")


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

    # Streamlined 8-Section Marketing Report & Quality Evaluation
    marketing_report: Optional[ClusterMarketingReport] = None
    quality_metrics: Optional[ClusterQualityMetrics] = None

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
