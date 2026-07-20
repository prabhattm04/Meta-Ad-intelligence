"""
GraphQL Response Parser
=======================
Intercepts Meta's internal AdLibrarySearchPaginationQuery network responses
and normalises each raw ad dict into a flat, well-defined AdRecord schema.

No AI logic — pure data extraction and normalization.
"""

import json
import re
from utils.helpers import unix_to_iso, now_iso
from utils.logger import get_logger

logger = get_logger(__name__)

# Matches unresolved template placeholders like {{product.name}} or {price}
_TEMPLATE_PATTERN = re.compile(r"\{\{[^}]+\}\}|\{[^}]+\}")


# ── AdRecord schema ───────────────────────────────────────────────────────────
# Every field that downstream agents can rely on. Missing = None, never absent.
EMPTY_RECORD: dict = {
    # Identifiers
    "ad_id":                    None,
    "page_id":                  None,
    "page_name":                None,
    # Media classification (set by parser)
    "media_type":               None,   # "image" | "video" | "carousel" | "none"
    "media_count":              0,
    # Ad copy
    "ad_creative_body":         None,
    "ad_creative_title":        None,
    "ad_creative_caption":      None,
    "contains_template_variables": False,
    # Call to action
    "cta_text":                 None,
    "cta_url":                  None,
    # Dates & status
    "start_date":               None,
    "end_date":                 None,
    "is_active":                None,
    "ad_url":                   None,
    # Media URLs (original, from Meta)
    "image_urls":               [],
    "video_urls":               [],
    # Distribution
    "publisher_platforms":      [],
    "currency":                 None,
    "spend_lower":              None,
    "spend_upper":              None,
    "impressions_lower":        None,
    "impressions_upper":        None,
    "demographic_distribution": [],
    "delivery_regions":         [],
    "languages":                [],
    "collected_at":             None,
    # Populated after download (by agent)
    "local_images":             [],
    "local_videos":             [],
    "thumbnail":                None,
    "download_status":          None,   # "completed" | "partial" | "failed" | "no_media"
}


def _safe(d: dict, *keys, default=None):
    """Safely traverse nested dict keys."""
    for k in keys:
        if not isinstance(d, dict):
            return default
        d = d.get(k, default)
        if d is None:
            return default
    return d


# ── Template variable helpers ─────────────────────────────────────────────────

def _has_templates(text: str | None) -> bool:
    """Return True if text contains unresolved {{placeholders}}."""
    if not text:
        return False
    return bool(_TEMPLATE_PATTERN.search(text))


def _clean_text(text: str | None) -> tuple[str | None, bool]:
    """
    Return (cleaned_text, had_templates).
    If text contains template vars, returns (None, True).
    Otherwise returns (text, False).
    """
    if not text:
        return text, False
    if _TEMPLATE_PATTERN.search(text):
        return None, True
    return text, False


# ── Media extraction ──────────────────────────────────────────────────────────

def _extract_image_urls(snapshot: dict) -> list[str]:
    """Pull all image URLs from the snapshot, deduped."""
    urls: list[str] = []

    for img in _safe(snapshot, "images") or []:
        url = _safe(img, "resized_image_url") or _safe(img, "original_image_url")
        if url and url not in urls:
            urls.append(url)

    top_img = _safe(snapshot, "image_url") or _safe(snapshot, "resized_image_url")
    if top_img and top_img not in urls:
        urls.append(top_img)

    for card in _safe(snapshot, "cards") or []:
        card_url = _safe(card, "resized_image_url") or _safe(card, "original_image_url")
        if card_url and card_url not in urls:
            urls.append(card_url)

    return urls


def _extract_video_urls(snapshot: dict) -> list[str]:
    """Pull video URLs (prefer HD), deduped."""
    urls: list[str] = []

    for vid in _safe(snapshot, "videos") or []:
        url = (
            _safe(vid, "video_hd_url")
            or _safe(vid, "video_sd_url")
            or _safe(vid, "video_preview_image_url")
        )
        if url and url not in urls:
            urls.append(url)

    for card in _safe(snapshot, "cards") or []:
        url = _safe(card, "video_hd_url") or _safe(card, "video_sd_url")
        if url and url not in urls:
            urls.append(url)

    return urls


