from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright


class BrowserManager:
    """Manages an application-launched or user-owned Playwright browser session.

    All methods should be called from the same worker thread because Playwright
    sync objects are not thread-safe.
    """

    def __init__(self, profile_dir: str | Path = "browser_profile") -> None:
        self.profile_dir = Path(profile_dir)
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._contexts: list[BrowserContext] = []
        self._page: Page | None = None
        self._owns_context = False

    def launch_browser(self, url: str) -> None:
        if self._playwright is not None:
            raise RuntimeError("A browser session is already active.")

        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = sync_playwright().start()

        try:
            context = self._playwright.chromium.launch_persistent_context(
                user_data_dir=str(self.profile_dir.resolve()),
                headless=False,
                args=["--start-maximized"],
                viewport=None,
            )
            self._contexts = [context]
            self._owns_context = True
            self._page = context.pages[0] if context.pages else context.new_page()
            self.navigate(url)
        except Exception:
            self.close()
            raise

    def connect_to_existing_browser(self, endpoint: str) -> list[str]:
        if self._playwright is not None:
            raise RuntimeError("A browser connection is already active.")

        address = self._normalize_endpoint(endpoint)
        self._playwright = sync_playwright().start()

        try:
            self._browser = self._playwright.chromium.connect_over_cdp(address)
            self._contexts = self._browser.contexts
            self._owns_context = False

            pages = self._available_pages()
            if not pages:
                raise RuntimeError(
                    "Connected to Chrome, but no open pages were found. "
                    "Open a tab in Chrome and connect again."
                )
            return [
                self._page_description(index, page)
                for index, page in enumerate(pages)
            ]
        except Exception:
            self.close()
            raise

    def select_page(self, index: int, url: str) -> None:
        pages = self._available_pages()
        if index < 0 or index >= len(pages):
            raise RuntimeError(
                "The selected browser page is no longer available. Reconnect and try again."
            )
        self._page = pages[index]
        self.navigate(url)

    def navigate(self, url: str) -> None:
        if self._page is None:
            raise RuntimeError("No browser page is selected.")
        self._page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=60_000,
        )

    def close(self) -> None:
        playwright = self._playwright
        context = self._contexts[0] if self._contexts else None
        owns_context = self._owns_context

        try:
            if owns_context and context is not None:
                context.close()
        finally:
            self._playwright = None
            self._browser = None
            self._contexts = []
            self._page = None
            self._owns_context = False
            if playwright is not None:
                playwright.stop()

    def _available_pages(self) -> list[Page]:
        return [
            page
            for context in self._contexts
            for page in context.pages
        ]

    @staticmethod
    def _page_description(index: int, page: Page) -> str:
        title = page.title().strip() or "Untitled page"
        return f"{index + 1}. {title} - {page.url}"

    @staticmethod
    def _normalize_endpoint(endpoint: str) -> str:
        endpoint = endpoint.strip()
        if not endpoint:
            raise ValueError("Enter the Chrome remote debugging address or port.")

        if endpoint.isdecimal():
            endpoint = f"http://127.0.0.1:{endpoint}"
        elif "://" not in endpoint:
            endpoint = f"http://{endpoint}"

        try:
            parsed = urlsplit(endpoint)
            port = parsed.port
        except ValueError as exc:
            raise ValueError(f"Invalid Chrome debugging address: {exc}") from exc

        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or port is None
            or parsed.path not in ("", "/")
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "Enter a debugging address in the form 127.0.0.1:9222 "
                "or http://127.0.0.1:9222."
            )

        return f"{parsed.scheme}://{parsed.netloc}"
