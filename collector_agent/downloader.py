"""
Media Downloader
================
Downloads images and videos from URLs to local paths.
Also creates a thumbnail.jpg (copy of first image) for quick UI previews.
Uses httpx (sync) with retries and timeouts.
No AI logic — purely file I/O.
"""

import shutil
import time
from pathlib import Path

import httpx

import config
from utils.logger import get_logger
from utils.helpers import safe_url_filename

logger = get_logger(__name__)

# Headers that mimic a real browser request for media
_MEDIA_HEADERS = {
    "User-Agent": config.USER_AGENT,
    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.facebook.com/",
}


def _download_file(url: str, dest: Path) -> bool:
    """
    Download a single file from `url` to `dest`.
    Returns True on success, False on failure.
    Retries up to config.DOWNLOAD_MAX_RETRIES times.
    """
    if dest.exists() and dest.stat().st_size > 0:
        logger.debug(f"  Skip (exists): {dest.name}")
        return True

    for attempt in range(1, config.DOWNLOAD_MAX_RETRIES + 1):
        try:
            with httpx.stream(
                "GET",
                url,
                headers=_MEDIA_HEADERS,
                timeout=config.DOWNLOAD_TIMEOUT_S,
                follow_redirects=True,
            ) as response:
                response.raise_for_status()

                dest.parent.mkdir(parents=True, exist_ok=True)
                with open(dest, "wb") as f:
                    for chunk in response.iter_bytes(chunk_size=8192):
                        f.write(chunk)

            size_kb = dest.stat().st_size / 1024
            logger.debug(f"  Downloaded: {dest.name} ({size_kb:.1f} KB)")
            return True

        except httpx.HTTPStatusError as e:
            logger.warning(
                f"  HTTP {e.response.status_code} downloading {url} "
                f"(attempt {attempt}/{config.DOWNLOAD_MAX_RETRIES})"
            )
        except Exception as e:
            logger.warning(
                f"  Error downloading {url}: {e} "
                f"(attempt {attempt}/{config.DOWNLOAD_MAX_RETRIES})"
            )

        if attempt < config.DOWNLOAD_MAX_RETRIES:
            time.sleep(config.DOWNLOAD_RETRY_DELAY_S)

    # Clean up partial file
    if dest.exists():
        dest.unlink(missing_ok=True)

    return False


def _compute_download_status(
    image_urls: list[str],
    video_urls: list[str],
    local_images: list[str],
    local_videos: list[str],
) -> str:
    """
    Determine download_status based on expected vs actual files.

    Returns:
        "no_media"  — ad had no media URLs to begin with
        "completed" — all expected files were downloaded
        "partial"   — some files downloaded, some failed
        "failed"    — no files downloaded despite URLs being present
    """
    total_expected = len(image_urls) + len(video_urls)
    total_downloaded = len(local_images) + len(local_videos)

    if total_expected == 0:
        return "no_media"
    if total_downloaded == 0:
        return "failed"
    if total_downloaded < total_expected:
        return "partial"
    return "completed"


class MediaDownloader:
    """
    Downloads all media (images + videos) for an ad into its output folder.
    Creates a thumbnail.jpg from the first downloaded image.
    Returns lists of successfully downloaded local file paths plus status.
    """

    def download_all(
        self,
        ad_id: str,
        image_urls: list[str],
        video_urls: list[str],
        ad_dir: Path,
    ) -> tuple[list[str], list[str], str, str | None]:
        """
        Download all images and videos for an ad.

        Args:
            ad_id:      Ad identifier (used in log messages).
            image_urls: List of image URLs to download.
            video_urls: List of video URLs to download.
            ad_dir:     Local directory to save media into.

        Returns:
            (local_images, local_videos, download_status, thumbnail_filename)
            All filenames are relative to ad_dir.
        """
        local_images = self._download_batch(ad_id, image_urls, ad_dir, prefix="image")
        local_videos = self._download_batch(ad_id, video_urls, ad_dir, prefix="video")

        download_status = _compute_download_status(
            image_urls, video_urls, local_images, local_videos
        )

        # ── Thumbnail ─────────────────────────────────────────────────────────
        thumbnail_filename = self._create_thumbnail(local_images, ad_dir)

        logger.info(
            f"  [{ad_id}] Media: "
            f"{len(local_images)}/{len(image_urls)} images, "
            f"{len(local_videos)}/{len(video_urls)} videos | "
            f"status={download_status}"
            + (f" | thumbnail={thumbnail_filename}" if thumbnail_filename else "")
        )
        return local_images, local_videos, download_status, thumbnail_filename

    def _create_thumbnail(self, local_images: list[str], ad_dir: Path) -> str | None:
        """
        Copy the first downloaded image as thumbnail.jpg.
        Returns the thumbnail filename ("thumbnail.jpg") or None if no images.
        """
        if not local_images:
            return None

        source = ad_dir / local_images[0]
        thumbnail = ad_dir / "thumbnail.jpg"

        if thumbnail.exists():
            return "thumbnail.jpg"

        if source.exists() and source.stat().st_size > 0:
            try:
                shutil.copy2(source, thumbnail)
                logger.debug(f"  Thumbnail created: thumbnail.jpg ← {local_images[0]}")
                return "thumbnail.jpg"
            except Exception as e:
                logger.warning(f"  Could not create thumbnail: {e}")

        return None

    def _download_batch(
        self,
        ad_id: str,
        urls: list[str],
        dest_dir: Path,
        prefix: str,
    ) -> list[str]:
        """Download a batch of URLs and return successfully saved filenames."""
        saved: list[str] = []
        for i, url in enumerate(urls):
            filename = safe_url_filename(url, i, prefix)
            dest = dest_dir / filename
            success = _download_file(url, dest)
            if success:
                saved.append(filename)
        return saved
