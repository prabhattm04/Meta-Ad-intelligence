"""
Collector Agent — Central Configuration
All tunable parameters live here. Downstream modules import from this file.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Browser ──────────────────────────────────────────────────────────────────
HEADLESS: bool = os.getenv("HEADLESS", "true").lower() == "true"
BROWSER_TIMEOUT_MS: int = 60_000          # page / navigation timeout
SLOW_MO_MS: int = 150                     # extra delay between Playwright actions

# ── Meta Ads Library ─────────────────────────────────────────────────────────
ADS_LIBRARY_BASE_URL: str = "https://www.facebook.com/ads/library/"
GRAPHQL_ENDPOINT_PATTERN: str = "**/api/graphql/**"
GRAPHQL_QUERY_NAME: str = "AdLibrarySearchPaginationQuery"

# ── Search defaults ───────────────────────────────────────────────────────────
DEFAULT_COUNTRY: str = "ALL"
DEFAULT_AD_STATUS: str = "all"          # "all" | "active" | "inactive"
DEFAULT_MAX_ADS: int = 100              # 0 = unlimited

# ── Scrolling ─────────────────────────────────────────────────────────────────
SCROLL_PAUSE_MS: int = 3_000           # wait after each scroll
SCROLL_STEP_PX: int = 800             # pixels to scroll per step
MAX_EMPTY_SCROLLS: int = 8            # stop after N scrolls with no new ads

# ── Downloads ─────────────────────────────────────────────────────────────────
DOWNLOAD_TIMEOUT_S: int = 30
DOWNLOAD_MAX_RETRIES: int = 3
DOWNLOAD_RETRY_DELAY_S: float = 2.0

# ── Output ────────────────────────────────────────────────────────────────────
OUTPUT_BASE_DIR: Path = Path(__file__).parent / os.getenv("OUTPUT_DIR", "storage")
LOGS_DIR: Path = Path(__file__).parent / "logs"

# ── Anti-detection user-agent ─────────────────────────────────────────────────
USER_AGENT: str = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36"
)

# ── Proxy (optional) ──────────────────────────────────────────────────────────
PROXY_SERVER: str | None = os.getenv("PROXY_SERVER") or None
PROXY_USERNAME: str | None = os.getenv("PROXY_USERNAME") or None
PROXY_PASSWORD: str | None = os.getenv("PROXY_PASSWORD") or None
