"""
Collector Agent — CLI Entry Point
===================================
Usage examples:

  # Basic — collect up to 100 ads for Nike (default)
  python run.py --brand "Nike"

  # Specific country, only active ads, unlimited collection
  python run.py --brand "Zara" --country IN --status active --max-ads 0

  # Run with visible browser window for debugging
  python run.py --brand "Adidas" --no-headless

  # Custom output directory
  python run.py --brand "Apple" --output-dir ./my_output
"""

import argparse
import sys
import os
from pathlib import Path

# ── Make sure collector_agent/ is on the path ─────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))

import config
from utils.logger import get_logger
from utils.helpers import slugify


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="collector_agent",
        description="Meta Ads Library Collector Agent — downloads ads and saves metadata locally.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    parser.add_argument(
        "--brand",
        required=True,
        help="Brand name to search in the Meta Ads Library.",
    )
    parser.add_argument(
        "--country",
        default=config.DEFAULT_COUNTRY,
        help=f"Country code filter (default: {config.DEFAULT_COUNTRY}). Use 'ALL' for global.",
    )
    parser.add_argument(
        "--status",
        default=config.DEFAULT_AD_STATUS,
        choices=["all", "active", "inactive"],
        help=f"Ad status filter (default: {config.DEFAULT_AD_STATUS}).",
    )
    parser.add_argument(
        "--max-ads",
        type=int,
        default=config.DEFAULT_MAX_ADS,
        help=f"Maximum ads to collect per run. 0 = unlimited (default: {config.DEFAULT_MAX_ADS}).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=config.OUTPUT_BASE_DIR,
        help=f"Base output directory (default: {config.OUTPUT_BASE_DIR}).",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Show the browser window (useful for debugging).",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # Override headless from CLI flag
    if args.no_headless:
        os.environ["HEADLESS"] = "false"
        # Re-import so config picks it up
        import importlib
        importlib.reload(config)

    # Init logger with file output
    brand_slug = slugify(args.brand)
    logger = get_logger(
        "collector_agent.main",
        log_dir=config.LOGS_DIR,
        brand_slug=brand_slug,
    )

    logger.info(f"Starting collection for brand: [bold]{args.brand}[/bold]")

    # Import here so config overrides are applied first
    from agent import CollectorAgent

    agent = CollectorAgent(
        brand=args.brand,
        country=args.country,
        status=args.status,
        max_ads=args.max_ads,
        output_dir=args.output_dir,
    )

    stats = agent.run()

    # Exit non-zero if nothing was collected
    if stats["total_collected"] == 0:
        logger.warning(
            "No ads were collected. "
            "This may be due to rate-limiting, CAPTCHA, or an empty search result. "
            "Try running with --no-headless to inspect the browser."
        )
        sys.exit(1)

    sys.exit(0)


if __name__ == "__main__":
    main()
