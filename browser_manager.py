from __future__ import annotations

from pathlib import Path
from playwright.sync_api import sync_playwright, BrowserContext, Page


class BrowserManager:
    """Owns the persistent Playwright browser session.

    All methods should be called from the same worker thread because Playwright
    sync objects are not thread-safe.
    """

    def __init__(self, profile_dir: str | Path = "browser_profile") -> None:
        self.profile_dir = Path(profile_dir)
        self._playwright = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    def open(self, url: str) -> None:
        if self._context is not None:
            self.navigate(url)
            return

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = sync_playwright().start()

        try:
            self._context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.profile_dir.resolve()),
                headless=False,
                args=["--start-maximized"],
                viewport=None,
            )
            pages = self._context.pages
            self._page = pages[0] if pages else self._context.new_page()
            self._page.goto(
                url,
                wait_until="domcontentloaded",
                timeout=60_000,
            )
        except Exception:
            self.close()
            raise

    def navigate(self, url: str) -> None:
        if self._page is None:
            raise RuntimeError("Browser is not open.")
        self._page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=60_000,
        )

    def close(self) -> None:
        if self._context is not None:
            try:
                self._context.close()
            finally:
                self._context = None
                self._page = None

        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None
