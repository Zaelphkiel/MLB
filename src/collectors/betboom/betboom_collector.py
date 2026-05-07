"""
BetBoom scraper — MLB games, ALL markets and odds via user's real Chrome.

Fetches:
  - All MLB games listed on BetBoom today
  - Every market category (main, totals, run line, innings, props, etc.)
  - All sub-lines within each market
  - Implied probability computed from European odds
"""
from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass, field
from typing import Any

import structlog
from playwright.async_api import Page, TimeoutError as PWTimeout

from config import settings
from src.browser.chrome_manager import get_chrome_manager

log = structlog.get_logger()

BETBOOM_BASE = settings.betboom_base_url
BETBOOM_MLB = settings.betboom_mlb_url


@dataclass
class BetBoomOdds:
    """Single betting option from BetBoom."""
    label: str           # e.g. "Хозяева", "Тотал Больше 8.5", "Бостон -1.5"
    odds: float          # European format, e.g. 1.85
    implied_prob: float  # 1 / odds
    line: float | None = None   # e.g. 8.5 for totals


@dataclass
class BetBoomMarket:
    """One market block (e.g. "Основные", "Тотал", "Фора", "1-й иннинг")."""
    name: str
    category: str        # main | total | runline | inning | props | other
    options: list[BetBoomOdds] = field(default_factory=list)


@dataclass
class BetBoomGame:
    """Full game entry from BetBoom with all available markets."""
    game_id: str
    home_team: str
    away_team: str
    game_time: str       # local time string from BetBoom
    sport: str = "baseball"
    league: str = "MLB"
    markets: list[BetBoomMarket] = field(default_factory=list)
    url: str = ""


