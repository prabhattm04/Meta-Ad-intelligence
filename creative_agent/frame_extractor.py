"""
FrameExtractor — extracts exactly 4 representative frames from a video using OpenCV (or FFmpeg fallback).
"""

import logging
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional

from PIL import Image

logger = logging.getLogger("creative_agent.frame_extractor")

FRAME_COUNT = 4


def extract_frames(video_path: Path) -> List[Image.Image]:
    """
    Extract exactly 4 evenly-spaced frames from a video.
    Tries OpenCV first, then falls back to FFmpeg subprocess.

    Args:
        video_path: Path to the video file.

    Returns:
        List of PIL.Image objects (may be fewer than 4 if extraction partially fails).

    Raises:
        RuntimeError: If zero frames could be extracted by any method.
    """
    # 1. Try OpenCV first (pure Python wheel, no system binary required)
    try:
        frames = _extract_via_opencv(video_path)
        if frames:
            logger.info(f"[FrameExtractor] {len(frames)} frames extracted via OpenCV | {video_path.name}")
            return frames
    except Exception as e:
        logger.warning(f"[FrameExtractor] OpenCV extraction failed for {video_path.name}: {e}")

    # 2. Fall back to FFmpeg subprocess
    try:
        frames = _extract_via_ffmpeg(video_path)
        if frames:
            logger.info(f"[FrameExtractor] {len(frames)} frames extracted via FFmpeg | {video_path.name}")
            return frames
    except Exception as e:
        logger.warning(f"[FrameExtractor] FFmpeg extraction failed for {video_path.name}: {e}")

    raise RuntimeError(f"Zero frames extracted from {video_path.name}")


def _extract_via_opencv(video_path: Path) -> List[Image.Image]:
    import cv2

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise RuntimeError("OpenCV failed to open video file")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames <= 0:
        cap.release()
        raise RuntimeError("OpenCV reported invalid frame count")

    interval = total_frames / (FRAME_COUNT + 1)
    target_indices = [int(interval * (i + 1)) for i in range(FRAME_COUNT)]

    frames: List[Image.Image] = []
    for idx in target_indices:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ret, frame = cap.read()
        if ret and frame is not None:
            # OpenCV uses BGR, convert to RGB for PIL
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(rgb_frame)
            frames.append(img)
        else:
            logger.warning(f"[FrameExtractor] OpenCV failed to read frame at index {idx}")

    cap.release()
    return frames


def _extract_via_ffmpeg(video_path: Path) -> List[Image.Image]:
    _require_ffmpeg()

    duration = _get_duration(video_path)
    if not duration or duration <= 0:
        raise RuntimeError(f"Could not determine video duration: {video_path.name}")

    interval = duration / (FRAME_COUNT + 1)
    timestamps = [interval * (i + 1) for i in range(FRAME_COUNT)]

    frames: List[Image.Image] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        for i, ts in enumerate(timestamps):
            out_path = Path(tmpdir) / f"frame_{i:02d}.jpg"
            cmd = [
                "ffmpeg", "-loglevel", "error",
                "-ss", f"{ts:.3f}",
                "-i", str(video_path),
                "-frames:v", "1",
                "-q:v", "2",
                "-y", str(out_path),
            ]
            try:
                subprocess.run(cmd, capture_output=True, timeout=30, check=False)
                if out_path.exists():
                    img = Image.open(out_path).convert("RGB")
                    frames.append(img.copy())
            except Exception as e:
                logger.warning(f"[FrameExtractor] FFmpeg error at {ts:.2f}s | {video_path.name}: {e}")

    return frames


def _require_ffmpeg() -> None:
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"], capture_output=True, timeout=5
        )
        if result.returncode != 0:
            raise RuntimeError("ffmpeg returned non-zero")
    except Exception as e:
        raise RuntimeError(f"ffmpeg check failed: {e}") from e


def _get_duration(video_path: Path) -> Optional[float]:
    try:
        result = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return float(result.stdout.strip())
    except Exception:
        return None
