"""
Browser factory — launches a Playwright Chromium instance with:
  - Realistic user-agent
  - Anti-detection patches (hides webdriver fingerprint)
  - Optional proxy support
"""

from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page
import config
from utils.logger import get_logger

logger = get_logger(__name__)


def _apply_stealth_script(page: Page) -> None:
    """
    Inject JavaScript to mask Playwright / WebDriver fingerprints.
    Runs before any page navigation.
    """
    page.add_init_script("""
        // Hide webdriver flag
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
        });

        // Add missing chrome object
        window.chrome = {
            runtime: {},
        };

        // Override permissions to avoid bot fingerprint
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications'
                ? Promise.resolve({ state: Notification.permission })
                : originalQuery(parameters)
        );

        // Plugins length non-zero
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5],
        });

        // Languages
        Object.defineProperty(navigator, 'languages', {
            get: () => ['en-US', 'en'],
        });
    """)


def create_browser_context() -> tuple:
    """
    Launch Playwright, create a browser context, and return
    (playwright_instance, browser, context).

    Caller is responsible for closing all three when done.
    """
    pw = sync_playwright().start()

    # ── Proxy config (optional) ───────────────────────────────────────────────
    proxy_settings = None
    if config.PROXY_SERVER:
        proxy_settings = {"server": config.PROXY_SERVER}
        if config.PROXY_USERNAME:
            proxy_settings["username"] = config.PROXY_USERNAME
            proxy_settings["password"] = config.PROXY_PASSWORD or ""
        logger.info(f"Using proxy: {config.PROXY_SERVER}")

    # ── Launch browser ────────────────────────────────────────────────────────
    browser: Browser = pw.chromium.launch(
        headless=config.HEADLESS,
        slow_mo=config.SLOW_MO_MS,
        args=[
            "--disable-blink-features=AutomationControlled",
            "--no-sandbox",
            "--disable-dev-shm-usage",
            "--disable-gpu",
        ],
    )

    context: BrowserContext = browser.new_context(
        user_agent=config.USER_AGENT,
        locale="en-US",
        timezone_id="America/New_York",
        viewport={"width": 1366, "height": 768},
        proxy=proxy_settings,
        extra_http_headers={
            "Accept-Language": "en-US,en;q=0.9",
        },
    )

    context.set_default_timeout(config.BROWSER_TIMEOUT_MS)

    logger.info(
        f"Browser launched | headless={config.HEADLESS} | slow_mo={config.SLOW_MO_MS}ms"
    )
    return pw, browser, context


def new_page(context: BrowserContext) -> Page:
    """Open a new page and apply stealth patches."""
    page = context.new_page()
    _apply_stealth_script(page)
    return page
