"""
Pipeline — CLI entry point for the Creative Intelligence Agent.

Usage:
    python -m creative_agent.pipeline --ad-path <path>
    python -m creative_agent.pipeline --brand samsung
    python -m creative_agent.pipeline --all
    python -m creative_agent.pipeline --brand samsung --force
"""

import argparse
import json
import logging
import sys
from pathlib import Path

from . import analyzer
from .gemini_client import GeminiClient

# ── Logging ───────────────────────────────────────────────────────────────────

LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOG_DIR / "creative_agent.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger("creative_agent.pipeline")

# ── Constants ─────────────────────────────────────────────────────────────────

STORAGE_ROOT = Path(__file__).parent.parent / "collector_agent" / "storage" / "brands"
OUTPUT_FILENAME = "creative_recipe.json"


# ── Discovery ─────────────────────────────────────────────────────────────────

def discover_ad_folders(brand: str = None) -> list:
    """Return sorted list of ad folder Paths."""
    if not STORAGE_ROOT.exists():
        logger.error(f"Storage root not found: {STORAGE_ROOT}")
        return []

    if brand:
        ads_dir = STORAGE_ROOT / brand / "ads"
        if not ads_dir.exists():
            logger.error(f"Brand folder not found: {ads_dir}")
            return []
        return sorted(d for d in ads_dir.iterdir() if d.is_dir())

    folders = []
    for brand_dir in sorted(STORAGE_ROOT.iterdir()):
        ads_dir = brand_dir / "ads"
        if ads_dir.exists():
            folders.extend(sorted(d for d in ads_dir.iterdir() if d.is_dir()))
    return folders


# ── Runner ────────────────────────────────────────────────────────────────────

def run_pipeline(ad_folders: list, force: bool = False):
    total = len(ad_folders)
    counts = {"success": 0, "failed": 0, "skipped": 0}

    logger.info(f"[Pipeline] Starting | ads={total} | force={force}")

    for i, ad_folder in enumerate(ad_folders, 1):
        ad_id = ad_folder.name
        output_path = ad_folder / OUTPUT_FILENAME

        # Skip already-analyzed valid ads unless --force
        if output_path.exists() and not force:
            try:
                with open(output_path, "r", encoding="utf-8") as f:
                    existing_data = json.load(f)
                if "error" not in existing_data and (existing_data.get("taxonomy") or existing_data.get("recipe")):
                    logger.info(f"[Pipeline] [{i}/{total}] SKIP (valid recipe exists) | {ad_id}")
                    counts["skipped"] += 1
                    continue
                else:
                    logger.info(f"[Pipeline] [{i}/{total}] RETRYING (previous run recorded error '{existing_data.get('error')}') | {ad_id}")
            except Exception:
                pass

        logger.info(f"[Pipeline] [{i}/{total}] Analyzing | {ad_id}")
        result = analyzer.analyze_ad(ad_folder)

        try:
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

            if "error" in result:
                logger.warning(f"[Pipeline] [{i}/{total}] ERROR | {ad_id} | {result['error']}")
                counts["failed"] += 1
            else:
                logger.info(f"[Pipeline] [{i}/{total}] OK | {ad_id}")
                counts["success"] += 1

        except OSError as e:
            logger.critical(f"[Pipeline] [{i}/{total}] DISK WRITE FAILED | {ad_id}: {e}")
            counts["failed"] += 1

    logger.info(
        f"\n[Pipeline] -- DONE -----------------------------\n"
        f"  Total   : {total}\n"
        f"  Success : {counts['success']}\n"
        f"  Failed  : {counts['failed']}\n"
        f"  Skipped : {counts['skipped']}\n"
        f"------------------------------------------------"
    )
    return counts


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Creative Recipe Extraction Agent — extract creative signatures from ads"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--ad-path", type=Path, help="Single ad folder path")
    group.add_argument("--brand",   type=str,  help="Brand name (e.g. samsung)")
    group.add_argument("--all",     action="store_true", help="All brands")

    parser.add_argument("--force", action="store_true",
                        help="Re-analyze ads that already have creative_recipe.json")
    args = parser.parse_args()

    # Fail fast if API key is missing
    try:
        GeminiClient()
    except EnvironmentError as e:
        logger.critical(f"[Pipeline] STARTUP FAILED: {e}")
        sys.exit(1)

    # Discover folders
    if args.ad_path:
        if not args.ad_path.exists():
            logger.critical(f"[Pipeline] Path not found: {args.ad_path}")
            sys.exit(1)
        ad_folders = [args.ad_path]
    elif args.brand:
        ad_folders = discover_ad_folders(brand=args.brand)
    else:
        ad_folders = discover_ad_folders()

    if not ad_folders:
        logger.warning("[Pipeline] No ad folders found. Nothing to do.")
        sys.exit(0)

    run_pipeline(ad_folders, force=args.force)


if __name__ == "__main__":
    main()
