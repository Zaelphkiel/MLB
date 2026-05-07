"""MLB Stats API — schedule and game data."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

MLB_API = "https://statsapi.mlb.com/api/v1"


class ScheduleCollector(BaseCollector):
    source_name = "mlb_schedule"

    async def collect(self, game_date: date | None = None, **_: Any) -> list[dict]:
        return await self.get_schedule(game_date or date.today())

    async def get_schedule(self, game_date: date) -> list[dict]:
        url = f"{MLB_API}/schedule"
        params = {
            "sportId": 1,
            "date": game_date.strftime("%Y-%m-%d"),
            "hydrate": "team,linescore,probablePitcher,weather,venue",
        }
        data = await self.get_json(url, params=params)
        games = []
        for date_entry in data.get("dates", []):
            for g in date_entry.get("games", []):
                games.append(self._parse_game(g))
        log.info("schedule_fetched", date=str(game_date), games=len(games))
        return games

    async def get_game_detail(self, game_pk: int) -> dict:
        url = f"{MLB_API}/game/{game_pk}/feed/live"
        data = await self.get_json(url)
        return self._parse_live_feed(data)

    async def get_season_schedule(self, season: int, team_id: int | None = None) -> list[dict]:
        url = f"{MLB_API}/schedule"
        params: dict = {
            "sportId": 1,
            "season": season,
            "gameType": "R",
            "hydrate": "team,probablePitcher",
        }
        if team_id:
            params["teamId"] = team_id
        data = await self.get_json(url, params=params)
        games = []
        for date_entry in data.get("dates", []):
            for g in date_entry.get("games", []):
                games.append(self._parse_game(g))
        return games

    def _parse_game(self, g: dict) -> dict:
        return {
            "game_pk": g.get("gamePk"),
            "game_date": g.get("gameDate"),
            "status": g.get("status", {}).get("abstractGameState"),
            "status_detail": g.get("status", {}).get("detailedState"),
            "home_team_id": g.get("teams", {}).get("home", {}).get("team", {}).get("id"),
            "home_team_name": g.get("teams", {}).get("home", {}).get("team", {}).get("name"),
            "away_team_id": g.get("teams", {}).get("away", {}).get("team", {}).get("id"),
            "away_team_name": g.get("teams", {}).get("away", {}).get("team", {}).get("name"),
            "home_score": g.get("teams", {}).get("home", {}).get("score"),
            "away_score": g.get("teams", {}).get("away", {}).get("score"),
            "venue_id": g.get("venue", {}).get("id"),
            "venue_name": g.get("venue", {}).get("name"),
            "home_probable_pitcher": self._parse_pitcher(
                g.get("teams", {}).get("home", {}).get("probablePitcher")
            ),
            "away_probable_pitcher": self._parse_pitcher(
                g.get("teams", {}).get("away", {}).get("probablePitcher")
            ),
            "weather": g.get("weather"),
            "linescore": g.get("linescore"),
        }

    def _parse_pitcher(self, p: dict | None) -> dict | None:
        if not p:
            return None
        return {
            "id": p.get("id"),
            "full_name": p.get("fullName"),
            "era": p.get("stats", {}).get("pitching", {}).get("era") if p.get("stats") else None,
        }

    def _parse_live_feed(self, data: dict) -> dict:
        gd = data.get("gameData", {})
        ld = data.get("liveData", {})
        return {
            "game_pk": gd.get("game", {}).get("pk"),
            "status": gd.get("status", {}).get("abstractGameState"),
            "teams": gd.get("teams"),
            "players": gd.get("players"),
            "weather": gd.get("weather"),
            "venue": gd.get("venue"),
            "boxscore": ld.get("boxscore"),
            "linescore": ld.get("linescore"),
            "plays": ld.get("plays"),
            "decisions": ld.get("decisions"),
        }
