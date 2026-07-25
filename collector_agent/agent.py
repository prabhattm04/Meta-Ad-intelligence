"""
Collector Agent — Main Orchestrator
====================================
Coordinates:
  1. Browser launch + navigation
  2. GraphQL response interception (with cross-run dedup)
  3. Scroll loop to load all ads
  4. Media download + thumbnail creation
  5. Metadata + raw GraphQL persistence

No AI logic. Input: brand name. Output: storage/brands/<brand>/ folder.
"""

import time
from pathlib import Path
from urllib.parse import urlencode

import config
from browser import create_browser_context, new_page
from parser import GraphQLParser
from downloader import MediaDownloader
from writer import StorageWriter
from utils.helpers import slugify, now_iso
from utils.logger import get_logger

logger = get_logger(__name__)


def _build_search_url(brand: str, country: str, status: str) -> str:
    """Construct the Meta Ads Library search URL."""
    params = {
        "active_status": status,
        "ad_type": "all",
        "country": country,
        "q": brand,
        "search_type": "keyword_unordered",
        "media_type": "all",
    }
    return config.ADS_LIBRARY_BASE_URL + "?" + urlencode(params)


class CollectorAgent:
    """
    End-to-end Collector Agent.

    Usage:
        agent = CollectorAgent(brand="Nike", max_ads=100)
        stats = agent.run()
    """

    def __init__(
        self,
        brand: str,
        country: str = config.DEFAULT_COUNTRY,
        status: str = config.DEFAULT_AD_STATUS,
        max_ads: int = config.DEFAULT_MAX_ADS,
        output_dir: Path = config.OUTPUT_BASE_DIR,
    ):
        self.brand = brand
        self.country = country
        self.status = status
        self.max_ads = max_ads
        self.brand_slug = slugify(brand)

        # ── Stable output path (no timestamp) ────────────────────────────────
        # storage/brands/<brand>/
        self.brand_dir = output_dir / "brands" / self.brand_slug
        self.brand_dir.mkdir(parents=True, exist_ok=True)

        # ── Writer (created first so we can read existing IDs) ────────────────
        self._writer = StorageWriter(self.brand_dir)

        # ── Cross-run dedup: skip ads already on disk ─────────────────────────
        existing_ids = self._writer.existing_ad_ids()
        if existing_ids:
            logger.info(
                f"Cross-run dedup: {len(existing_ids)} ads already collected, "
                "they will be skipped."
            )

        # ── Components ────────────────────────────────────────────────────────
        self._parser = GraphQLParser(preloaded_ids=existing_ids)
        self._downloader = MediaDownloader()

        # ── Run stats ─────────────────────────────────────────────────────────
        self._stats = {
            "brand":                   brand,
            "brand_slug":              self.brand_slug,
            "country":                 country,
            "status":                  status,
            "max_ads":                 max_ads,
            "started_at":              now_iso(),
            "completed_at":            None,
            "total_collected":         0,
            "total_images_downloaded": 0,
            "total_videos_downloaded": 0,
            "total_errors":            0,
            "brand_dir":               str(self.brand_dir),
        }

    # ── Public ────────────────────────────────────────────────────────────────

    def run(self) -> dict:
        """
        Execute the full collection pipeline.
        Returns the run statistics dict.
        """
        url = _build_search_url(self.brand, self.country, self.status)

        logger.info(f"[bold]Collector Agent starting[/bold]")
        logger.info(f"Brand     : [yellow]{self.brand}[/yellow]")
        logger.info(f"Country   : {self.country}")
        logger.info(f"Max ads   : {self.max_ads or 'unlimited'}")
        logger.info(f"Output    : [cyan]{self.brand_dir}[/cyan]")
        logger.info(f"Search URL: [dim]{url}[/dim]")

        pw, browser, context = create_browser_context()
        try:
            page = new_page(context)
            self._parser.attach(page)

            logger.info("Navigating to Meta Ads Library...")
            page.goto(url, wait_until="domcontentloaded", timeout=config.BROWSER_TIMEOUT_MS)

            logger.info("Waiting for initial ads to load...")
            time.sleep(6)

            self._dismiss_dialogs(page)
            self._scroll_and_collect(page)

        except Exception as e:
            logger.error(f"Fatal error during collection: {e}", exc_info=True)
            self._stats["total_errors"] += 1
        finally:
            try:
                context.close()
                browser.close()
                pw.stop()
            except Exception:
                pass

        # ── Finalise ──────────────────────────────────────────────────────────
        self._stats["completed_at"]     = now_iso()
        self._stats["total_collected"]  = self._writer.count_collected()
        self._writer.write_brand_report(self._stats)

        logger.info(
            f"\n[bold green]Collection complete![/bold green] "
            f"{self._stats['total_collected']} ads on disk | "
            f"{self._stats['total_images_downloaded']} images | "
            f"{self._stats['total_videos_downloaded']} videos | "
            f"Errors: {self._stats['total_errors']}"
        )
        logger.info(f"Output: [cyan]{self.brand_dir}[/cyan]")
        return self._stats

    # ── Internal ──────────────────────────────────────────────────────────────

    def _dismiss_dialogs(self, page) -> None:
        """Attempt to close cookie banners or consent dialogs."""
        dismiss_selectors = [
            "[data-testid='cookie-policy-manage-dialog-accept-button']",
            "button[title='Allow all cookies']",
            "button[title='Accept All']",
            "[aria-label='Allow all cookies']",
            "button:has-text('Accept All')",
            "button:has-text('Allow All Cookies')",
            "button:has-text('Allow essential and optional cookies')",
        ]
        for sel in dismiss_selectors:
            try:
                btn = page.locator(sel).first
                if btn.is_visible(timeout=2000):
                    btn.click()
                    logger.debug(f"Dismissed dialog: {sel}")
                    time.sleep(1)
                    break
            except Exception:
                continue

    def _scroll_and_collect(self, page) -> None:
        """
        Main loop: scroll → capture GraphQL responses → process new ads.
        Stops when max_ads is reached or no new ads load.
        """
        empty_scroll_count = 0
        scroll_number = 0

        while True:
            # ── Check limit ───────────────────────────────────────────────────
            # Use only new ads collected this run (not cross-run total)
            if self.max_ads and self._new_this_run >= self.max_ads:
                logger.info(f"Reached max_ads limit ({self.max_ads}). Stopping.")
                break

            # ── Process buffered records ───────────────────────────────────────
            new_records = self._parser.pop_new_records()
            if new_records:
                empty_scroll_count = 0
                for record in new_records:
                    if self.max_ads and self._new_this_run >= self.max_ads:
                        break
                    self._process_ad(record)
            else:
                empty_scroll_count += 1
                logger.debug(
                    f"No new ads (scroll {scroll_number}, "
                    f"empty streak: {empty_scroll_count}/{config.MAX_EMPTY_SCROLLS})"
                )

            if empty_scroll_count >= config.MAX_EMPTY_SCROLLS:
                logger.info(
                    f"No new ads after {config.MAX_EMPTY_SCROLLS} scrolls. "
                    "Assuming all ads collected."
                )
                break

            # ── Scroll ────────────────────────────────────────────────────────
            try:
                page.evaluate(f"window.scrollBy(0, {config.SCROLL_STEP_PX})")
            except Exception as e:
                logger.warning(f"Scroll error: {e}")

            scroll_number += 1
            logger.debug(
                f"Scroll #{scroll_number} | "
                f"New this run: {self._new_this_run}"
            )
            time.sleep(config.SCROLL_PAUSE_MS / 1000)

    # ── Per-ad pipeline ───────────────────────────────────────────────────────

    @property
    def _new_this_run(self) -> int:
        """Number of NEW ads processed in this run (excludes pre-existing)."""
        return self.__dict__.get("_new_count", 0)

    def _process_ad(self, record: dict) -> None:
        """
        For a single ad record:
          1. Extract and save raw GraphQL payload
          2. Download all media + create thumbnail
          3. Update record with download info
          4. Write metadata.json and append to index
        """
        ad_id     = record.get("ad_id", "unknown")
        page_name = record.get("page_name") or "unknown"
        media_type = record.get("media_type", "?")

        logger.info(
            f"Processing ad [bold]{ad_id}[/bold] "
            f"from [yellow]{page_name}[/yellow] "
            f"[dim][{media_type}][/dim]"
        )

        ad_dir = self._writer.ad_dir(ad_id)

        # ── 1. Save raw GraphQL ───────────────────────────────────────────────
        raw_graphql = record.get("_raw_graphql", {})
        try:
            self._writer.write_raw_graphql(ad_id, raw_graphql)
        except Exception as e:
            logger.warning(f"Could not write raw_graphql for {ad_id}: {e}")

        # ── 2. Download media ─────────────────────────────────────────────────
        try:
            local_images, local_videos, download_status, thumbnail = (
                self._downloader.download_all(
                    ad_id=ad_id,
                    image_urls=record.get("image_urls", []),
                    video_urls=record.get("video_urls", []),
                    ad_dir=ad_dir,
                )
            )
            record["local_images"]    = local_images
            record["local_videos"]    = local_videos
            record["download_status"] = download_status
            record["thumbnail"]       = thumbnail

            self._stats["total_images_downloaded"] += len(local_images)
            self._stats["total_videos_downloaded"] += len(local_videos)

        except Exception as e:
            logger.warning(f"Media download failed for {ad_id}: {e}")
            self._stats["total_errors"] += 1
            record["local_images"]    = []
            record["local_videos"]    = []
            record["download_status"] = "failed"
            record["thumbnail"]       = None

        # ── 3. Persist metadata ───────────────────────────────────────────────
        try:
            self._writer.write_ad_metadata(record)
            self._writer.append_to_index(record)
            # Track count of new ads this run
            self.__dict__["_new_count"] = self.__dict__.get("_new_count", 0) + 1
        except Exception as e:
            logger.error(f"Failed to write metadata for {ad_id}: {e}")
            self._stats["total_errors"] += 1