class BetBoomCollector:
    source_name = "betboom"

    async def collect(self) -> list[BetBoomGame]:
        """Fetch all MLB games and their markets from BetBoom."""
        return await self.get_mlb_games()

    async def get_mlb_games(self) -> list[BetBoomGame]:
        manager = await get_chrome_manager()
        page = await manager.new_page()
        try:
            return await self._scrape_mlb_list(page)
        finally:
            await page.close()

    async def get_game_markets(self, game_url: str) -> list[BetBoomMarket]:
        """Get ALL markets for a specific game page."""
        manager = await get_chrome_manager()
        page = await manager.new_page()
        try:
            return await self._scrape_game_page(page, game_url)
        finally:
            await page.close()

    # ── Internal scraping methods ──────────────────────────────────────────

    async def _scrape_mlb_list(self, page: Page) -> list[BetBoomGame]:
        log.info("betboom_navigate", url=BETBOOM_MLB)
        await page.goto(BETBOOM_MLB, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)

        # Try to find MLB-specific section
        await self._expand_baseball_section(page)

        # Try JSON API endpoint first (faster and more reliable)
        api_games = await self._try_api_endpoint(page)
        if api_games:
            log.info("betboom_api_games", count=len(api_games))
            return api_games

        # Fallback: parse DOM
        games = await self._parse_games_from_dom(page)
        log.info("betboom_dom_games", count=len(games))

        # For each game, fetch full markets
        for game in games:
            if game.url:
                try:
                    game.markets = await self._scrape_game_page(page, game.url)
                    await asyncio.sleep(1.5)
                except Exception as e:
                    log.warning("betboom_game_markets_failed", url=game.url, error=str(e))

        return games

    async def _try_api_endpoint(self, page: Page) -> list[BetBoomGame]:
        """Intercept XHR/fetch calls to find BetBoom's internal API."""
        games: list[BetBoomGame] = []
        try:
            # BetBoom uses internal API — capture network requests
            api_data: list[dict] = []

            async def handle_response(response: Any) -> None:
                url = response.url
                if ("api" in url or "events" in url or "sports" in url) and "baseball" in url.lower():
                    try:
                        body = await response.json()
                        api_data.append({"url": url, "data": body})
                    except Exception:
                        pass

            page.on("response", handle_response)
            await page.reload(wait_until="networkidle", timeout=15000)
            await page.wait_for_timeout(3000)
            page.remove_listener("response", handle_response)

            for entry in api_data:
                parsed = self._parse_api_response(entry["data"])
                games.extend(parsed)
        except Exception as e:
            log.debug("betboom_api_intercept_failed", error=str(e))
        return games

    async def _parse_games_from_dom(self, page: Page) -> list[BetBoomGame]:
        games: list[BetBoomGame] = []
        try:
            # BetBoom event rows
            event_rows = await page.query_selector_all(
                "[class*='event-row'], [class*='EventRow'], [class*='match-row'], "
                "[data-testid*='event'], [class*='sport-event']"
            )
            if not event_rows:
                # Try generic approach: find all links that look like game pages
                links = await page.eval_on_selector_all(
                    "a[href*='/event/'], a[href*='/match/'], a[href*='/game/']",
                    "els => els.map(e => ({href: e.href, text: e.innerText}))"
                )
                for link in links[:20]:
                    game = BetBoomGame(
                        game_id=re.search(r"/(\d+)", link.get("href", "")) and
                                re.search(r"/(\d+)", link["href"]).group(1) or "",
                        home_team="", away_team="",
                        game_time="",
                        url=link.get("href", ""),
                    )
                    text = link.get("text", "")
                    if " — " in text or " vs " in text.lower() or " - " in text:
                        parts = re.split(r" [—\-] | vs ", text, maxsplit=1)
                        if len(parts) == 2:
                            game.away_team = parts[0].strip()
                            game.home_team = parts[1].strip()
                    games.append(game)
                return games

            for row in event_rows:
                try:
                    game = await self._parse_event_row(page, row)
                    if game:
                        games.append(game)
                except Exception as e:
                    log.debug("betboom_row_parse_error", error=str(e))
        except Exception as e:
            log.warning("betboom_dom_parse_failed", error=str(e))
        return games

    async def _parse_event_row(self, page: Page, row: Any) -> BetBoomGame | None:
        href = await row.get_attribute("href") or ""
        if not href:
            link = await row.query_selector("a")
            href = await link.get_attribute("href") if link else ""

        # Team names
        team_els = await row.query_selector_all("[class*='team'], [class*='Team'], [class*='participant']")
        teams = []
        for el in team_els[:2]:
            text = await el.inner_text()
            teams.append(text.strip())

        # Time
        time_el = await row.query_selector("[class*='time'], [class*='Time'], [class*='date']")
        game_time = await time_el.inner_text() if time_el else ""

        # Odds (main market, usually 3 buttons: home/draw/away or home/away)
        odds_els = await row.query_selector_all("[class*='odd'], [class*='Odd'], [class*='coef'], button[class*='bet']")
        main_market = BetBoomMarket(name="Основные", category="main")
        labels = ["Хозяева", "Ничья", "Гости"] if len(odds_els) == 3 else ["Хозяева", "Гости"]
        for i, el in enumerate(odds_els[:3]):
            text = await el.inner_text()
            odds_val = self._parse_odds(text)
            if odds_val and odds_val > 1.0:
                main_market.options.append(BetBoomOdds(
                    label=labels[i] if i < len(labels) else f"Option {i+1}",
                    odds=odds_val,
                    implied_prob=round(1 / odds_val, 4),
                ))

        game_id = re.search(r"/(\d+)", href)
        game = BetBoomGame(
            game_id=game_id.group(1) if game_id else "",
            away_team=teams[0] if teams else "",
            home_team=teams[1] if len(teams) > 1 else "",
            game_time=game_time.strip(),
            url=f"{BETBOOM_BASE}{href}" if href.startswith("/") else href,
            markets=[main_market] if main_market.options else [],
        )
        return game

    async def _scrape_game_page(self, page: Page, url: str) -> list[BetBoomMarket]:
        """Full game page — expand and collect ALL market categories."""
        log.info("betboom_game_page", url=url)
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)

        # Click "Все ставки" / "Показать все" to expand all markets
        for btn_text in ["Все ставки", "Все", "Показать все", "Больше", "Развернуть"]:
            try:
                btn = page.locator(f"button:has-text('{btn_text}'), span:has-text('{btn_text}')")
                if await btn.count() > 0:
                    await btn.first.click()
                    await page.wait_for_timeout(1000)
            except Exception:
                pass

        markets: list[BetBoomMarket] = []

        # Find all market sections
        market_sections = await page.query_selector_all(
            "[class*='market'], [class*='Market'], [class*='bet-group'], "
            "[class*='BetGroup'], [class*='outcome-group']"
        )

        if not market_sections:
            # Fallback: extract entire page structure
            markets = await self._parse_markets_generic(page)
            return markets

        for section in market_sections:
            try:
                market = await self._parse_market_section(section)
                if market and market.options:
                    markets.append(market)
            except Exception as e:
                log.debug("betboom_market_section_error", error=str(e))

        log.info("betboom_markets_parsed", url=url, count=len(markets))
        return markets

    async def _parse_market_section(self, section: Any) -> BetBoomMarket | None:
        # Market title
        title_el = await section.query_selector(
            "[class*='title'], [class*='Title'], [class*='name'], [class*='header'], h3, h4"
        )
        title = await title_el.inner_text() if title_el else "Unknown"
        title = title.strip()

        category = self._categorize_market(title)
        market = BetBoomMarket(name=title, category=category)

        # Betting options within this section
        option_els = await section.query_selector_all(
            "[class*='odd'], [class*='Odd'], [class*='outcome'], [class*='Outcome'], "
            "button[class*='bet'], [class*='coef']"
        )
        for el in option_els:
            try:
                label_el = await el.query_selector("[class*='label'], [class*='name'], span:first-child")
                odds_el = await el.query_selector("[class*='odd'], [class*='coef'], [class*='value'], span:last-child")

                label_text = await label_el.inner_text() if label_el else await el.inner_text()
                odds_text = await odds_el.inner_text() if odds_el else ""

                label = label_text.strip()
                odds_val = self._parse_odds(odds_text) or self._parse_odds(label_text)
                if not odds_val or odds_val <= 1.0:
                    continue

                # Extract line from label (e.g. "Больше 8.5" → line=8.5)
                line = self._extract_line(label)

                market.options.append(BetBoomOdds(
                    label=label,
                    odds=odds_val,
                    implied_prob=round(1 / odds_val, 4),
                    line=line,
                ))
            except Exception:
                pass

        return market if market.options else None

    async def _parse_markets_generic(self, page: Page) -> list[BetBoomMarket]:
        """Extract all numeric odds from page text as a fallback."""
        markets: list[BetBoomMarket] = []
        try:
            data = await page.evaluate("""
                () => {
                    const markets = [];
                    document.querySelectorAll('[class*="market"], [class*="Market"]').forEach(m => {
                        const title = (m.querySelector('h3,h4,[class*="title"],[class*="Title"]') || {}).innerText || 'Unknown';
                        const odds = [];
                        m.querySelectorAll('[class*="odd"],[class*="coef"],[class*="Odd"]').forEach(o => {
                            odds.push({text: o.innerText, ariaLabel: o.getAttribute('aria-label') || ''});
                        });
                        if (odds.length > 0) markets.push({title, odds});
                    });
                    return markets;
                }
            """)
            for m in (data or []):
                market = BetBoomMarket(name=m.get("title", ""), category=self._categorize_market(m.get("title", "")))
                for o in m.get("odds", []):
                    text = o.get("text", "") + " " + o.get("ariaLabel", "")
                    odds_val = self._parse_odds(text)
                    if odds_val and odds_val > 1.0:
                        line = self._extract_line(text)
                        market.options.append(BetBoomOdds(
                            label=text.strip()[:80],
                            odds=odds_val,
                            implied_prob=round(1 / odds_val, 4),
                            line=line,
                        ))
                if market.options:
                    markets.append(market)
        except Exception as e:
            log.warning("betboom_generic_parse_failed", error=str(e))
        return markets

    async def _expand_baseball_section(self, page: Page) -> None:
        try:
            mlb_link = page.locator("text=MLB, text=Бейсбол, a[href*='baseball']")
            if await mlb_link.count() > 0:
                await mlb_link.first.click()
                await page.wait_for_timeout(1500)
        except Exception:
            pass

    def _parse_api_response(self, data: Any) -> list[BetBoomGame]:
        """Parse BetBoom JSON API response (format varies by endpoint)."""
        games: list[BetBoomGame] = []
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = (
                data.get("events") or data.get("matches") or
                data.get("data", {}).get("events") or []
            )
            if not isinstance(items, list):
                return []
        else:
            return []

        for item in items:
            if not isinstance(item, dict):
                continue
            game = BetBoomGame(
                game_id=str(item.get("id", item.get("eventId", ""))),
                home_team=item.get("home", {}).get("name", "") if isinstance(item.get("home"), dict)
                         else item.get("homeName", item.get("home_team", "")),
                away_team=item.get("away", {}).get("name", "") if isinstance(item.get("away"), dict)
                         else item.get("awayName", item.get("away_team", "")),
                game_time=str(item.get("startDate", item.get("date", ""))),
                url=f"{BETBOOM_BASE}/event/{item.get('id', '')}",
            )
            # Parse markets from API response
            markets_raw = item.get("markets", item.get("outcomes", []))
            if isinstance(markets_raw, list):
                for m_raw in markets_raw:
                    market = self._parse_api_market(m_raw)
                    if market:
                        game.markets.append(market)
            games.append(game)
        return games

    def _parse_api_market(self, m: dict) -> BetBoomMarket | None:
        name = m.get("name", m.get("marketName", "Unknown"))
        category = self._categorize_market(name)
        market = BetBoomMarket(name=name, category=category)
        outcomes = m.get("outcomes", m.get("selections", []))
        for o in (outcomes or []):
            odds_val = self._to_float(o.get("odds", o.get("price", o.get("coef"))))
            if not odds_val or odds_val <= 1.0:
                continue
            market.options.append(BetBoomOdds(
                label=o.get("name", o.get("label", "")),
                odds=odds_val,
                implied_prob=round(1 / odds_val, 4),
                line=self._to_float(o.get("line", o.get("handicap"))),
            ))
        return market if market.options else None

    @staticmethod
    def _categorize_market(name: str) -> str:
        n = name.lower()
        if any(w in n for w in ["тотал", "total", "over", "under", "больше", "меньше"]):
            return "total"
        if any(w in n for w in ["фора", "handicap", "run line", "форa"]):
            return "runline"
        if any(w in n for w in ["иннинг", "inning"]):
            return "inning"
        if any(w in n for w in ["страйк", "хит", "хоум-ран", "hr", "strike", "prop", "игрок"]):
            return "props"
        if any(w in n for w in ["основн", "победитель", "итог", "winner", "moneyline", "p1p2"]):
            return "main"
        return "other"

    @staticmethod
    def _parse_odds(text: str) -> float | None:
        text = text.strip().replace(",", ".")
        m = re.search(r"\b(\d{1,2}\.\d{2,4})\b", text)
        if m:
            val = float(m.group(1))
            return val if 1.01 <= val <= 50.0 else None
        return None

    @staticmethod
    def _extract_line(text: str) -> float | None:
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:руна?|run)?$", text.strip())
        if m:
            try:
                return float(m.group(1).replace(",", "."))
            except ValueError:
                pass
        return None

    @staticmethod
    def _to_float(val: Any) -> float | None:
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    def to_dict_list(self, games: list[BetBoomGame]) -> list[dict]:
        result = []
        for g in games:
            result.append({
                "game_id": g.game_id,
                "away_team": g.away_team,
                "home_team": g.home_team,
                "game_time": g.game_time,
                "url": g.url,
                "markets": [
                    {
                        "name": m.name,
                        "category": m.category,
                        "options": [
                            {
                                "label": o.label,
                                "odds": o.odds,
                                "implied_prob": o.implied_prob,
                                "line": o.line,
                            }
                            for o in m.options
                        ],
                    }
                    for m in g.markets
                ],
            })
        return result
