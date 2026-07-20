"""
MediaNormalizer — converts an AdManifest into a uniform List[PIL.Image].

- image / carousel : loads all image_*.jpg files
- video            : 4 frames from first video via FrameExtractor
                     fallback to thumbnail if FFmpeg fails
Resizes every image to max 1024 px on longest side before returning.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List

from PIL import Image

from .frame_extractor import extract_frames

logger = logging.getLogger("creative_agent.media_normalizer")

MAX_SIDE = 1024  # px


def normalize(manifest: Dict[str, Any]) -> List[Image.Image]:
    """
    Return a uniform list of PIL images for the given AdManifest.

    Raises:
        ValueError: If no media could be loaded at all.
    """
    media_type = manifest["media_type"]
    images: List[Image.Image] = []

    if media_type in ("image", "carousel"):
        images = _load_images(manifest["local_images"])

    elif media_type == "video":
        video_files = manifest["local_videos"]
        if not video_files:
            raise ValueError(f"Ad {manifest['ad_id']}: video type but no video files found")

        first_video = video_files[0]
        if len(video_files) > 1:
            logger.info(
                f"[MediaNormalizer] {manifest['ad_id']}: "
                f"{len(video_files)} videos found, analyzing first only ({first_video.name})"
            )

        try:
            images = extract_frames(first_video)
        except RuntimeError as e:
            thumb = manifest.get("thumbnail")
            if thumb and Path(thumb).exists():
                logger.warning(
                    f"[MediaNormalizer] Frame extraction failed ({e}). "
                    f"Falling back to thumbnail for {manifest['ad_id']}"
                )
                images = _load_images([Path(thumb)])
            else:
                raise ValueError(
                    f"Frame extraction failed and no thumbnail available: {e}"
                ) from e

    else:
        # Unknown type — best-effort
        if manifest["local_images"]:
            images = _load_images(manifest["local_images"])
        elif manifest["local_videos"]:
            images = extract_frames(manifest["local_videos"][0])

    if not images:
        raise ValueError(f"No media loaded for ad {manifest['ad_id']}")

    images = [_resize(img) for img in images]

    logger.info(
        f"[MediaNormalizer] {manifest['ad_id']} | "
        f"type={media_type} | frames={len(images)}"
    )
    return images


def _load_images(paths: List[Path]) -> List[Image.Image]:
    result = []
    for path in paths:
        try:
            result.append(Image.open(path).convert("RGB"))
        except Exception as e:
            logger.warning(f"[MediaNormalizer] Could not load {path.name}: {e}")
    return result


def _resize(img: Image.Image) -> Image.Image:
    w, h = img.size
    if max(w, h) <= MAX_SIDE:
        return img
    scale = MAX_SIDE / max(w, h)
    return img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