def _detect_media_type(
    snapshot: dict,
    image_urls: list[str],
    video_urls: list[str],
) -> tuple[str, int]:
    """
    Detect the primary media type and count of media items.

    Priority:
      1. Videos present → "video"
      2. Multiple cards / images → "carousel"
      3. Single image → "image"
      4. Nothing → "none"

    Returns:
        (media_type, media_count)
    """
    cards = _safe(snapshot, "cards") or []

    if video_urls:
        # Even if there are also images, the primary type is video
        return "video", len(video_urls) + len(image_urls)

    if len(cards) > 1:
        # Explicit carousel detected from cards array
        return "carousel", len(cards)

    if len(image_urls) > 1:
        # Multiple images with no explicit card structure — still a carousel
        return "carousel", len(image_urls)

    if len(image_urls) == 1:
        return "image", 1

    return "none", 0


# ── Main normalizer ───────────────────────────────────────────────────────────

def normalize_ad(raw: dict) -> dict:
    """
    Convert a single raw ad dict (from Meta's GraphQL response) into
    the flat AdRecord schema.

    The raw dict is embedded under the internal key '_raw_graphql' so the
    agent can extract and persist it separately as raw_graphql.json.
    """
    record = dict(EMPTY_RECORD)
    # Reset all list fields to fresh instances
    for k, v in EMPTY_RECORD.items():
        if isinstance(v, list):
            record[k] = []

    record["collected_at"] = now_iso()

    # ── Identifiers ───────────────────────────────────────────────────────────
    record["ad_id"]    = str(_safe(raw, "ad_archive_id") or _safe(raw, "id") or "")
    record["page_id"]  = str(_safe(raw, "page_id") or "")
    record["page_name"] = _safe(raw, "page_name")

    # ── Ad copy (with template detection) ────────────────────────────────────
    snapshot = _safe(raw, "snapshot") or {}
    body_obj = _safe(snapshot, "body") or {}
    raw_body  = _safe(body_obj, "text") or _safe(snapshot, "body")
    raw_title = (
        _safe(snapshot, "title")
        or _safe(snapshot, "link_description")
        or _safe(snapshot, "display_format")
    )

    body_text, body_has_tmpl   = _clean_text(raw_body)
    title_text, title_has_tmpl = _clean_text(raw_title)

    record["ad_creative_body"]           = body_text
    record["ad_creative_title"]          = title_text
    record["ad_creative_caption"]        = _safe(snapshot, "caption")
    record["contains_template_variables"] = body_has_tmpl or title_has_tmpl

    # ── Call to action ────────────────────────────────────────────────────────
    record["cta_text"] = _safe(snapshot, "cta_text")
    record["cta_url"]  = _safe(snapshot, "link_url") or _safe(snapshot, "instagram_permalink_url")

    # ── Dates ─────────────────────────────────────────────────────────────────
    record["start_date"] = unix_to_iso(_safe(raw, "start_date"))
    record["end_date"]   = unix_to_iso(_safe(raw, "end_date"))
    record["is_active"]  = bool(_safe(raw, "is_active"))

    # ── Ad URL ────────────────────────────────────────────────────────────────
    record["ad_url"] = _safe(snapshot, "link_url") or _safe(raw, "snapshot_url") or ""

    # ── Media ─────────────────────────────────────────────────────────────────
    record["image_urls"] = _extract_image_urls(snapshot)
    record["video_urls"] = _extract_video_urls(snapshot)
    media_type, media_count = _detect_media_type(
        snapshot, record["image_urls"], record["video_urls"]
    )
    record["media_type"]  = media_type
    record["media_count"] = media_count

    # ── Distribution ──────────────────────────────────────────────────────────
    record["publisher_platforms"]      = list(_safe(raw, "publisher_platform") or [])
    record["currency"]                 = _safe(raw, "currency")
    record["spend_lower"]              = _safe(raw, "spend", "lower_bound")
    record["spend_upper"]              = _safe(raw, "spend", "upper_bound")
    record["impressions_lower"]        = _safe(raw, "impressions", "lower_bound")
    record["impressions_upper"]        = _safe(raw, "impressions", "upper_bound")
    record["demographic_distribution"] = list(_safe(raw, "demographic_distribution") or [])
    record["delivery_regions"]         = list(_safe(raw, "delivery_by_region") or [])
    record["languages"]                = list(_safe(raw, "languages") or [])

    # ── Embed raw for persistence (internal, stripped before writing metadata) ─
    record["_raw_graphql"] = raw

    return record


