"""
Creative Agent Test & Recipe Inspection Utility
=================================================
Allows you to run the Creative Agent on collected Meta ads and inspect extracted
creative recipes directly from the CLI without needing a frontend or full pipeline.

Usage:

  1. List recipe status for all brands:
     python test_creative.py --list-brands

  2. Run creative agent for a brand (e.g. Plix):
     python test_creative.py --brand "plix"

  3. Force re-analysis of a brand (override existing recipes):
     python test_creative.py --brand "plix" --force

  4. Run creative agent for a single ad ID:
     python test_creative.py --brand "plix" --ad-id "1593449608624161"

  5. Inspect extracted recipes for a brand without running AI:
     python test_creative.py --inspect --brand "plix"

  6. Inspect detailed recipe of a single ad:
     python test_creative.py --inspect --brand "plix" --ad-id "1593449608624161"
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

ROOT_DIR = Path(__file__).parent
STORAGE_ROOT = ROOT_DIR / "collector_agent" / "storage" / "brands"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from creative_agent.pipeline import discover_ad_folders, run_pipeline
from collector_agent.utils.helpers import slugify, now_iso
from datetime import datetime

TEST_RESULTS_DIR = ROOT_DIR / "test_results" / "creative"
TEST_RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def save_test_output(brand_slug: str, content: str, raw_data_flow: list | dict | None = None, title: str = "Creative Test Report") -> Path:
    """Save test output to test_results/creative/<brand_slug>_<timestamp>.txt and _latest.txt."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{brand_slug}_{timestamp}.txt"
    latest_filename = f"{brand_slug}_latest.txt"

    out_file = TEST_RESULTS_DIR / filename
    latest_file = TEST_RESULTS_DIR / latest_filename

    header = f"=== CREATIVE AGENT TEST OUTPUT ===\nTitle: {title}\nBrand: {brand_slug}\nSaved At: {now_iso()}\n" + "=" * 50 + "\n\n"
    full_text = header + content

    out_file.write_text(full_text, encoding="utf-8")
    latest_file.write_text(full_text, encoding="utf-8")

    if raw_data_flow is not None:
        json_file = TEST_RESULTS_DIR / f"{brand_slug}_data_flow.json"
        json_file.write_text(json.dumps(raw_data_flow, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"[DATA FLOW JSON SAVED]: {json_file}")

    print(f"[SAVED] Creative test output saved to:")
    print(f"   • {out_file}")
    print(f"   • {latest_file}\n")
    return out_file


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


def list_brands() -> None:
    print("\n" + "=" * 75)
    print("  CREATIVE AGENT — BRAND RECIPE STATUS")
    print("=" * 75)

    if not STORAGE_ROOT.exists() or not any(STORAGE_ROOT.iterdir()):
        print("  No brand data found in storage.")
        print(f"  Storage location: {STORAGE_ROOT}")
        print("=" * 75 + "\n")
        return

    print(f"{'Brand':<20} | {'Total Ads':>9} | {'Recipes':>8} | {'Valid Recipes':>13} | {'Missing':>8}")
    print("-" * 75)

    for brand_dir in sorted(STORAGE_ROOT.iterdir()):
        if not brand_dir.is_dir():
            continue

        ads_dir = brand_dir / "ads"
        if not ads_dir.exists():
            continue

        ad_folders = [d for d in ads_dir.iterdir() if d.is_dir()]
        total_ads = len(ad_folders)
        recipe_count = 0
        valid_count = 0

        for d in ad_folders:
            rf = d / "creative_recipe.json"
            if rf.exists():
                recipe_count += 1
                try:
                    data = json.loads(rf.read_text(encoding="utf-8"))
                    if "error" not in data and (data.get("dominant_framework") or data.get("taxonomy") or data.get("recipe")):
                        valid_count += 1
                except Exception:
                    pass

        missing_count = total_ads - valid_count
        print(f"{brand_dir.name:<20} | {total_ads:>9} | {recipe_count:>8} | {valid_count:>13} | {missing_count:>8}")

    print("=" * 75 + "\n")


def inspect_brand_recipes(brand_name: str, ad_id_filter: str | None = None) -> None:
    brand_slug = slugify(brand_name)
    brand_dir = STORAGE_ROOT / brand_slug
    buf = OutputBuffer()
    recipe_records = []

    buf.print("\n" + "=" * 80)
    buf.print(f"  INSPECTING CREATIVE RECIPES FOR BRAND: '{brand_name}' (slug: {brand_slug})")
    buf.print("=" * 80)

    if not brand_dir.exists():
        buf.print(f"[!] No collected brand data found at:")
        buf.print(f"   {brand_dir}")
        buf.print(f"   First collect ads using: python test_collector.py --brand \"{brand_name}\"")
        buf.print("=" * 80 + "\n")
        save_test_output(brand_slug, buf.get_text(), title=f"Creative Inspection — {brand_name}")
        return

    ads_dir = brand_dir / "ads"
    if not ads_dir.exists():
        buf.print("   No ads directory found.")
        buf.print("=" * 80 + "\n")
        save_test_output(brand_slug, buf.get_text(), title=f"Creative Inspection — {brand_name}")
        return

    ad_folders = [d for d in sorted(ads_dir.iterdir()) if d.is_dir()]
    if not ad_folders:
        buf.print("   No ad folders found.")
        buf.print("=" * 80 + "\n")
        save_test_output(brand_slug, buf.get_text(), title=f"Creative Inspection — {brand_name}")
        return

    # If single ad inspect requested
    if ad_id_filter:
        target_folder = ads_dir / ad_id_filter
        if not target_folder.exists():
            buf.print(f"[!] Ad ID '{ad_id_filter}' not found under {ads_dir}")
            save_test_output(brand_slug, buf.get_text(), title=f"Creative Inspection — {brand_name} ({ad_id_filter})")
            return
        _inspect_single_recipe(target_folder, buf)
        rf_single = target_folder / "creative_recipe.json"
        if rf_single.exists():
            try:
                recipe_records.append(json.loads(rf_single.read_text(encoding="utf-8")))
            except Exception:
                pass
        save_test_output(brand_slug, buf.get_text(), raw_data_flow=recipe_records, title=f"Creative Inspection — {brand_name} ({ad_id_filter})")
        return

    buf.print(f"\n[RECIPES] CREATIVE RECIPES BREAKDOWN ({len(ad_folders)} total ads):")
    buf.print(f"{'Ad ID':<18} | {'Framework':<18} | {'Visual Hook':<18} | {'Copy Hook':<16} | {'Status'}")
    buf.print("-" * 80)

    valid_recipes = 0
    errors_count = 0
    missing_count = 0

    for d in ad_folders:
        rf = d / "creative_recipe.json"
        if not rf.exists():
            missing_count += 1
            buf.print(f"{d.name:<18} | {'(No Recipe)':<18} | {'-':<18} | {'-':<16} | [MISSING]")
            continue

        try:
            data = json.loads(rf.read_text(encoding="utf-8"))
            recipe_records.append(data)

            if "error" in data:
                errors_count += 1
                err_msg = data.get("error", "Unknown error")
                if len(err_msg) > 25:
                    err_msg = err_msg[:22] + "..."
                buf.print(f"{d.name:<18} | {'ERROR':<18} | {'-':<18} | {'-':<16} | [FAILED: {err_msg}]")
                continue

            valid_recipes += 1

            # Extract fields handling flat schema, dict value schema, and taxonomy schema
            def _get_val(obj, key):
                if isinstance(obj, dict):
                    v = obj.get(key)
                    if isinstance(v, dict) and "value" in v:
                        v = v["value"]
                    if isinstance(v, list):
                        v = ", ".join(str(x) for x in v)
                    return v
                return None

            tax = data.get("taxonomy") or {}
            rec = data.get("recipe") or {}

            framework = _get_val(data, "dominant_framework") or _get_val(tax, "creative_framework") or _get_val(tax, "dominant_framework") or _get_val(rec, "framework") or "N/A"
            v_hook    = _get_val(data, "visual_hook") or _get_val(tax, "hook_type") or _get_val(tax, "visual_hook") or _get_val(rec, "visual_hook") or "N/A"
            c_hook    = _get_val(data, "copy_hook") or _get_val(tax, "cta_strategy") or _get_val(tax, "copy_hook") or _get_val(rec, "copy_hook") or "N/A"

            framework = str(framework)
            v_hook = str(v_hook)
            c_hook = str(c_hook)

            if len(framework) > 17:
                framework = framework[:15] + ".."
            if len(v_hook) > 17:
                v_hook = v_hook[:15] + ".."
            if len(c_hook) > 15:
                c_hook = c_hook[:13] + ".."

            buf.print(f"{d.name:<18} | {framework:<18} | {v_hook:<18} | {c_hook:<16} | [OK]")

        except Exception as e:
            buf.print(f"{d.name:<18} | JSON Error: {e}")

    buf.print("-" * 80)
    buf.print(f"[SUMMARY] Total Ads: {len(ad_folders)} | Valid Recipes: {valid_recipes} | Failed: {errors_count} | Missing: {missing_count}")
    if ad_folders:
        buf.print(f"[TIP] Inspect detailed recipe of a specific ad with:")
        buf.print(f"   python test_creative.py --inspect --brand \"{brand_name}\" --ad-id {ad_folders[0].name}")
    buf.print("=" * 80 + "\n")

    save_test_output(brand_slug, buf.get_text(), raw_data_flow=recipe_records, title=f"Creative Inspection — {brand_name}")



def _inspect_single_recipe(ad_dir: Path, buf: OutputBuffer | None = None) -> None:
    rf = ad_dir / "creative_recipe.json"
    meta_file = ad_dir / "metadata.json"
    if buf is None:
        buf = OutputBuffer()

    buf.print("\n" + "=" * 80)
    buf.print(f"[INSPECT] DETAILED CREATIVE RECIPE: {ad_dir.name}")
    buf.print("=" * 80)
    buf.print(f"Directory: {ad_dir}")

    if meta_file.exists():
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            buf.print(f"\n[AD INFO]")
            buf.print(f"  • Brand/Page  : {meta.get('page_name')}")
            buf.print(f"  • Media Type  : {meta.get('media_type')}")
            buf.print(f"  • CTA Text    : {meta.get('cta_text')}")
            buf.print(f"  • Text Copy   : {(meta.get('ad_creative_body') or '(none)')[:100]}...")
        except Exception:
            pass

    if not rf.exists():
        buf.print(f"\n[!] creative_recipe.json is missing for ad {ad_dir.name}")
        buf.print(f"    Run analysis first: python test_creative.py --brand {ad_dir.parent.parent.name} --ad-id {ad_dir.name}")
        buf.print("=" * 80 + "\n")
        return

    try:
        data = json.loads(rf.read_text(encoding="utf-8"))

        if "error" in data:
            buf.print(f"\n[!] RECIPE ANALYSIS RECORDED AN ERROR:")
            buf.print(f"    Error: {data.get('error')}")
            buf.print("=" * 80 + "\n")
            return

        buf.print(f"\n[RECIPE] EXTRACTED CREATIVE SIGNATURE (creative_recipe.json):")
        buf.print(json.dumps(data, indent=2, ensure_ascii=False))

    except Exception as e:
        buf.print(f"[!] Error loading creative_recipe.json: {e}")

    buf.print("=" * 80 + "\n")



def run_creative_test(brand: str, ad_id: str | None = None, force: bool = False) -> None:
    brand_slug = slugify(brand)
    brand_dir = STORAGE_ROOT / brand_slug

    print("\n" + "=" * 80)
    print(f"[START] RUNNING CREATIVE AGENT TEST")
    print(f"   Brand : {brand} (slug: {brand_slug})")
    print(f"   Ad ID : {ad_id or 'ALL ADS'}")
    print(f"   Force : {force}")
    print("=" * 80 + "\n")

    if not brand_dir.exists():
        print(f"[!] Brand folder not found in storage: {brand_dir}")
        print(f"    Collect ads first: python test_collector.py --brand \"{brand}\"")
        return

    if ad_id:
        ad_folder = brand_dir / "ads" / ad_id
        if not ad_folder.exists():
            print(f"[!] Target ad ID folder not found: {ad_folder}")
            return
        ad_folders = [ad_folder]
    else:
        ad_folders = discover_ad_folders(brand=brand_slug)

    if not ad_folders:
        print(f"[!] No ad folders found under {brand_dir}")
        return

    print(f"Found {len(ad_folders)} ad folder(s) to analyze with Multimodal AI...")
    counts = run_pipeline(ad_folders, force=force)

    print("\n" + "=" * 80)
    print(f"[COMPLETE] CREATIVE ANALYSIS TEST COMPLETE")
    print(f"   Total Ads Analyzed : {counts.get('total', len(ad_folders))}")
    print(f"   Success           : {counts.get('success', 0)}")
    print(f"   Failed            : {counts.get('failed', 0)}")
    print(f"   Skipped           : {counts.get('skipped', 0)}")
    print("=" * 80)

    # Immediately inspect brand recipes
    inspect_brand_recipes(brand)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="test_creative",
        description="Creative Agent — Multimodal Recipe Extraction Test & Inspection Tool",
    )
    parser.add_argument(
        "--brand",
        default="plix",
        help="Brand name to analyze or inspect (default: 'plix').",
    )
    parser.add_argument(
        "--ad-id",
        help="Target a specific ad ID under brand storage.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-analyzing ads even if creative_recipe.json exists.",
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect existing creative recipes without running AI analysis.",
    )
    parser.add_argument(
        "--list-brands",
        action="store_true",
        help="List all brands and creative recipe availability.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.list_brands:
        list_brands()
        return

    if args.inspect:
        inspect_brand_recipes(args.brand, ad_id_filter=args.ad_id)
        return

    # Default: Run creative analysis
    run_creative_test(brand=args.brand, ad_id=args.ad_id, force=args.force)


if __name__ == "__main__":
    main()
