"""
Collector Agent Test & Output Inspection Utility
=================================================
Allows you to run the collector agent in test mode and inspect extracted Meta Ads output
directly from the CLI without needing a frontend or downstream pipeline.

Usage:

  1. List all collected brands:
     python test_collector.py --list-brands

  2. Run collector agent for a brand (e.g. up to 5 ads):
     python test_collector.py --brand "Nike" --max-ads 5

  3. Run with visible browser window (for visual debugging):
     python test_collector.py --brand "Adidas" --max-ads 5 --no-headless

  4. Inspect previously extracted ads for a brand:
     python test_collector.py --inspect --brand "Zomato"

  5. Inspect a specific ad by ID:
     python test_collector.py --inspect --brand "Zomato" --ad-id "1000017012938168"
"""

import argparse
import json
import os
import sys
from pathlib import Path

# Fix Windows console UTF-8 output encoding if needed
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Ensure collector_agent package is on sys.path
ROOT_DIR = Path(__file__).parent
COLLECTOR_DIR = ROOT_DIR / "collector_agent"
if str(COLLECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(COLLECTOR_DIR))

import config
from utils.helpers import slugify, now_iso
from datetime import datetime

TEST_RESULTS_DIR = ROOT_DIR / "test_results" / "collector"
TEST_RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def save_test_output(brand_slug: str, content: str, raw_data_flow: list | dict | None = None, title: str = "Test Report") -> Path:
    """Save test output to test_results/collector/<brand_slug>_<timestamp>.txt and _latest.txt."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{brand_slug}_{timestamp}.txt"
    latest_filename = f"{brand_slug}_latest.txt"

    out_file = TEST_RESULTS_DIR / filename
    latest_file = TEST_RESULTS_DIR / latest_filename

    header = f"=== COLLECTOR AGENT TEST OUTPUT ===\nTitle: {title}\nBrand: {brand_slug}\nSaved At: {now_iso()}\n" + "=" * 50 + "\n\n"
    full_text = header + content

    out_file.write_text(full_text, encoding="utf-8")
    latest_file.write_text(full_text, encoding="utf-8")

    if raw_data_flow is not None:
        json_file = TEST_RESULTS_DIR / f"{brand_slug}_data_flow.json"
        json_file.write_text(json.dumps(raw_data_flow, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[DATA FLOW JSON SAVED]: {json_file}")

    print(f"[SAVED] Test output saved to:")
    print(f"   • {out_file}")
    print(f"   • {latest_file}\n")
    return out_file



def get_storage_brands_dir() -> Path:
    return config.OUTPUT_BASE_DIR / "brands"




def list_brands() -> None:
    storage_dir = get_storage_brands_dir()
    print("\n" + "=" * 65)
    print("  COLLECTED BRANDS IN STORAGE")
    print("=" * 65)

    if not storage_dir.exists() or not any(storage_dir.iterdir()):
        print("  No brand data found in storage.")
        print(f"  Storage location: {storage_dir}")
        print("=" * 65 + "\n")
        return

    print(f"{'Brand Slug':<20} | {'Ads':>5} | {'Images':>7} | {'Videos':>7} | {'Report Date'}")
    print("-" * 65)

    for brand_dir in sorted(storage_dir.iterdir()):
        if not brand_dir.is_dir():
            continue

        report_file = brand_dir / "brand_report.json"
        ads_dir = brand_dir / "ads"
        ads_count = sum(1 for p in ads_dir.iterdir() if p.is_dir()) if ads_dir.exists() else 0

        images_count = 0
        videos_count = 0
        completed_at = "N/A"

        if report_file.exists():
            try:
                report = json.loads(report_file.read_text(encoding="utf-8"))
                images_count = report.get("images", 0)
                videos_count = report.get("videos", 0)
                completed_at = report.get("completed_at", "N/A")[:19].replace("T", " ")
            except Exception:
                pass

        print(f"{brand_dir.name:<20} | {ads_count:>5} | {images_count:>7} | {videos_count:>7} | {completed_at}")

    print("=" * 65 + "\n")


class OutputBuffer:
    def __init__(self):
        self.lines = []

    def print(self, *args, **kwargs):
        sep = kwargs.get("sep", " ")
        text = sep.join(str(a) for a in args)
        print(text)
        self.lines.append(text)

    def get_text(self) -> str:
        return "\n".join(self.lines)


def inspect_brand(brand_name: str, ad_id_filter: str | None = None) -> None:
    brand_slug = slugify(brand_name)
    brand_dir = get_storage_brands_dir() / brand_slug
    buf = OutputBuffer()
    collected_records = []

    buf.print("\n" + "=" * 75)
    buf.print(f"  INSPECTING EXTRACTED ADS FOR BRAND: '{brand_name}' (slug: {brand_slug})")
    buf.print("=" * 75)

    if not brand_dir.exists():
        buf.print(f"[!] No collected data found for brand '{brand_name}' at:")
        buf.print(f"   {brand_dir}")
        buf.print(f"   Run collection first using: python test_collector.py --brand \"{brand_name}\"")
        buf.print("=" * 75 + "\n")
        save_test_output(brand_slug, buf.get_text(), title=f"Collector Inspection — {brand_name}")
        return

    # Check report
    report_file = brand_dir / "brand_report.json"
    if report_file.exists():
        try:
            report = json.loads(report_file.read_text(encoding="utf-8"))
            buf.print(f"[REPORT] SUMMARY REPORT:")
            buf.print(f"   - Total Ads Collected : {report.get('ads_collected', 0)}")
            buf.print(f"   - Images Downloaded   : {report.get('images', 0)}")
            buf.print(f"   - Videos Downloaded   : {report.get('videos', 0)}")
            buf.print(f"   - Duration            : {report.get('duration_seconds', 0)} seconds")
            buf.print(f"   - Collection Date     : {report.get('completed_at', 'N/A')}")
            buf.print("-" * 75)
        except Exception:
            pass

    ads_dir = brand_dir / "ads"
    if not ads_dir.exists():
        buf.print("   No ads directory found.")
        buf.print("=" * 75 + "\n")
        save_test_output(brand_slug, buf.get_text(), title=f"Collector Inspection — {brand_name}")
        return

    ad_folders = [d for d in sorted(ads_dir.iterdir()) if d.is_dir()]
    if not ad_folders:
        buf.print("   No ad folders found.")
        buf.print("=" * 75 + "\n")
        save_test_output(brand_slug, buf.get_text(), title=f"Collector Inspection — {brand_name}")
        return

    # If single ad inspect requested
    if ad_id_filter:
        target_folder = ads_dir / ad_id_filter
        if not target_folder.exists():
            buf.print(f"[!] Ad ID '{ad_id_filter}' not found under {ads_dir}")
            save_test_output(brand_slug, buf.get_text(), title=f"Collector Inspection — {brand_name} ({ad_id_filter})")
            return
        _inspect_single_ad(target_folder, buf)
        meta_f = target_folder / "metadata.json"
        if meta_f.exists():
            try:
                collected_records.append(json.loads(meta_f.read_text(encoding="utf-8")))
            except Exception:
                pass
        save_test_output(brand_slug, buf.get_text(), raw_data_flow=collected_records, title=f"Collector Inspection — {brand_name} ({ad_id_filter})")
        return

    # Overview table of ads
    buf.print(f"\n[ADS] EXTRACTED ADS LIST ({len(ad_folders)} total):")
    buf.print(f"{'Ad ID':<18} | {'Type':<8} | {'Status':<6} | {'Media Files':<15} | {'Copy Preview'}")
    buf.print("-" * 75)

    for d in ad_folders:
        meta_file = d / "metadata.json"
        if not meta_file.exists():
            buf.print(f"{d.name:<18} | [NO METADATA]")
            continue

        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            collected_records.append(meta)
            ad_id = meta.get("ad_id", d.name)
            media_type = meta.get("media_type", "unknown")
            is_active = "Active" if meta.get("is_active") else "Inactive"

            imgs = len(meta.get("local_images", []))
            vids = len(meta.get("local_videos", []))
            media_str = f"{imgs} img, {vids} vid"

            body = (meta.get("ad_creative_body") or meta.get("ad_creative_title") or "").replace("\n", " ")
            if len(body) > 30:
                body = body[:27] + "..."
            elif not body:
                body = "(no text copy)"

            buf.print(f"{ad_id:<18} | {media_type:<8} | {is_active:<6} | {media_str:<15} | {body}")
        except Exception as e:
            buf.print(f"{d.name:<18} | Error loading metadata: {e}")

    buf.print("-" * 75)
    buf.print(f"[TIP] Inspect details of a specific ad with:")
    buf.print(f"   python test_collector.py --inspect --brand \"{brand_name}\" --ad-id {ad_folders[0].name}")
    buf.print("=" * 75 + "\n")

    save_test_output(brand_slug, buf.get_text(), raw_data_flow=collected_records, title=f"Collector Inspection — {brand_name}")



def _inspect_single_ad(ad_dir: Path, buf: OutputBuffer | None = None) -> None:
    meta_file = ad_dir / "metadata.json"
    raw_file = ad_dir / "raw_graphql.json"
    if buf is None:
        buf = OutputBuffer()

    buf.print("\n" + "=" * 75)
    buf.print(f"[INSPECT] DETAILED AD INSPECTION: {ad_dir.name}")
    buf.print("=" * 75)
    buf.print(f"Directory: {ad_dir}")

    if meta_file.exists():
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            buf.print("\n[METADATA] NORMALIZED METADATA (metadata.json):")
            buf.print(f"  - Ad ID         : {meta.get('ad_id')}")
            buf.print(f"  - Page Name     : {meta.get('page_name')} (ID: {meta.get('page_id')})")
            buf.print(f"  - Media Type    : {meta.get('media_type')} (Count: {meta.get('media_count')})")
            buf.print(f"  - Active Status : {meta.get('is_active')}")
            buf.print(f"  - Start Date    : {meta.get('start_date')}")
            buf.print(f"  - End Date      : {meta.get('end_date')}")
            buf.print(f"  - CTA Text      : {meta.get('cta_text')}")
            buf.print(f"  - CTA URL       : {meta.get('cta_url')}")
            buf.print(f"  - Ad URL        : {meta.get('ad_url')}")
            buf.print(f"  - Platforms     : {', '.join(meta.get('publisher_platforms', []))}")
            buf.print(f"  - Download Status: {meta.get('download_status')}")
            buf.print(f"  - Local Images  : {meta.get('local_images')}")
            buf.print(f"  - Local Videos  : {meta.get('local_videos')}")
            buf.print(f"  - Thumbnail     : {meta.get('thumbnail')}")

            buf.print("\n[COPY] AD COPY & TEXT:")
            buf.print(f"  [Title]   : {meta.get('ad_creative_title') or '(None)'}")
            buf.print(f"  [Body]    : {meta.get('ad_creative_body') or '(None)'}")
            buf.print(f"  [Caption] : {meta.get('ad_creative_caption') or '(None)'}")

        except Exception as e:
            buf.print(f"[!] Error reading metadata.json: {e}")
    else:
        buf.print("[!] metadata.json missing!")

    buf.print(f"\n[FILES] FILES ON DISK:")
    for item in ad_dir.iterdir():
        size_kb = round(item.stat().st_size / 1024, 1)
        buf.print(f"  - {item.name:<25} ({size_kb} KB)")

    if raw_file.exists():
        buf.print(f"\n[GRAPHQL] RAW GRAPHQL PAYLOAD (raw_graphql.json): Exists ({round(raw_file.stat().st_size / 1024, 1)} KB)")

    buf.print("=" * 75 + "\n")



def run_test_collection(
    brand: str,
    max_ads: int = 5,
    country: str = config.DEFAULT_COUNTRY,
    status: str = config.DEFAULT_AD_STATUS,
    no_headless: bool = False,
) -> None:
    if no_headless:
        os.environ["HEADLESS"] = "false"
        import importlib
        importlib.reload(config)

    from utils.logger import get_logger
    brand_slug = slugify(brand)
    logger = get_logger("test_collector", log_dir=config.LOGS_DIR, brand_slug=brand_slug)

    print("\n" + "=" * 75)
    print(f"[START] RUNNING COLLECTOR AGENT TEST")
    print(f"   Brand    : {brand}")
    print(f"   Max Ads  : {max_ads}")
    print(f"   Country  : {country}")
    print(f"   Status   : {status}")
    print(f"   Headless : {not no_headless}")
    print("=" * 75 + "\n")

    from agent import CollectorAgent

    agent = CollectorAgent(
        brand=brand,
        country=country,
        status=status,
        max_ads=max_ads,
        output_dir=config.OUTPUT_BASE_DIR,
    )

    stats = agent.run()

    print("\n" + "=" * 75)
    print(f"[COMPLETE] COLLECTION TEST COMPLETED")
    print(f"   Total Collected: {stats.get('total_collected', 0)}")
    print(f"   Images: {stats.get('total_images_downloaded', 0)} | Videos: {stats.get('total_videos_downloaded', 0)}")
    print(f"   Output Folder: {stats.get('brand_dir')}")
    print("=" * 75)

    # Immediately inspect the extracted brand ads
    inspect_brand(brand)



def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="test_collector",
        description="Meta Ads Library Collector Agent — Test & Inspection Tool",
    )
    parser.add_argument(
        "--brand",
        default="Nike",
        help="Brand name to collect or inspect (default: 'Nike').",
    )
    parser.add_argument(
        "--max-ads",
        type=int,
        default=5,
        help="Max ads to extract during test run (default: 5).",
    )
    parser.add_argument(
        "--country",
        default=config.DEFAULT_COUNTRY,
        help=f"Country code filter (default: {config.DEFAULT_COUNTRY}).",
    )
    parser.add_argument(
        "--status",
        default=config.DEFAULT_AD_STATUS,
        choices=["all", "active", "inactive"],
        help=f"Ad status filter (default: {config.DEFAULT_AD_STATUS}).",
    )
    parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Show browser window during test collection.",
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect existing collected output without re-running scraping.",
    )
    parser.add_argument(
        "--ad-id",
        help="Inspect a specific ad ID under the brand storage folder.",
    )
    parser.add_argument(
        "--list-brands",
        action="store_true",
        help="List all brands available in local storage.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.list_brands:
        list_brands()
        return

    if args.inspect or args.ad_id:
        inspect_brand(args.brand, ad_id_filter=args.ad_id)
        return

    # Default: Run collection test
    run_test_collection(
        brand=args.brand,
        max_ads=args.max_ads,
        country=args.country,
        status=args.status,
        no_headless=args.no_headless,
    )


if __name__ == "__main__":
    main()
