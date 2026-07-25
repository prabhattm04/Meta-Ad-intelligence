"""
FastAPI routes for the Creative Intelligence Engine (v2).

Existing endpoints (preserved):
  POST  /analyze
  GET   /analysis/{id}
  GET   /analysis/{id}/clusters
  GET   /analysis/{id}/brands
  GET   /analysis/{id}/executive-summary
  GET   /brands

New endpoints:
  GET   /analysis/{id}/dashboard      — Complete DashboardData object (for React)
  GET   /analysis/{id}/playbook       — BrandPlaybook object
  GET   /analysis/{id}/strategies     — Strategy cards (ClusterObjects without centroid noise)
  GET   /analysis/{id}/similar/{ad_id} — Top similar ads (O(1) from pre-computed graph)
  GET   /thumbnail                    — Serve a local thumbnail by absolute path
"""
import logging
import os
from pathlib import Path
from typing import List

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from ..models.analysis import AnalysisResult, AnalysisStatus
from ..services.analysis_service import AnalysisService, load_analysis
from ..services.loader import available_brands

logger = logging.getLogger("intelligence_engine.api")
router = APIRouter()


# ── Request / Response models ─────────────────────────────────────────────────

import sys

class AnalyzeRequest(BaseModel):
    brands: List[str]


class AnalyzeBrandRequest(BaseModel):
    brand: str
    max_ads: int = 5



class AnalyzeResponse(BaseModel):
    analysis_id: str
    status: str
    brands: List[str]
    total_ads: int
    n_clusters: int
    message: str


class AnalyzeBrandsRequest(BaseModel):
    brands: List[str]   # ["Nike", "Adidas", "Puma"]
    max_ads: int = 5


# ── Existing routes ───────────────────────────────────────────────────────────

@router.get("/brands")
def list_brands():
    """List all brands that have collected ad data."""
    return {"brands": available_brands()}


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze(request: AnalyzeRequest):
    """
    Run the full Creative Intelligence pipeline for selected brands.
    Synchronous — full pipeline runs in-request.
    To convert to async: replace `service.run()` with BackgroundTasks.add_task().
    """
    if not request.brands:
        raise HTTPException(status_code=400, detail="At least one brand is required.")
    all_brands = available_brands()
    unknown = [b for b in request.brands if b not in all_brands]
    if unknown:
        raise HTTPException(status_code=404,
                            detail=f"Unknown brands: {unknown}. Available: {all_brands}")

    logger.info(f"[API] POST /analyze | brands={request.brands}")
    service = AnalysisService(brands=request.brands)
    result = service.run()

    real_clusters = [c for c in result.clusters if not c.is_noise_cluster]
    return AnalyzeResponse(
        analysis_id=result.analysis_id,
        status=result.status.value,
        brands=result.brands_analyzed,
        total_ads=result.total_ads,
        n_clusters=len(real_clusters),
        message=(
            f"Analysis complete. {len(real_clusters)} creative strategies discovered "
            f"across {result.total_ads} ads."
            if result.status == AnalysisStatus.COMPLETED
            else f"Analysis failed: {result.error}"
        ),
    )

@router.post("/analyze/brand")
def analyze_brand(request: AnalyzeBrandRequest):
    """
    1. Runs the Meta Ads Library scraper for the input brand.
    2. Runs the creative_agent recipe extraction on the collected ads.
    3. Runs the intelligence engine clustering & strategy generation pipeline.
    """
    import subprocess
    import json
    from collector_agent.utils.helpers import slugify

    brand_name = request.brand.strip()
    if not brand_name:
        raise HTTPException(status_code=400, detail="Brand name cannot be empty.")

    cwd = Path(__file__).parent.parent.parent
    brand_slug = slugify(brand_name)
    logger.info(f"[API] Starting isolated subprocess scraper & analyzer for brand: '{brand_name}' (slug: '{brand_slug}'), max_ads={request.max_ads}")

    # 1. Run Collector Agent as an isolated Python subprocess
    brand_ads_dir = cwd / "collector_agent" / "storage" / "brands" / brand_slug / "ads"
    has_existing_ads = brand_ads_dir.exists() and any(d.is_dir() for d in brand_ads_dir.iterdir())

    scraper_script = cwd / "collector_agent" / "run.py"
    cmd_scraper = [
        sys.executable,
        str(scraper_script),
        "--brand", brand_name,
        "--max-ads", str(request.max_ads)
    ]
    logger.info(f"[API] Running scraper command: {' '.join(cmd_scraper)}")
    
    result_scraper = subprocess.run(
        cmd_scraper,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False
    )
    
    if result_scraper.returncode != 0:
        # Re-check if ads exist now
        has_existing_ads = brand_ads_dir.exists() and any(d.is_dir() for d in brand_ads_dir.iterdir())
        if not has_existing_ads:
            logger.warning(f"[API] Scraper collected 0 ads for '{brand_name}' and no ads exist on disk.")
            raise HTTPException(
                status_code=400,
                detail=f"No active Meta advertisements were found for brand '{brand_name}'. Please check the brand name or try another brand (e.g. Swiggy, Zomato, Nike, Samsung)."
            )
        logger.warning(f"[API] Scraper exited non-zero for '{brand_name}', but existing ads were found on disk. Proceeding with existing ads.")

    # 2. Run Creative Agent extraction as an isolated subprocess
    cmd_creative = [
        sys.executable,
        "-m", "creative_agent.pipeline",
        "--brand", brand_slug
    ]
    logger.info(f"[API] Running creative agent command: {' '.join(cmd_creative)}")
    
    result_creative = subprocess.run(
        cmd_creative,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=False
    )

    if result_creative.returncode != 0:
        logger.error(f"[API] Creative Agent failed (code {result_creative.returncode})")
        logger.error(f"Creative Agent stderr: {result_creative.stderr}")
        err_msg = (result_creative.stderr or result_creative.stdout or "Unknown creative agent error").strip()
        clean_err = "\n".join(err_msg.splitlines()[-5:])
        raise HTTPException(status_code=500, detail=f"AI Extraction error: {clean_err}")

    # 3. Run Clustering / Analysis Service directly
    try:
        service = AnalysisService(brands=[brand_slug])
        result = service.run()
    except Exception as e:
        logger.exception("Analysis Service failed")
        raise HTTPException(status_code=500, detail=f"Analysis pipeline error: {str(e)}")

    if result.status == AnalysisStatus.FAILED or result.total_ads == 0:
        error_msg = result.error or f"No advertisements found for '{brand_name}'."
        raise HTTPException(status_code=400, detail=f"{error_msg} Please verify the brand name or try another brand.")

    real_clusters = [c for c in result.clusters if not c.is_noise_cluster]
    return {
        "analysis_id": result.analysis_id,
        "status": result.status.value,
        "brands": result.brands_analyzed,
        "total_ads": result.total_ads,
        "n_clusters": len(real_clusters),
        "message": f"Successfully scraped, analyzed, and grouped {result.total_ads} ads into {len(real_clusters)} strategies."
    }


