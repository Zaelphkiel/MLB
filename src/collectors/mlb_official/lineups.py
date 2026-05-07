"""MLB Stats API — starting lineups and batting orders."""
from __future__ import annotations

from datetime import date
from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

MLB_API = "https://statsapi.mlb.com/api/v1"


class LineupsCollector(BaseCollector):
    source_name = "mlb_lineups"

    async def collect(self, game_date: date | None = None, **_: Any) -> list[dict]:
        return await self.get_lineups(game_date or date.today())

    async def get_lineups(self, game_date: date) -> list[dict]:
        """Return confirmed lineups for all games on a given date."""
        url = f"{MLB_API}/schedule"
        params = {
            "sportId": 1,
            "date": game_date.strftime("%Y-%m-%d"),
            "hydrate": "lineups",
        }
        data = await self.get_json(url, params=params)
        result = []
        for date_entry in data.get("dates", []):
            for g in date_entry.get("games", []):
                game_pk = g.get("gamePk")
                lineups = g.get("lineups", {})
                if lineups:
                    result.append({
                        "game_pk": game_pk,
                        "home_lineup": self._parse_lineup(lineups.get("homePlayers", [])),
                        "away_lineup": self._parse_lineup(lineups.get("awayPlayers", [])),
                        "confirmed": True,
                    })
        log.info("lineups_fetched", date=str(game_date), games_with_lineups=len(result))
        return result

    async def get_game_boxscore(self, game_pk: int) -> dict:
        url = f"{MLB_API}/game/{game_pk}/boxscore"
        data = await self.get_json(url)
        return {
            "game_pk": game_pk,
            "home": self._parse_boxscore_team(data.get("teams", {}).get("home", {})),
            "away": self._parse_boxscore_team(data.get("teams", {}).get("away", {})),
        }

    async def get_player_stats(self, player_id: int, season: int | None = None) -> dict:
        url = f"{MLB_API}/people/{player_id}"
        hydrate = "stats(type=season),stats(type=career),currentTeam"
        if season:
            hydrate += f",stats(type=season,season={season})"
        data = await self.get_json(url, params={"hydrate": hydrate})
        people = data.get("people", [{}])
        return people[0] if people else {}

    async def get_roster(self, team_id: int, roster_type: str = "active") -> list[dict]:
        """roster_type: active | fullSeason | depthChart | nonRosterInvitees"""
        url = f"{MLB_API}/teams/{team_id}/roster"
        data = await self.get_json(url, params={"rosterType": roster_type})
        return data.get("roster", [])

    def _parse_lineup(self, players: list[dict]) -> list[dict]:
        result = []
        for p in players:
            result.append({
                "batting_order": p.get("battingOrder"),
                "player_id": p.get("id"),
                "full_name": p.get("fullName"),
                "position": p.get("primaryPosition", {}).get("abbreviation"),
            })
        return sorted(result, key=lambda x: x.get("batting_order") or 999)

    def _parse_boxscore_team(self, team: dict) -> dict:
        batters = []
        for pid, pdata in team.get("players", {}).items():
            ba = pdata.get("battingOrder")
            if ba:
                batters.append({
                    "player_id": pdata.get("person", {}).get("id"),
                    "full_name": pdata.get("person", {}).get("fullName"),
                    "batting_order": ba,
                    "position": pdata.get("position", {}).get("abbreviation"),
                    "stats": pdata.get("stats", {}).get("batting", {}),
                })
        return {
            "team_id": team.get("team", {}).get("id"),
            "team_name": team.get("team", {}).get("name"),
            "batters": sorted(batters, key=lambda x: x.get("batting_order") or 999),
            "pitchers": [
                {
                    "player_id": p.get("person", {}).get("id"),
                    "full_name": p.get("person", {}).get("fullName"),
                    "stats": p.get("stats", {}).get("pitching", {}),
                }
                for pid, p in team.get("players", {}).items()
                if p.get("position", {}).get("abbreviation") == "P"
            ],
        }
