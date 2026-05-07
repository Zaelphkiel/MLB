"""NBC Sports Rotoworld — fast player news feed (injuries, roles, call-ups)."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

RW_BASE = "https://www.nbcsports.com/fantasy/baseball"


class RotoworldCollector(BaseCollector):
    source_name = "rotoworld"

    async def collect(self, limit: int = 50, **_: Any) -> list[dict]:
        return await self.get_player_news(limit)

    async def get_player_news(self, limit: int = 50) -> list[dict]:
        """Latest MLB player news from Rotoworld/NBC Sports."""
        url = f"{RW_BASE}/player-news"
        soup = await self.get_soup(url)
        news = []

        # NBC Sports Rotoworld uses specific CSS classes
        for item in soup.find_all("div", {"class": "player-news-item"})[:limit]:
            player_el = item.find("a", {"class": "player-news-item__name"})
            team_el = item.find("span", {"class": "player-news-item__team"})
            position_el = item.find("span", {"class": "player-news-item__position"})
            headline_el = item.find("h3", {"class": "player-news-item__headline"})
            body_el = item.find("p", {"class": "player-news-item__body"})
            analysis_el = item.find("p", {"class": "player-news-item__analysis"})
            ts_el = item.find("time") or item.find("span", {"class": "player-news-item__time"})
            impact_el = item.find("span", {"class": "player-news-item__impact"})

            news.append({
                "source": "rotoworld",
                "player_name": player_el.get_text(strip=True) if player_el else "",
                "team": team_el.get_text(strip=True) if team_el else "",
                "position": position_el.get_text(strip=True) if position_el else "",
                "headline": headline_el.get_text(strip=True) if headline_el else "",
                "body": body_el.get_text(strip=True) if body_el else "",
                "analysis": analysis_el.get_text(strip=True) if analysis_el else "",
                "timestamp": ts_el.get("datetime", ts_el.get_text(strip=True)) if ts_el else "",
                "impact": impact_el.get_text(strip=True) if impact_el else "",
            })

        log.info("rotoworld_news_fetched", count=len(news))
        return news

    async def get_injury_news(self) -> list[dict]:
        """Filter news for injury-related items only."""
        all_news = await self.get_player_news(limit=100)
        injury_keywords = {
            "il", "injured", "injury", "day-to-day", "dtd", "scratch", "scratched",
            "disabled", "surgery", "strain", "sprain", "fracture", "concussion",
        }
        return [
            n for n in all_news
            if any(kw in (n.get("headline", "") + n.get("body", "")).lower()
                   for kw in injury_keywords)
        ]
