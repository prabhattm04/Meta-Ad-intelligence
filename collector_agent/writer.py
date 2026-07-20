"""
Storage Writer
==============
Writes normalized ad metadata, raw GraphQL payloads, and brand report
to the output folder.

Output structure (no timestamp dir — stable path for downstream agents):
    storage/
    └── brands/
        └── <brand_slug>/
            ├── brand_report.json       ← summary: ads, images, videos, duration
            ├── ads_index.jsonl         ← one JSON line per ad
            └── ads/
                └── <ad_id>/
                    ├── metadata.json   ← normalized AdRecord
                    ├── raw_graphql.json← original GraphQL payload
                    ├── thumbnail.jpg   ← copy of first image
                    ├── image_0.jpg
                    └── video_0.mp4
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from utils.helpers import now_iso
from utils.logger import get_logger

logger = get_logger(__name__)


class StorageWriter:
    """
    Manages all file I/O for a brand collection.
    Uses a stable (non-timestamped) path so downstream agents always
    know where to look.
    """

    def __init__(self, brand_dir: Path):
        self.brand_dir = brand_dir
        self.ads_dir = brand_dir / "ads"
        self._index_path = brand_dir / "ads_index.jsonl"
        self._report_path = brand_dir / "brand_report.json"

        # Create directories upfront
        self.ads_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Output directory: [cyan]{brand_dir}[/cyan]")

    # ── Per-ad ────────────────────────────────────────────────────────────────

    def ad_dir(self, ad_id: str) -> Path:
        """Return (and create) the directory for a single ad."""
        d = self.ads_dir / ad_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def ad_exists(self, ad_id: str) -> bool:
        """True if this ad was already collected in a previous run."""
        return (self.ads_dir / ad_id / "metadata.json").exists()

    def write_ad_metadata(self, record: dict) -> None:
        """
        Write full AdRecord to ads/<ad_id>/metadata.json.
        Strips internal keys (prefixed with '_') before writing.
        """
        ad_id = record.get("ad_id", "unknown")
        clean = {k: v for k, v in record.items() if not k.startswith("_")}
        dest = self.ad_dir(ad_id) / "metadata.json"
        dest.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.debug(f"  Wrote metadata: ads/{ad_id}/metadata.json")

    def write_raw_graphql(self, ad_id: str, raw: dict) -> None:
        """
        Persist the original GraphQL payload as raw_graphql.json.
        Lets you re-parse new fields later without re-scraping.
        """
        dest = self.ad_dir(ad_id) / "raw_graphql.json"
        dest.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
        logger.debug(f"  Wrote raw_graphql: ads/{ad_id}/raw_graphql.json")

    def append_to_index(self, record: dict) -> None:
        """Append a single JSON line to ads_index.jsonl (clean record only)."""
        clean = {k: v for k, v in record.items() if not k.startswith("_")}
        with open(self._index_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(clean, ensure_ascii=False) + "\n")

    # ── Brand report ──────────────────────────────────────────────────────────

    def write_brand_report(self, stats: dict) -> None:
        """
        Write brand_report.json — the canonical summary consumed by the
        Analyzer Agent and any UI dashboards.

        Format:
            {
                "brand": "Nike",
                "ads_collected": 142,
                "images": 530,
                "videos": 12,
                "started_at": "...",
                "completed_at": "...",
                "duration_seconds": 54
            }
        """
        completed_at = stats.get("completed_at") or now_iso()
        started_at   = stats.get("started_at", completed_at)

        # Calculate duration
        try:
            t_start = datetime.fromisoformat(started_at)
            t_end   = datetime.fromisoformat(completed_at)
            duration_seconds = round((t_end - t_start).total_seconds(), 1)
        except Exception:
            duration_seconds = 0

        report = {
            "brand":            stats["brand"],
            "ads_collected":    stats["total_collected"],
            "images":           stats["total_images_downloaded"],
            "videos":           stats["total_videos_downloaded"],
            "started_at":       started_at,
            "completed_at":     completed_at,
            "duration_seconds": duration_seconds,
        }

        self._report_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        logger.info(
            f"Brand report written ({duration_seconds}s) → {self._report_path}"
        )

    # ── Utility ───────────────────────────────────────────────────────────────

    def count_collected(self) -> int:
        """Count ads already present (by counting subdirectories under ads/)."""
        if not self.ads_dir.exists():
            return 0
        return sum(1 for p in self.ads_dir.iterdir() if p.is_dir())

    def existing_ad_ids(self) -> set[str]:
        """Return the set of ad IDs already collected (for cross-run dedup)."""
        if not self.ads_dir.exists():
            return set()
        return {p.name for p in self.ads_dir.iterdir() if p.is_dir()}
