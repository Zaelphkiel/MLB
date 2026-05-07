"""
Chrome browser manager — connects to the user's real Chrome via CDP.

Two modes:
  1. CDP (default): attach to already-running Chrome with --remote-debugging-port=9222
  2. Profile: launch Chrome with user's profile dir (keeps cookies/sessions)

To use CDP mode, launch Chrome once with:
  chrome.exe --remote-debugging-port=9222 --no-first-run --no-default-browser-check

The port and profile path are configured in .env:
  CHROME_CDP_URL=http://localhost:9222
  CHROME_PROFILE_PATH=C:/Users/YourName/AppData/Local/Google/Chrome/User Data
  CHROME_PROFILE_NAME=Default
"""
from __future__ import annotations

import asyncio
from typing import Any

import structlog
from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    Playwright,
    async_playwright,
)

from config import settings

log = structlog.get_logger()


class ChromeManager:
    """
    Manages a single persistent connection to the user's Chrome browser.
    Keeps the browser open and reuses pages to avoid re-login.
    """

    def __init__(self) -> None:
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def start(self) -> None:
        """Connect to Chrome (CDP) or launch with profile."""
        self._playwright = await async_playwright().start()

        cdp_url = getattr(settings, "chrome_cdp_url", "http://localhost:9222")
        profile_path = getattr(settings, "chrome_profile_path", "")
        profile_name = getattr(settings, "chrome_profile_name", "Default")

        if cdp_url:
            try:
                log.info("chrome_cdp_connecting", url=cdp_url)
                self._browser = await self._playwright.chromium.connect_over_cdp(cdp_url)
                contexts = self._browser.contexts
                self._context = contexts[0] if contexts else await self._browser.new_context()
                log.info("chrome_cdp_connected")
                return
            except Exception as e:
                log.warning("chrome_cdp_failed", error=str(e), fallback="profile_launch")

        if profile_path:
            log.info("chrome_profile_launch", path=profile_path, profile=profile_name)
            self._context = await self._playwright.chromium.launch_persistent_context(
                user_data_dir=profile_path,
                channel="chrome",
                headless=False,
                args=["--no-first-run", "--no-default-browser-check"],
                viewport={"width": 1280, "height": 900},
            )
            log.info("chrome_profile_launched")
            return

        # Fallback: headless Chromium (no saved session)
        log.warning("chrome_no_config_fallback", note="Using headless Chromium — no saved sessions")
        self._browser = await self._playwright.chromium.launch(headless=True)
        self._context = await self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        )

    async def new_page(self) -> Page:
        if not self._context:
            await self.start()
        page = await self._context.new_page()  # type: ignore[union-attr]
        return page

    async def close(self) -> None:
        if self._context and not self._browser:
            # Persistent context — don't close to preserve session
            pass
        elif self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def __aenter__(self) -> "ChromeManager":
        await self.start()
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self.close()


# Global singleton for reuse across collectors
_manager: ChromeManager | None = None


async def get_chrome_manager() -> ChromeManager:
    global _manager
    if _manager is None:
        _manager = ChromeManager()
        await _manager.start()
    return _manager
