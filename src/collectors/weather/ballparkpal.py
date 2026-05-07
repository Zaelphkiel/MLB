"""BallparkPal — park factors with weather corrections (HR, runs, offensive environment)."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

BPP_BASE = "https://www.ballparkpal.com"


class BallparkPalCollector(BaseCollector):
    source_name = "ballparkpal"

    async def collect(self, **_: Any) -> list[dict]:
        return await self.get_park_factors()

    async def get_park_factors(self) -> list[dict]:
        """Today's game environment ratings with weather-adjusted park factors."""
        url = f"{BPP_BASE}/GameEnvironment.php"
        soup = await self.get_soup(url)
        games = []
        table = soup.find("table", {"id": "gameenvironment"}) or soup.find("table")
        if not table:
            log.warning("ballparkpal_no_table")
            return []
        headers = [th.get_text(strip=True).lower().replace(" ", "_")
                   for th in table.find("thead").find_all("th")]
        for tr in table.find("tbody").find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if not cells or len(cells) < 3:
                continue
            row = dict(zip(headers, cells))
            games.append(row)
        log.info("ballparkpal_fetched", games=len(games))
        return games

    async def get_park_factors_static(self) -> list[dict]:
        """Multi-year park factors (not weather-dependent, season average)."""
        url = f"{BPP_BASE}/ParkFactors.php"
        soup = await self.get_soup(url)
        parks = []
        table = soup.find("table")
        if not table:
            return []
        headers = [th.get_text(strip=True).lower().replace(" ", "_")
                   for th in table.find("thead").find_all("th")]
        for tr in table.find("tbody").find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if cells:
                parks.append(dict(zip(headers, cells)))
        return parks

    async def get_game_environment(self, team_abbr: str) -> dict | None:
        """Get today's environment for a specific team's game."""
        all_games = await self.get_park_factors()
        team_upper = team_abbr.upper()
        for g in all_games:
            if team_upper in str(g.get("away_team", "")).upper() or \
               team_upper in str(g.get("home_team", "")).upper() or \
               team_upper in str(g.get("game", "")).upper():
                return g
        return None