class GraphQLParser:
    """
    Attaches to a Playwright Page's network events and extracts ad records
    from Meta's internal AdLibrarySearchPaginationQuery responses.
    """

    def __init__(self, preloaded_ids: set[str] | None = None):
        # Pre-populate seen IDs so re-runs skip already-collected ads
        self._seen_ids: set[str] = set(preloaded_ids or [])
        self._new_records: list[dict] = []

    # ── Public API ─────────────────────────────────────────────────────────────

    def attach(self, page) -> None:
        """Register the response listener on the given Playwright page."""
        page.on("response", self._on_response)
        logger.debug("GraphQL parser attached to page responses")

    def pop_new_records(self) -> list[dict]:
        """Return and clear any records captured since the last call."""
        records = self._new_records[:]
        self._new_records.clear()
        return records

    @property
    def total_seen(self) -> int:
        return len(self._seen_ids)

    # ── Internal ──────────────────────────────────────────────────────────────

    def _on_response(self, response) -> None:
        """Playwright response event handler."""
        if "api/graphql" not in response.url:
            return
        try:
            body_bytes = response.body()
        except Exception:
            return
        try:
            self._process_body(body_bytes)
        except Exception as exc:
            logger.debug(f"Skipped non-parseable response: {exc}")

    def _process_body(self, body_bytes: bytes) -> None:
        """Try to parse and extract ads from a raw response body."""
        text = body_bytes.decode("utf-8", errors="ignore")
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
                self._extract_from_json(data)
            except json.JSONDecodeError:
                continue

    def _extract_from_json(self, data: dict) -> None:
        """Recursively look for ad lists inside a parsed JSON object."""
        if not isinstance(data, dict):
            return

        ads_raw: list = []

        search_results = (
            _safe(data, "data", "ad_library_main", "search_results")
            or _safe(data, "data", "ad_library_main")
            or {}
        )

        for edge in _safe(search_results, "edges") or []:
            node = _safe(edge, "node") or {}
            ads_raw.append(node)

        ads_raw.extend(_safe(search_results, "results") or [])

        if not ads_raw:
            ads_raw = self._scan_for_ads(data)

        new_in_batch = 0
        for raw in ads_raw:
            if not isinstance(raw, dict):
                continue
            ad_id = str(
                _safe(raw, "ad_archive_id") or _safe(raw, "id") or ""
            )
            if not ad_id or ad_id in self._seen_ids:
                continue

            record = normalize_ad(raw)
            if not record["ad_id"]:
                continue

            self._seen_ids.add(ad_id)
            self._new_records.append(record)
            new_in_batch += 1
            logger.debug(
                f"  Captured ad {ad_id} — {record['page_name']} "
                f"[{record['media_type']}]"
            )

        if ads_raw:
            logger.info(
                f"GraphQL batch: {len(ads_raw)} raw → "
                f"{new_in_batch} new | total seen: {self.total_seen}"
            )

    def _scan_for_ads(self, obj, depth: int = 0) -> list[dict]:
        """
        Recursively scan a JSON object to find ad records.
        Fallback when Meta changes their response structure.
        """
        if depth > 8:
            return []
        found = []
        if isinstance(obj, dict):
            if "ad_archive_id" in obj or "page_id" in obj:
                found.append(obj)
            else:
                for v in obj.values():
                    found.extend(self._scan_for_ads(v, depth + 1))
        elif isinstance(obj, list):
            for item in obj:
                found.extend(self._scan_for_ads(item, depth + 1))
        return found
