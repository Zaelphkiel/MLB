"""CBS Sports — injury table, player news, team injury tracker."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

CBS_BASE = "https://www.cbssports.com/mlb"


class CBSSportsCollector(BaseCollector):
    source_name = "cbs_sports"

    async def collect(self, **_: Any) -> dict:
        injuries = await self.get_injuries()
        news = await self.get_player_news()
        return {"injuries": injuries, "news": news}

    async def get_injuries(self) -> list[dict]:
        """CBS MLB injury report — all teams, sorted by status."""
        url = f"{CBS_BASE}/injuries/"
        soup = await self.get_soup(url)
        injuries = []
        # CBS uses a table per team
        for team_section in soup.find_all("div", {"class": "TeamLogoNameLockup"}):
            team_name = team_section.get_text(strip=True)
            table = team_section.find_next("table")
            if not table:
                continue
            for tr in table.find_all("tr")[1:]:
                tds = tr.find_all("td")
                if len(tds) < 4:
                    continue
                injuries.append({
                    "source": "cbs",
                    "team": team_name,
                    "player_name": tds[0].get_text(strip=True),
                    "position": tds[1].get_text(strip=True),
                    "injury": tds[2].get_text(strip=True),
                    "status": tds[3].get_text(strip=True),
                    "expected_return": tds[4].get_text(strip=True) if len(tds) > 4 else "",
                })
        log.info("cbs_injuries_fetched", count=len(injuries))
        return injuries

    async def get_player_news(self, limit: int = 50) -> list[dict]:
        url = f"{CBS_BASE}/players/news/"
        soup = await self.get_soup(url)
        news = []
        for item in soup.find_all("article", {"class": "NewsTeaser"})[:limit]:
            headline_el = item.find("h3") or item.find("h2")
            body_el = item.find("p")
            player_el = item.find("a", {"class": "player"}) or item.find("span", {"class": "player"})
            team_el = item.find("span", {"class": "team"})
            ts_el = item.find("time") or item.find("span", {"class": "date"})
            news.append({
                "source": "cbs",
                "player_name": player_el.get_text(strip=True) if player_el else "",
                "team": team_el.get_text(strip=True) if team_el else "",
                "headline": headline_el.get_text(strip=True) if headline_el else "",
                "body": body_el.get_text(strip=True) if body_el else "",
                "timestamp": ts_el.get("datetime", "") if ts_el else "",
            })
        log.info("cbs_news_fetched", count=len(news))
        return news

    async def get_team_injuries(self, team_abbr: str) -> list[dict]:
        url = f"{CBS_BASE}/teams/{team_abbr.lower()}-injuries/"
        soup = await self.get_soup(url)
        injuries = []
        table = soup.find("table")
        if not table:
            return []
        for tr in table.find_all("tr")[1:]:
            tds = tr.find_all("td")
            if len(tds) < 3:
                continue
            injuries.append({
                "source": "cbs",
                "team": team_abbr,
                "player_name": tds[0].get_text(strip=True),
                "position": tds[1].get_text(strip=True) if len(tds) > 1 else "",
                "injury": tds[2].get_text(strip=True) if len(tds) > 2 else "",
                "status": tds[3].get_text(strip=True) if len(tds) > 3 else "",
                "expected_return": tds[4].get_text(strip=True) if len(tds) > 4 else "",
            })
        return injuries
