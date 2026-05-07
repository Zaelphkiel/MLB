"""Covers — expert picks, previews, odds, ATS trends, weather."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

COVERS_BASE = "https://www.covers.com/sport/baseball/mlb"


class CoversCollector(BaseCollector):
    source_name = "covers"

    async def collect(self, **_: Any) -> dict:
        picks = await self.get_picks()
        matchups = await self.get_matchups()
        return {"picks": picks, "matchups": matchups}

    async def get_picks(self) -> list[dict]:
        url = f"{COVERS_BASE}/picks"
        soup = await self.get_soup(url)
        picks = []
        for item in soup.find_all("article", {"class": "picks-article"}):
            title_el = item.find("h3") or item.find("h2")
            pick_el = item.find("span", {"class": "pick"})
            analysis_el = item.find("p", {"class": "analysis"})
            ts_el = item.find("time") or item.find("span", {"class": "date"})
            picks.append({
                "source": "covers",
                "title": title_el.get_text(strip=True) if title_el else "",
                "pick": pick_el.get_text(strip=True) if pick_el else "",
                "analysis": analysis_el.get_text(strip=True) if analysis_el else "",
                "timestamp": ts_el.get("datetime", "") if ts_el else "",
            })
        log.info("covers_picks_fetched", count=len(picks))
        return picks

    async def get_matchups(self) -> list[dict]:
        url = f"{COVERS_BASE}/matchups"
        soup = await self.get_soup(url)
        matchups = []
        for card in soup.find_all("div", {"class": "cmg_matchup_game_box"}):
            away_el = card.find("span", {"class": "cmg_matchup_game_box_team_away"})
            home_el = card.find("span", {"class": "cmg_matchup_game_box_team_home"})
            ml_away_el = card.find("span", {"class": "cmg_moneyline_away"})
            ml_home_el = card.find("span", {"class": "cmg_moneyline_home"})
            total_el = card.find("span", {"class": "cmg_total"})
            rl_el = card.find("span", {"class": "cmg_runline"})
            time_el = card.find("span", {"class": "cmg_game_time"})
            matchups.append({
                "source": "covers",
                "away_team": away_el.get_text(strip=True) if away_el else "",
                "home_team": home_el.get_text(strip=True) if home_el else "",
                "moneyline_away": ml_away_el.get_text(strip=True) if ml_away_el else "",
                "moneyline_home": ml_home_el.get_text(strip=True) if ml_home_el else "",
                "total": total_el.get_text(strip=True) if total_el else "",
                "run_line": rl_el.get_text(strip=True) if rl_el else "",
                "game_time": time_el.get_text(strip=True) if time_el else "",
            })
        log.info("covers_matchups_fetched", count=len(matchups))
        return matchups

    async def get_game_preview(self, game_slug: str) -> dict:
        url = f"{COVERS_BASE}/game/{game_slug}/preview"
        soup = await self.get_soup(url)
        title_el = soup.find("h1")
        content_el = soup.find("div", {"class": "article-content"})
        pick_el = soup.find("div", {"class": "article-pick"})
        return {
            "source": "covers",
            "title": title_el.get_text(strip=True) if title_el else "",
            "content": content_el.get_text(strip=True) if content_el else "",
            "pick": pick_el.get_text(strip=True) if pick_el else "",
        }
