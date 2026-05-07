"""Base HTTP client and scraper with retry, rate-limiting and proxy support."""
from __future__ import annotations

import asyncio
import random
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx
import structlog
from bs4 import BeautifulSoup
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config import settings

log = structlog.get_logger()

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
}


class BaseCollector(ABC):
    """Async HTTP collector with rate limiting and retry logic."""

    source_name: str = "base"

    def __init__(self) -> None:
        proxies = {}
        if settings.http_proxy:
            proxies = {"http://": settings.http_proxy, "https://": settings.https_proxy}

        self._client = httpx.AsyncClient(
            headers=HEADERS,
            timeout=settings.scrape_timeout,
            follow_redirects=True,
            http2=True,
            proxies=proxies or None,
        )
        self._last_request: float = 0.0

    async def __aenter__(self) -> "BaseCollector":
        return self

    async def __aexit__(self, *_: Any) -> None:
        await self._client.aclose()

    async def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request
        delay = random.uniform(settings.scrape_delay_min, settings.scrape_delay_max)
        if elapsed < delay:
            await asyncio.sleep(delay - elapsed)
        self._last_request = time.monotonic()

    @retry(
        retry=retry_if_exception_type((httpx.HTTPError, httpx.TimeoutException)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        await self._throttle()
        log.debug("http_get", source=self.source_name, url=url)
        resp = await self._client.get(url, **kwargs)
        resp.raise_for_status()
        return resp

    async def get_json(self, url: str, **kwargs: Any) -> Any:
        resp = await self.get(url, **kwargs)
        return resp.json()

    async def get_soup(self, url: str, **kwargs: Any) -> BeautifulSoup:
        resp = await self.get(url, **kwargs)
        return BeautifulSoup(resp.text, "lxml")

    @abstractmethod
    async def collect(self, **kwargs: Any) -> Any:
        """Main collection entry point."""
