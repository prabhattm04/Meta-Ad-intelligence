"""
Analysis model — full result envelope returned by the API.
Expanded with BrandPlaybook, DashboardData, creative_overlap_matrix,
similarity_graph, and enriched BrandInsight.
"""
from __future__ import annotations
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from .cluster import ClusterObject


class AnalysisStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Brand strategy distribution entry ─────────────────────────────────────────

class BrandStrategyEntry(BaseModel):
    name: str
    ads: int
    percentage: float


# ── Per-brand insight ──────────────────────────────────────────────────────────

class BrandInsight(BaseModel):
    brand: str
    total_ads: int
    creative_strategies: List[BrandStrategyEntry] = []
    top_frameworks: List[str] = []
    top_hooks: List[str] = []
    top_psychology: List[str] = []
    top_emotions: List[str] = []
    top_visual_styles: List[str] = []
    top_cta: List[str] = []
    top_recipe_hashes: List[str] = []
    recommended_strategy: str = ""
    brand_similarity_score: float = 0.0
    # Legacy aliases — kept for backward compat with old analyses on disk
    dominant_hooks: List[str] = []
    dominant_frameworks: List[str] = []
    dominant_psychology: List[str] = []
    dominant_emotions: List[str] = []
    dominant_cta: List[str] = []


# ── Multi-brand insight ────────────────────────────────────────────────────────

class SharedStrategy(BaseModel):
    strategy_name: str
    brands: List[str]
    total_ads: int


class MultiBrandInsight(BaseModel):
    total_ads: int
    brands: List[str]
    creative_strategy_distribution: List[BrandStrategyEntry] = []
    shared_strategies: List[SharedStrategy] = []
    unique_brand_strategies: Dict[str, List[str]] = {}
    dominant_psychology: List[str] = []
    dominant_hooks: List[str] = []
    dominant_frameworks: List[str] = []
    dominant_cta: List[str] = []
    dominant_recipe: str = ""
    cross_brand_similarity: float = 0.0
    creative_overlap_matrix: Dict[str, Dict[str, float]] = {}   # brand × brand cosine


# ── Brand playbook ─────────────────────────────────────────────────────────────

class BrandPlaybook(BaseModel):
    """AI-generated, brand-agnostic creative strategy playbook."""
    title: str = ""
    executive_summary: str = ""
    dominant_strategy: str = ""
    recommended_recipe: Dict[str, Any] = Field(default_factory=dict)
    recommended_hooks: List[str] = []
    recommended_frameworks: List[str] = []
    recommended_psychology: List[str] = []
    recommended_visual_style: List[str] = []
    recommended_cta: str = ""
    creative_guidelines: List[str] = []
    copy_this_strategy: str = ""
    avoid_patterns: List[str] = []
    marketing_recommendations: List[str] = []


# ── Similarity ─────────────────────────────────────────────────────────────────

class SimilarAd(BaseModel):
    ad_id: str
    brand: str
    similarity_score: float
    recipe_hash: str = ""
    thumbnail: str = ""
    strategy_name: str = ""


# ── Dashboard aggregate ────────────────────────────────────────────────────────

class OverviewSection(BaseModel):
    total_ads: int
    brands_analyzed: List[str]
    total_strategies_discovered: int
    top_strategy: str = ""
    top_strategy_percentage: float = 0.0
    cross_brand_similarity: float = 0.0
    noise_ads: int = 0
    ads_with_embeddings: int = 0


class DashboardData(BaseModel):
    """
    Complete, frontend-ready aggregate.
    The React dashboard should only consume this object — no additional processing.
    """
    analysis_id: str
    generated_at: str = ""
    overview: OverviewSection
    strategy_distribution: List[BrandStrategyEntry] = []
    creative_clusters: List[ClusterObject] = []
    top_hooks: List[str] = []
    top_frameworks: List[str] = []
    top_psychology: List[str] = []
    top_cta: List[str] = []
    top_emotions: List[str] = []
    top_visual_styles: List[str] = []
    brand_comparison: Dict[str, BrandInsight] = {}
    cross_brand_analysis: Optional[MultiBrandInsight] = None
    representative_ads: List[Any] = []   # top 6 ads closest to cluster centroids
    brand_playbook: Optional[BrandPlaybook] = None
    executive_summary: str = ""


# ── Full analysis envelope ────────────────────────────────────────────────────

class AnalysisResult(BaseModel):
    analysis_id: str
    status: AnalysisStatus = AnalysisStatus.PENDING
    brands_analyzed: List[str] = []
    total_ads: int = 0
    ads_embedded: int = 0
    ads_skipped: int = 0
    skipped_reasons: Dict[str, int] = Field(default_factory=dict)

    clusters: List[ClusterObject] = []
    brand_insights: Dict[str, BrandInsight] = {}
    multi_brand_insights: Optional[MultiBrandInsight] = None
    brand_playbook: Optional[BrandPlaybook] = None
    executive_summary: str = ""

    # Similarity graph: ad_id → list of {ad_id, brand, score, recipe_hash, thumbnail, strategy_name}
    similarity_graph: Dict[str, List[Dict[str, Any]]] = {}

    # Pre-assembled dashboard (set at end of pipeline)
    dashboard: Optional[DashboardData] = None

    created_at: str = ""
    completed_at: str = ""
    error: Optional[str] = None
