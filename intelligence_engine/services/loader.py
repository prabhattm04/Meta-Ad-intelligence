"""
Loader service — discovers and loads creative recipe JSON files from disk.

Scans the Collector Agent storage tree:
  collector_agent/storage/brands/{brand}/ads/{ad_id}/creative_recipe.json
                                                     creative_signature.json  (legacy)
"""

import json
import logging
from pathlib import Path
from typing import List, Optional

from ..models.recipe import CreativeRecipe

logger = logging.getLogger("intelligence_engine.loader")

# Prefer the new schema; fall back to older file names
_RECIPE_FILENAMES = ["creative_recipe.json", "creative_signature.json"]

STORAGE_ROOT = (
    Path(__file__).parent.parent.parent / "collector_agent" / "storage" / "brands"
)


def available_brands() -> List[str]:
    """Return all brand names that have collected data."""
    if not STORAGE_ROOT.exists():
        return []
    return sorted(d.name for d in STORAGE_ROOT.iterdir() if d.is_dir())


def load_recipes(brands: List[str]) -> List[CreativeRecipe]:
    """
    Load all creative recipes for the given brands.

    Returns a list of CreativeRecipe objects. Skips any ad folder that
    has no recipe file or a malformed JSON.
    """
    recipes: List[CreativeRecipe] = []

    for brand in brands:
        brand_dir = STORAGE_ROOT / brand / "ads"
        if not brand_dir.exists():
            logger.warning(f"[Loader] Brand folder not found: {brand_dir}")
            continue

        ad_folders = sorted(d for d in brand_dir.iterdir() if d.is_dir())
        logger.info(f"[Loader] {brand}: {len(ad_folders)} ad folders found")

        for ad_folder in ad_folders:
            recipe = _load_single(ad_folder, brand)
            if recipe is not None:
                recipes.append(recipe)

    logger.info(f"[Loader] Total recipes loaded: {len(recipes)}")
    return recipes


def _load_single(ad_folder: Path, brand: str) -> Optional[CreativeRecipe]:
    """Load one recipe from an ad folder. Returns None if not loadable."""
    recipe_path: Optional[Path] = None
    for fname in _RECIPE_FILENAMES:
        candidate = ad_folder / fname
        if candidate.exists():
            recipe_path = candidate
            break

    if recipe_path is None:
        logger.debug(f"[Loader] No recipe file in {ad_folder.name} — skipping")
        return None

    try:
        with open(recipe_path, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning(f"[Loader] Failed to read {recipe_path}: {e}")
        return None

    # Skip critical error results lacking metadata
    if "error" in data and "metadata" not in data:
        logger.debug(f"[Loader] {ad_folder.name} is a critical error result — skipping")
        return None

    try:
        recipe = CreativeRecipe.model_validate(data)
    except Exception as e:
        logger.warning(f"[Loader] Parse failed for {ad_folder.name}: {e}")
        return None

    # Backfill brand from folder path if schema didn't carry it
    if not recipe.brand:
        recipe.brand = brand

    if not recipe.has_usable_embedding():
        logger.warning(f"[Loader] {ad_folder.name}: embedding_text missing or empty")

    return recipe
