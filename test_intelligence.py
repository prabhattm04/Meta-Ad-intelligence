"""
Intelligence Engine Test & Pipeline Data Flow Inspector Utility
================================================================
Allows you to run the Intelligence Engine for specific brands, inspect the full 10-step
analysis pipeline, verify outputs passed to the Frontend, and save all results to test_results/intelligence/.

Usage:

  1. List all available brands ready for Intelligence Engine analysis:
     python test_intelligence.py --list-brands

  2. Run Intelligence Engine analysis for a single brand (e.g. Plix):
     python test_intelligence.py --brand "plix"

  3. Run multi-brand analysis (e.g. Plix, Zomato):
     python test_intelligence.py --brand "plix,zomato"

  4. Inspect existing saved analysis JSON for a brand:
     python test_intelligence.py --inspect --brand "plix"
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# Fix Windows console UTF-8 output encoding if needed
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

ROOT_DIR = Path(__file__).parent
INTELLIGENCE_DIR = ROOT_DIR / "intelligence_engine"
TEST_RESULTS_DIR = ROOT_DIR / "test_results" / "intelligence"
TEST_RESULTS_DIR.mkdir(parents=True, exist_ok=True)

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from intelligence_engine.services.loader import available_brands, STORAGE_ROOT
from intelligence_engine.services.analysis_service import AnalysisService, ANALYSES_DIR
from collector_agent.utils.helpers import slugify, now_iso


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


def save_test_output(brand_slug: str, text_content: str, raw_json_data: dict | None = None, title: str = "Intelligence Test Report") -> Path:
    """Save text report and structured pipeline JSON data to test_results/intelligence/."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Text report files
    out_file = TEST_RESULTS_DIR / f"{brand_slug}_{timestamp}.txt"
    latest_file = TEST_RESULTS_DIR / f"{brand_slug}_latest.txt"

    header = f"=== INTELLIGENCE ENGINE TEST & PIPELINE DATA FLOW REPORT ===\nTitle: {title}\nBrand(s): {brand_slug}\nSaved At: {now_iso()}\n" + "=" * 65 + "\n\n"
    full_text = header + text_content

    out_file.write_text(full_text, encoding="utf-8")
    latest_file.write_text(full_text, encoding="utf-8")

    # Structured JSON data flow file (passed forward to API & Frontend)
    if raw_json_data:
        json_file = TEST_RESULTS_DIR / f"{brand_slug}_data_flow.json"
        json_file.write_text(json.dumps(raw_json_data, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\n[DATA FLOW JSON SAVED]: {json_file}")

    print(f"[SAVED] Intelligence test report saved to:")
    print(f"   • {out_file}")
    print(f"   • {latest_file}\n")
    return out_file


def list_available_brands() -> None:
    print("\n" + "=" * 70)
    print("  INTELLIGENCE ENGINE — AVAILABLE BRANDS IN STORAGE")
    print("=" * 70)

    brands = available_brands()
    if not brands:
        print("  No brands found in storage.")
        print(f"  Storage path: {STORAGE_ROOT}")
        print("=" * 70 + "\n")
        return

    print(f"{'Brand Name':<20} | {'Total Ads':>9} | {'Valid Recipes':>13} | {'Ready for Engine'}")
    print("-" * 70)

    for brand in brands:
        brand_dir = STORAGE_ROOT / brand / "ads"
        if not brand_dir.exists():
            continue
        ad_folders = [d for d in brand_dir.iterdir() if d.is_dir()]
        total_ads = len(ad_folders)
        valid_recipes = 0

        for d in ad_folders:
            rf = d / "creative_recipe.json"
            if rf.exists():
                try:
                    data = json.loads(rf.read_text(encoding="utf-8"))
                    if "error" not in data and (data.get("dominant_framework") or data.get("taxonomy") or data.get("recipe")):
                        valid_recipes += 1
                except Exception:
                    pass

        ready = "YES ✅" if valid_recipes > 0 else "NO (needs recipe)"
        print(f"{brand:<20} | {total_ads:>9} | {valid_recipes:>13} | {ready}")

    print("=" * 70 + "\n")


def print_data_flow_explanation(buf: OutputBuffer) -> None:
    buf.print("\n" + "─" * 80)
    buf.print("🔗 PIPELINE DATA FLOW ARCHITECTURE (HOW DATA IS PASSED FORWARD)")
    buf.print("─" * 80)
    buf.print("  1. INPUT LAYER:")
    buf.print("     • Reads `creative_recipe.json` from collector storage (`collector_agent/storage/brands/<brand>/ads/<ad_id>/`).")
    buf.print("     • Extracts taxonomy, recipe flows, visual/copy hooks, and embedding text.")
    buf.print("")
    buf.print("  2. VECTOR EMBEDDING & SIMILARITY MATRIX:")
    buf.print("     • Converts `embedding_text` strings into 384-dimensional dense vectors via `all-MiniLM-L6-v2`.")
    buf.print("     • Calculates pairwise cosine similarity matrix and cross-brand overlap graph (Nodes & Links).")
    buf.print("")
    buf.print("  3. HDBSCAN CLUSTERING & CONFIDENCE SCORING:")
    buf.print("     • Group ads into strategic creative clusters.")
    buf.print("     • Computes taxonomy dominance (PAS, Before/After, AIDA) and cluster quality metrics.")
    buf.print("")
    buf.print("  4. BRAND PLAYBOOK & STRATEGY GENERATION:")
    buf.print("     • Aggregates top messaging hooks, visual styles, psychological triggers, and CTA strategies.")
    buf.print("     • Formulates actionable creative rules and brand playbooks.")
    buf.print("")
    buf.print("  5. EXECUTIVE SUMMARY & DASHBOARD PAYLOAD:")
    buf.print("     • Formats complete analysis payload (`AnalysisResult`) into JSON.")
    buf.print("     • Passed directly to Frontend via FastAPI endpoint `GET /analysis/{id}`.")
    buf.print("─" * 80 + "\n")


def run_intelligence_test(brand_names: list[str]) -> None:
    brand_slug = "_".join(slugify(b) for b in brand_names)
    buf = OutputBuffer()

    buf.print("\n" + "=" * 80)
    buf.print(f"🚀 RUNNING INTELLIGENCE ENGINE ANALYSIS")
    buf.print(f"   Target Brand(s) : {', '.join(brand_names)}")
    buf.print("=" * 80)

    print_data_flow_explanation(buf)

    buf.print(f"[ENGINE] Initializing AnalysisService for brands: {brand_names}...")
    service = AnalysisService(brands=brand_names)
    result = service.run()

    result_dict = result.model_dump() if hasattr(result, "model_dump") else result.dict()

    buf.print("\n" + "=" * 80)
    buf.print(f"✨ ANALYSIS COMPLETED (Analysis ID: {result.analysis_id})")
    buf.print(f"   Status           : {result.status.value if hasattr(result.status, 'value') else result.status}")
    buf.print(f"   Total Ads Input  : {result.total_ads}")
    buf.print(f"   Ads Embedded     : {result.ads_embedded}")
    buf.print(f"   Ads Skipped      : {result.ads_skipped}")
    buf.print(f"   Clusters Formed  : {len(result.clusters)}")
    buf.print("=" * 80)

    # Output details of clusters formed
    buf.print(f"\n📦 FORMED CREATIVE CLUSTERS ({len(result.clusters)} total):")
    buf.print(f"{'Cluster ID':<15} | {'Ad Count':>8} | {'Dominant Framework':<20} | {'Visual Style':<20} | {'CTA'}")
    buf.print("-" * 80)

    for cluster in result.clusters:
        cid = cluster.cluster_id
        count = getattr(cluster, "number_of_ads", len(getattr(cluster, "all_ads", [])))
        framework = getattr(cluster, "dominant_framework", "N/A") or "N/A"
        visual = ", ".join(getattr(cluster, "dominant_visual_style", []) or []) or "N/A"
        cta = getattr(cluster, "dominant_cta", "N/A") or "N/A"


        if len(framework) > 18:
            framework = framework[:16] + ".."
        if len(visual) > 18:
            visual = visual[:16] + ".."
        if len(cta) > 15:
            cta = cta[:13] + ".."

        buf.print(f"{cid:<15} | {count:>8} | {framework:<20} | {visual:<20} | {cta}")

    buf.print("-" * 80)

    # Output Brand Playbook summary if available
    if result.brand_playbook:
        pb = result.brand_playbook
        buf.print(f"\n📖 GENERATED BRAND PLAYBOOK:")
        buf.print(f"   - Dominant Strategy  : {getattr(pb, 'dominant_strategy', 'N/A') or 'N/A'}")
        buf.print(f"   - Winning Hooks      : {', '.join(getattr(pb, 'recommended_hooks', []) or []) or 'N/A'}")
        buf.print(f"   - Core Frameworks    : {', '.join(getattr(pb, 'recommended_frameworks', []) or []) or 'N/A'}")
        buf.print(f"   - Recommended CTA    : {getattr(pb, 'recommended_cta', 'N/A') or 'N/A'}")
        if getattr(pb, 'creative_guidelines', None):
            buf.print(f"   - Creative Rule      : {pb.creative_guidelines[0] if pb.creative_guidelines else 'N/A'}")


    # Output Executive Summary if available
    if result.executive_summary:
        buf.print(f"\n📋 EXECUTIVE SUMMARY NARRATIVE:")
        summary_preview = result.executive_summary.replace("\n", " ")
        if len(summary_preview) > 250:
            summary_preview = summary_preview[:247] + "..."
        buf.print(f"   \"{summary_preview}\"")

    buf.print(f"\n💾 PERSISTED ANALYSIS PAYLOAD: {ANALYSES_DIR / f'{result.analysis_id}.json'}")
    buf.print("=" * 80 + "\n")

    # Save outputs to test_results/intelligence/
    save_test_output(
        brand_slug=brand_slug,
        text_content=buf.get_text(),
        raw_json_data=result_dict,
        title=f"Intelligence Pipeline Analysis — {', '.join(brand_names)}",
    )


def inspect_analysis(brand_name: str) -> None:
    brand_slug = slugify(brand_name)
    buf = OutputBuffer()

    buf.print("\n" + "=" * 80)
    buf.print(f"  INSPECTING SAVED INTELLIGENCE ANALYSIS FOR BRAND: '{brand_name}'")
    buf.print("=" * 80)

    # Find analysis files containing brand_name
    matching_files = []
    if ANALYSES_DIR.exists():
        for f in ANALYSES_DIR.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                brands = data.get("brands_analyzed", [])
                if any(slugify(b) == brand_slug for b in brands):
                    matching_files.append((f, data))
            except Exception:
                pass

    if not matching_files:
        buf.print(f"[!] No existing analysis output found for brand '{brand_name}' under:")
        buf.print(f"   {ANALYSES_DIR}")
        buf.print(f"   Run analysis first using: python test_intelligence.py --brand \"{brand_name}\"")
        buf.print("=" * 80 + "\n")
        save_test_output(brand_slug, buf.get_text(), title=f"Intelligence Inspection — {brand_name}")
        return

    buf.print(f"Found {len(matching_files)} analysis record(s). Showing most recent:\n")
    latest_file, data = sorted(matching_files, key=lambda x: x[0].stat().st_mtime, reverse=True)[0]

    buf.print(f"📄 Analysis ID : {data.get('analysis_id')}")
    buf.print(f"📅 Created At  : {data.get('created_at')}")
    buf.print(f"📊 Status      : {data.get('status')}")
    buf.print(f"📦 Total Ads   : {data.get('total_ads')} (Embedded: {data.get('ads_embedded')}, Skipped: {data.get('ads_skipped')})")
    buf.print(f"🏷️ Clusters    : {len(data.get('clusters', []))}")

    print_data_flow_explanation(buf)

    buf.print("\n[PASSED PIPELINE PAYLOAD SUMMARY]")
    buf.print(f"  • similarity_graph : {len(data.get('similarity_graph', {}).get('nodes', []))} nodes, {len(data.get('similarity_graph', {}).get('links', []))} links")
    buf.print(f"  • brand_insights   : {list(data.get('brand_insights', {}).keys())}")
    buf.print(f"  • brand_playbook   : {bool(data.get('brand_playbook'))}")
    buf.print(f"  • dashboard        : {list(data.get('dashboard', {}).keys()) if data.get('dashboard') else 'None'}")

    buf.print("=" * 80 + "\n")

    save_test_output(
        brand_slug=brand_slug,
        text_content=buf.get_text(),
        raw_json_data=data,
        title=f"Intelligence Inspection — {brand_name}",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="test_intelligence",
        description="Intelligence Engine — Pipeline Test & Data Flow Inspection Utility",
    )
    parser.add_argument(
        "--brand",
        default="plix",
        help="Brand name(s) to analyze (comma-separated, e.g. 'plix' or 'plix,zomato'). Default: 'plix'.",
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect existing analysis results without running the pipeline again.",
    )
    parser.add_argument(
        "--list-brands",
        action="store_true",
        help="List all brands ready for Intelligence Engine analysis.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.list_brands:
        list_available_brands()
        return

    brands_list = [b.strip() for b in args.brand.split(",") if b.strip()]

    if args.inspect:
        inspect_analysis(brands_list[0])
        return

    # Default: Run Intelligence Engine test
    run_intelligence_test(brands_list)


if __name__ == "__main__":
    main()
