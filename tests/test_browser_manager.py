import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from browser_manager import BrowserManager


class FakePage:
    def __init__(self, title, url):
        self._title = title
        self.url = url
        self.goto = Mock()

    def title(self):
        return self._title


class FakeContext:
    def __init__(self, pages):
        self.pages = pages
        self.close = Mock()


class BrowserManagerTests(unittest.TestCase):
    def _playwright(self):
        playwright = Mock()
        starter = Mock()
        starter.start.return_value = playwright
        return starter, playwright

    def test_connect_select_and_disconnect_leaves_existing_browser_open(self):
        pages = [
            FakePage("Match", "https://example.test/match"),
            FakePage("News", "https://example.test/news"),
        ]
        context = FakeContext(pages)
        browser = Mock(contexts=[context])
        starter, playwright = self._playwright()
        playwright.chromium.connect_over_cdp.return_value = browser

        with tempfile.TemporaryDirectory() as temp_dir:
            manager = BrowserManager(Path(temp_dir) / "profile")
            with patch("browser_manager.sync_playwright", return_value=starter):
                options = manager.connect_to_existing_browser("9222")
                manager.select_page(1, "https://example.test/video")
                manager.close()

        self.assertEqual(len(options), 2)
        self.assertIn("Match", options[0])
        playwright.chromium.connect_over_cdp.assert_called_once_with(
            "http://127.0.0.1:9222"
        )
        pages[1].goto.assert_called_once_with(
            "https://example.test/video",
            wait_until="domcontentloaded",
            timeout=60_000,
        )
        context.close.assert_not_called()
        browser.close.assert_not_called()
        playwright.stop.assert_called_once()

    def test_launch_mode_closes_its_owned_context(self):
        page = FakePage("Start", "about:blank")
        context = FakeContext([page])
        starter, playwright = self._playwright()
        playwright.chromium.launch_persistent_context.return_value = context

        with tempfile.TemporaryDirectory() as temp_dir:
            manager = BrowserManager(Path(temp_dir) / "profile")
            with patch("browser_manager.sync_playwright", return_value=starter):
                manager.launch_browser("https://example.test")
                manager.close()

        context.close.assert_called_once()
        playwright.stop.assert_called_once()

    def test_connect_without_open_pages_reports_error_and_disconnects(self):
        context = FakeContext([])
        starter, playwright = self._playwright()
        playwright.chromium.connect_over_cdp.return_value = Mock(contexts=[context])

        manager = BrowserManager()
        with patch("browser_manager.sync_playwright", return_value=starter):
            with self.assertRaisesRegex(RuntimeError, "no open pages"):
                manager.connect_to_existing_browser("127.0.0.1:9222")

        context.close.assert_not_called()
        playwright.stop.assert_called_once()

    def test_debugging_port_and_address_are_normalized(self):
        self.assertEqual(
            BrowserManager._normalize_endpoint("9222"),
            "http://127.0.0.1:9222",
        )
        self.assertEqual(
            BrowserManager._normalize_endpoint("localhost:9223"),
            "http://localhost:9223",
        )
        with self.assertRaises(ValueError):
            BrowserManager._normalize_endpoint("localhost")


if __name__ == "__main__":
    unittest.main()