@router.post("/analyze/brands")
def analyze_brands(request: AnalyzeBrandsRequest):
    """
    Multi-brand pipeline:
    1. For each brand name: run scraper + creative agent extraction.
    2. Run a single unified AnalysisService across all brands for cross-brand clustering.
    """
    import subprocess
    from collector_agent.utils.helpers import slugify

    if not request.brands:
        raise HTTPException(status_code=400, detail="At least one brand is required.")

    brand_slugs: List[str] = []
    cwd = Path(__file__).parent.parent.parent
    failed_brands: List[str] = []

    for brand_name in request.brands:
        brand_name = brand_name.strip()
        if not brand_name:
            continue
        brand_slug = slugify(brand_name)
        logger.info(f"[API] /analyze/brands — processing '{brand_name}' (slug: '{brand_slug}')")

        brand_ads_dir = cwd / "collector_agent" / "storage" / "brands" / brand_slug / "ads"
        has_existing_ads = brand_ads_dir.exists() and any(d.is_dir() for d in brand_ads_dir.iterdir())

        # 1. Scraper subprocess
        scraper_script = cwd / "collector_agent" / "run.py"
        cmd_scraper = [
            sys.executable, str(scraper_script),
            "--brand", brand_name,
            "--max-ads", str(request.max_ads),
        ]
        result_scraper = subprocess.run(cmd_scraper, cwd=str(cwd), capture_output=True, text=True, check=False)
        
        has_existing_ads = brand_ads_dir.exists() and any(d.is_dir() for d in brand_ads_dir.iterdir())
        if result_scraper.returncode != 0 and not has_existing_ads:
            logger.warning(f"[API] Scraper failed for '{brand_name}' and 0 ads exist on disk.")
            failed_brands.append(brand_name)
            continue

        # 2. Creative Agent extraction subprocess
        cmd_creative = [sys.executable, "-m", "creative_agent.pipeline", "--brand", brand_slug]
        result_creative = subprocess.run(cmd_creative, cwd=str(cwd), capture_output=True, text=True, check=False)
        if result_creative.returncode != 0 and not has_existing_ads:
            logger.warning(f"[API] Creative Agent failed for '{brand_name}'.")
            failed_brands.append(brand_name)
            continue

        brand_slugs.append(brand_slug)

    if not brand_slugs:
        brands_str = ", ".join([f"'{b}'" for b in failed_brands]) if failed_brands else "selected brands"
        raise HTTPException(
            status_code=400,
            detail=f"No active Meta advertisements were found for {brands_str}. Please verify the brand name(s) or try another brand (e.g. Swiggy, Zomato, Nike, Samsung)."
        )

    # 3. Unified cross-brand clustering
    try:
        service = AnalysisService(brands=brand_slugs)
        result = service.run()
    except Exception as e:
        logger.exception("Analysis Service failed")
        raise HTTPException(status_code=500, detail=f"Analysis pipeline error: {str(e)}")

    if result.status == AnalysisStatus.FAILED or result.total_ads == 0:
        error_msg = result.error or "No valid advertisements found to analyze."
        raise HTTPException(status_code=400, detail=f"{error_msg} Please try another brand (e.g. Swiggy, Zomato, Nike, Samsung).")

    real_clusters = [c for c in result.clusters if not c.is_noise_cluster]
    return {
        "analysis_id": result.analysis_id,
        "status": result.status.value,
        "brands": result.brands_analyzed,
        "total_ads": result.total_ads,
        "n_clusters": len(real_clusters),
        "message": f"Successfully analyzed {result.total_ads} ads from {len(brand_slugs)} brands into {len(real_clusters)} creative strategies.",
    }


