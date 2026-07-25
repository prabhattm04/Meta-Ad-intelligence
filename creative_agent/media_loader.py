"""
MediaLoader — reads metadata.json and returns a typed AdManifest dict.

Does NOT load image or video files. Only reads metadata.
"""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("creative_agent.media_loader")


class MediaLoadError(Exception):
    """Raised when metadata cannot be read or is invalid."""


def load(ad_folder: Path) -> Dict[str, Any]:
    """
    Read metadata.json from an ad folder.

    Returns:
        AdManifest dict with keys:
            ad_id, brand, media_type, local_images, local_videos,
            thumbnail, download_status, copy, cta, page_name

    Raises:
        MediaLoadError: If metadata.json is missing or malformed.
    """
    metadata_path = ad_folder / "metadata.json"

    if not metadata_path.exists():
        raise MediaLoadError(f"metadata.json not found: {ad_folder}")

    try:
        with open(metadata_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        raise MediaLoadError(f"Failed to read metadata.json in {ad_folder}: {e}") from e

    # Resolve local image paths (only files that exist on disk)
    local_images: List[Path] = sorted([
        ad_folder / img
        for img in meta.get("local_images", [])
        if (ad_folder / img).exists()
    ])

    # Resolve local video paths
    local_videos: List[Path] = [
        ad_folder / vid
        for vid in meta.get("local_videos", [])
        if (ad_folder / vid).exists()
    ]

    # Resolve thumbnail
    thumb_name: Optional[str] = meta.get("thumbnail")
    thumbnail: Optional[Path] = (
        ad_folder / thumb_name
        if thumb_name and (ad_folder / thumb_name).exists()
        else None
    )

    # Determine effective media type
    media_type: str = (meta.get("media_type") or "").lower()
    if not media_type:
        media_type = "video" if local_videos else ("image" if local_images else "unknown")

    target_brand = meta.get("search_brand") or meta.get("brand_slug") or (ad_folder.parent.parent.name if ad_folder.parent and ad_folder.parent.parent else "Unknown")

    manifest: Dict[str, Any] = {
        "ad_id":           meta.get("ad_id", ad_folder.name),
        "brand":           target_brand,
        "page_name":       meta.get("page_name", "Unknown"),
        "media_type":      media_type,
        "local_images":    local_images,
        "local_videos":    local_videos,
        "thumbnail":       thumbnail,
        "download_status": meta.get("download_status", "unknown"),
        "copy":            meta.get("ad_creative_body") or "",
        "cta":             meta.get("cta_text") or "",
    }

    logger.debug(
        f"[MediaLoader] {manifest['ad_id']} | type={media_type} | "
        f"images={len(local_images)} | videos={len(local_videos)}"
    )
    return manifest
