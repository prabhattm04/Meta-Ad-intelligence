"""
General-purpose helper functions shared across modules.
"""

import re
import mimetypes
from datetime import datetime, timezone
from urllib.parse import urlparse


def slugify(text: str) -> str:
    """
    Convert a brand name to a safe, lowercase folder/filename slug.

    Example: "Nike (Official)" -> "nike_official"
    """
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)     # remove non-word chars except dash
    text = re.sub(r"[\s_-]+", "_", text)     # collapse whitespace/underscores
    text = text.strip("_")
    return text or "unknown"


def unix_to_iso(timestamp) -> str | None:
    """
    Convert a Unix timestamp (int or str) to ISO-8601 UTC string.
    Returns None if timestamp is falsy or unparseable.
    """
    if not timestamp:
        return None
    try:
        ts = int(timestamp)
        return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
    except (ValueError, TypeError, OSError):
        return None


def now_iso() -> str:
    """Return current UTC time as ISO-8601 string."""
    return datetime.now(tz=timezone.utc).isoformat()


def now_slug() -> str:
    """Return current UTC time as a filesystem-safe slug (for folder names)."""
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H-%M-%S")


def guess_extension(url: str, content_type: str | None = None) -> str:
    """
    Guess file extension from URL path or Content-Type header.
    Falls back to '.bin'.
    """
    # Try from URL path first
    path = urlparse(url).path
    _, ext = path.rsplit(".", 1) if "." in path.split("/")[-1] else ("", "")
    if ext and re.match(r"^[a-z0-9]{2,5}$", ext, re.IGNORECASE):
        return f".{ext.lower()}"

    # Try from content-type
    if content_type:
        ext = mimetypes.guess_extension(content_type.split(";")[0].strip())
        if ext:
            return ext

    return ".bin"


def safe_url_filename(url: str, index: int, prefix: str = "file") -> str:
    """
    Produce a deterministic local filename like 'image_0.jpg' from a URL.
    """
    ext = guess_extension(url)
    return f"{prefix}_{index}{ext}"
