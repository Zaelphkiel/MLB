"""MLB Stats API — probable pitchers and pitcher stats."""
from __future__ import annotations

from datetime import date
from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

MLB_API = "https://statsapi.mlb.com/api/v1"


class ProbablePitchersCollector(BaseCollector):
    source_name = "mlb_pitchers"

    async def collect(self, game_date: date | None = None, **_: Any) -> list[dict]:
        return await self.get_probable_pitchers(game_date or date.today())

    async def get_probable_pitchers(self, game_date: date) -> list[dict]:
        url = f"{MLB_API}/schedule"
        params = {
            "sportId": 1,
            "date": game_date.strftime("%Y-%m-%d"),
            "hydrate": "probablePitcher(stats(type=season))",
        }
        data = await self.get_json(url, params=params)
        pitchers = []
        for date_entry in data.get("dates", []):
            for g in date_entry.get("games", []):
                game_pk = g.get("gamePk")
                for side in ("home", "away"):
                    p = g.get("teams", {}).get(side, {}).get("probablePitcher")
                    if p:
                        pitchers.append({
                            "game_pk": game_pk,
                            "side": side,
                            "team_id": g.get("teams", {}).get(side, {}).get("team", {}).get("id"),
                            "pitcher_id": p.get("id"),
                            "full_name": p.get("fullName"),
                            "stats": p.get("stats"),
                        })
        log.info("probable_pitchers_fetched", date=str(game_date), count=len(pitchers))
        return pitchers

    async def get_pitcher_stats(self, player_id: int, season: int | None = None) -> dict:
        """Fetch full pitcher stats: season, career, last 7/14/30 days splits."""
        url = f"{MLB_API}/people/{player_id}"
        hydrate = "stats(type=season),stats(type=career),stats(type=gameLog,limit=10)"
        if season:
            hydrate += f",stats(type=season,season={season})"
        data = await self.get_json(url, params={"hydrate": hydrate})
        people = data.get("people", [{}])
        return people[0] if people else {}

    async def get_pitcher_game_log(self, player_id: int, season: int) -> list[dict]:
        url = f"{MLB_API}/people/{player_id}/stats"
        params = {
            "stats": "gameLog",
            "season": season,
            "group": "pitching",
        }
        data = await self.get_json(url, params=params)
        splits = []
        for stat_group in data.get("stats", []):
            splits.extend(stat_group.get("splits", []))
        return splits

    async def get_pitcher_vs_team(self, player_id: int, opposing_team_id: int) -> dict:
        url = f"{MLB_API}/people/{player_id}/stats"
        params = {
            "stats": "vsTeam",
            "opposingTeamId": opposing_team_id,
            "group": "pitching",
        }
        data = await self.get_json(url, params=params)
        return data
