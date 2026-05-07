"""FanGraphs — wRC+, WAR, FIP, xFIP, SIERA, K%, BB%, splits, leaderboards."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

FG_API = "https://www.fangraphs.com/api"
FG_BASE = "https://www.fangraphs.com"


class FanGraphsCollector(BaseCollector):
    source_name = "fangraphs"

    # stat_type: bat | pit | fld
    # pos: all | 1B | 2B | SS | 3B | LF | CF | RF | C | DH | P | RP | SP
    BATTING_STATS = "BB%,K%,AVG,OBP,SLG,OPS,wOBA,wRC+,ISO,BABIP,WAR,HR,R,RBI,SB"
    PITCHING_STATS = "ERA,FIP,xFIP,SIERA,WAR,K%,BB%,K-BB%,HR/9,WHIP,IP,SwStr%,CSW%,LOB%"
    STATCAST_PITCH = "xFIP,xERA,SIERA,SwStr%,CSW%,Stuff+"

    async def collect(self, **_: Any) -> dict:
        batting = await self.get_batting_leaderboard()
        pitching = await self.get_pitching_leaderboard()
        return {"batting": batting, "pitching": pitching}

    async def get_batting_leaderboard(
        self,
        season: int = 2025,
        min_pa: int = 50,
        last_n_days: int | None = None,
    ) -> list[dict]:
        url = f"{FG_API}/leaders/major-league/data"
        params = {
            "age": "",
            "pos": "all",
            "stats": "bat",
            "lg": "all",
            "qual": min_pa,
            "season": season,
            "season1": season,
            "ind": 0,
            "team": 0,
            "pageitems": 500,
            "pagenum": 1,
            "type": self.BATTING_STATS,
        }
        if last_n_days:
            params["startdate"] = ""
            params["enddate"] = ""
            params["month"] = last_n_days  # FG uses month param for rolling windows
        data = await self.get_json(url, params=params)
        return data.get("data", [])

    async def get_pitching_leaderboard(
        self,
        season: int = 2025,
        min_ip: int = 10,
        sp_only: bool = False,
    ) -> list[dict]:
        url = f"{FG_API}/leaders/major-league/data"
        params = {
            "age": "",
            "pos": "SP" if sp_only else "all",
            "stats": "pit",
            "lg": "all",
            "qual": min_ip,
            "season": season,
            "season1": season,
            "ind": 0,
            "team": 0,
            "pageitems": 500,
            "pagenum": 1,
            "type": self.PITCHING_STATS,
        }
        data = await self.get_json(url, params=params)
        return data.get("data", [])

    async def get_team_batting(self, season: int = 2025) -> list[dict]:
        url = f"{FG_API}/leaders/major-league/data"
        params = {
            "pos": "all",
            "stats": "bat",
            "lg": "all",
            "qual": 0,
            "season": season,
            "season1": season,
            "ind": 0,
            "team": "0,ts",  # team totals
            "pageitems": 50,
            "type": self.BATTING_STATS,
        }
        data = await self.get_json(url, params=params)
        return data.get("data", [])

    async def get_team_pitching(self, season: int = 2025) -> list[dict]:
        url = f"{FG_API}/leaders/major-league/data"
        params = {
            "pos": "all",
            "stats": "pit",
            "lg": "all",
            "qual": 0,
            "season": season,
            "season1": season,
            "ind": 0,
            "team": "0,ts",
            "pageitems": 50,
            "type": self.PITCHING_STATS,
        }
        data = await self.get_json(url, params=params)
        return data.get("data", [])

    async def get_player_splits(self, player_id: int, split: str = "vsLHP") -> list[dict]:
        """split: vsLHP | vsRHP | Home | Away | LastXDays"""
        url = f"{FG_API}/players/splits"
        params = {"playerid": player_id, "split": split}
        data = await self.get_json(url, params=params)
        return data.get("data", [])

    async def get_depth_charts(self) -> list[dict]:
        url = f"{FG_API}/depth-charts/roster"
        data = await self.get_json(url)
        return data.get("rosters", [])

    async def get_bullpen_workload(self, season: int = 2025) -> list[dict]:
        """RP stats including workload, leverage, save ops."""
        url = f"{FG_API}/leaders/major-league/data"
        params = {
            "pos": "RP",
            "stats": "pit",
            "lg": "all",
            "qual": 0,
            "season": season,
            "season1": season,
            "ind": 0,
            "team": 0,
            "pageitems": 500,
            "type": "ERA,FIP,K%,BB%,IP,SV,HLD,BS,gmLI,WAR",
        }
        data = await self.get_json(url, params=params)
        return data.get("data", [])