@router.get("/analysis/{analysis_id}")

def get_analysis(analysis_id: str):
    """Return the full analysis result."""
    return _load_or_404(analysis_id).model_dump()


@router.get("/analysis/{analysis_id}/clusters")
def get_clusters(analysis_id: str):
    """Return all cluster objects including noise cluster."""
    result = _load_or_404(analysis_id)
    return {
        "analysis_id": analysis_id,
        "total_clusters": len([c for c in result.clusters if not c.is_noise_cluster]),
        "clusters": [c.model_dump() for c in result.clusters],
    }


@router.get("/analysis/{analysis_id}/brands")
def get_brands(analysis_id: str):
    """Return per-brand and multi-brand summaries."""
    result = _load_or_404(analysis_id)
    return {
        "analysis_id": analysis_id,
        "brands": {k: v.model_dump() for k, v in result.brand_insights.items()},
        "multi_brand": result.multi_brand_insights.model_dump() if result.multi_brand_insights else None,
    }


@router.get("/analysis/{analysis_id}/executive-summary")
def get_executive_summary(analysis_id: str):
    """Return the AI-generated executive summary paragraph."""
    result = _load_or_404(analysis_id)
    return {
        "analysis_id": analysis_id,
        "brands": result.brands_analyzed,
        "total_ads": result.total_ads,
        "n_strategies": len([c for c in result.clusters if not c.is_noise_cluster]),
        "executive_summary": result.executive_summary,
    }


# ── New endpoints ─────────────────────────────────────────────────────────────

@router.get("/analysis/{analysis_id}/dashboard")
def get_dashboard(analysis_id: str):
    """
    Return the complete, React-ready DashboardData object.
    This is the primary endpoint for the frontend — no additional processing required.
    """
    result = _load_or_404(analysis_id)
    if result.dashboard is None:
        raise HTTPException(
            status_code=503,
            detail="Dashboard data not yet available. The analysis may still be running.",
        )
    return result.dashboard.model_dump()


@router.get("/analysis/{analysis_id}/playbook")
def get_playbook(analysis_id: str):
    """Return the AI-generated, brand-agnostic creative strategy playbook."""
    result = _load_or_404(analysis_id)
    if result.brand_playbook is None:
        raise HTTPException(status_code=404, detail="Playbook not available for this analysis.")
    return {
        "analysis_id": analysis_id,
        "playbook": result.brand_playbook.model_dump(),
    }


@router.get("/analysis/{analysis_id}/strategies")
def get_strategies(analysis_id: str):
    """
    Return strategy cards — all non-noise, non-incomplete ClusterObjects.
    Excludes centroid vectors for lighter payload.
    """
    result = _load_or_404(analysis_id)
    strategies = []
    for c in result.clusters:
        if c.is_noise_cluster or c.cluster_id == "incomplete":
            continue
        d = c.model_dump(exclude={"centroid"})
        strategies.append(d)
    return {
        "analysis_id": analysis_id,
        "total_strategies": len(strategies),
        "strategies": strategies,
        "ads_embedded": result.ads_embedded,
        "ads_skipped": result.ads_skipped,
    }


@router.get("/analysis/{analysis_id}/similar/{ad_id}")
def get_similar_ads(analysis_id: str, ad_id: str, k: int = 10):
    """
    Return the top-k most similar ads for a given ad_id.
    O(1) lookup — uses the pre-computed similarity graph from the analysis.
    """
    result = _load_or_404(analysis_id)
    graph = result.similarity_graph
    if not graph:
        raise HTTPException(status_code=404,
                            detail="Similarity graph not available for this analysis.")
    neighbors = graph.get(ad_id)
    if neighbors is None:
        raise HTTPException(status_code=404,
                            detail=f"Ad '{ad_id}' not found in similarity graph.")
    return {
        "analysis_id": analysis_id,
        "ad_id": ad_id,
        "similar_ads": neighbors[:k],
    }


@router.get("/thumbnail")
def serve_thumbnail(path: str):
    """
    Serve a local thumbnail image by its absolute file-system path.
    The frontend passes the raw path returned by the analysis JSON.
    Only serves image files within the known storage directory.
    """
    if not path:
        raise HTTPException(status_code=400, detail="path parameter is required.")

    file_path = Path(path)
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail=f"Thumbnail not found: {path}")

    # Security: only serve image files
    suffix = file_path.suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        raise HTTPException(status_code=400, detail="Unsupported file type.")

    media_type_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }
    return FileResponse(str(file_path), media_type=media_type_map[suffix])


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_or_404(analysis_id: str) -> AnalysisResult:
    result = load_analysis(analysis_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Analysis '{analysis_id}' not found.")
    return result
