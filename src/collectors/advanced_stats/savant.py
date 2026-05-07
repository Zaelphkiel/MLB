"""Baseball Savant — Statcast xwOBA, xERA, Barrel%, exit velocity, pitch data."""
from __future__ import annotations

import io
from typing import Any

import pandas as pd
import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

SAVANT = "https://baseballsavant.mlb.com"


class BaseballSavantCollector(BaseCollector):
    source_name = "baseball_savant"

    async def collect(self, **_: Any) -> dict:
        batting = await self.get_expected_stats_batting()
        pitching = await self.get_expected_stats_pitching()
        return {"batting": batting, "pitching": pitching}

    async def get_expected_stats_batting(self, season: int = 2025, min_pa: int = 50) -> list[dict]:
        """xwOBA, xBA, xSLG, Barrel%, Hard-Hit%, exit velocity for batters."""
        url = f"{SAVANT}/leaderboard/expected_statistics"
        params = {
            "type": "batter",
            "year": season,
            "position": "",
            "team": "",
            "min": min_pa,
            "csv": "true",
        }
        resp = await self.get(url, params=params)
        df = pd.read_csv(io.StringIO(resp.text))
        return df.to_dict(orient="records")

    async def get_expected_stats_pitching(self, season: int = 2025, min_pa: int = 25) -> list[dict]:
        """xwOBA, xERA, Barrel%, Hard-Hit% allowed for pitchers."""
        url = f"{SAVANT}/leaderboard/expected_statistics"
        params = {
            "type": "pitcher",
            "year": season,
            "position": "",
            "team": "",
            "min": min_pa,
            "csv": "true",
        }
        resp = await self.get(url, params=params)
        df = pd.read_csv(io.StringIO(resp.text))
        return df.to_dict(orient="records")

    async def get_sprint_speed(self, season: int = 2025) -> list[dict]:
        url = f"{SAVANT}/leaderboard/sprint_speed"
        params = {"year": season, "team": "", "min": 10, "csv": "true"}
        resp = await self.get(url, params=params)
        df = pd.read_csv(io.StringIO(resp.text))
        return df.to_dict(orient="records")

    async def get_statcast_search(
        self,
        pitcher_id: int | None = None,
        batter_id: int | None = None,
        game_date_gt: str | None = None,
        game_date_lt: str | None = None,
        pitch_type: str | None = None,
    ) -> list[dict]:
        """Fine-grained Statcast search: individual pitches/ABs."""
        url = f"{SAVANT}/statcast_search/csv"
        params: dict = {
            "all": "true",
            "hfPT": pitch_type or "",
            "hfAB": "",
            "hfBBT": "",
            "hfPR": "",
            "hfZ": "",
            "stadium": "",
            "hfBBL": "",
            "hfNewZones": "",
            "hfPull": "",
            "hfC": "",
            "hfSit": "",
            "hfOuts": "",
            "opponent": "",
            "pitcher_throws": "",
            "batter_stands": "",
            "hfSA": "",
            "player_type": "pitcher" if pitcher_id else "batter",
            "hfInn": "",
            "hfTeam": "",
            "game_date_gt": game_date_gt or "",
            "game_date_lt": game_date_lt or "",
            "hfRO": "",
            "home_road": "",
            "type": "details",
            "csv": "true",
        }
        if pitcher_id:
            params["pitchers_lookup[]"] = pitcher_id
        if batter_id:
            params["batters_lookup[]"] = batter_id

        resp = await self.get(url, params=params)
        df = pd.read_csv(io.StringIO(resp.text))
        return df.to_dict(orient="records")

    async def get_pitch_arsenal(self, pitcher_id: int, season: int = 2025) -> list[dict]:
        """Pitch mix, velocity, spin rate, movement for a pitcher."""
        url = f"{SAVANT}/leaderboard/pitch-arsenal"
        params = {
            "type": "pitcher",
            "pitchType": "",
            "year": season,
            "team": "",
            "min": 1,
            "csv": "true",
        }
        # Filter client-side since API doesn't support player filter in CSV mode
        resp = await self.get(url, params=params)
        df = pd.read_csv(io.StringIO(resp.text))
        filtered = df[df["pitcher_id"] == pitcher_id] if "pitcher_id" in df.columns else df
        return filtered.to_dict(orient="records")

    async def get_outs_above_average(self, season: int = 2025) -> list[dict]:
        """Defensive OAA by outfielder/infielder."""
        url = f"{SAVANT}/leaderboard/outs_above_average"
        params = {"type": "Fielder", "year": season, "team": "", "min": 1, "csv": "true"}
        resp = await self.get(url, params=params)
        df = pd.read_csv(io.StringIO(resp.text))
        return df.to_dict(orient="records")

    async def get_exit_velocity_leaderboard(self, season: int = 2025) -> list[dict]:
        url = f"{SAVANT}/leaderboard/exit_velocity_barrels"
        params = {
            "type": "batter",
            "year": season,
            "team": "",
            "min": 10,
            "csv": "true",
        }
        resp = await self.get(url, params=params)
        df = pd.read_csv(io.StringIO(resp.text))
        return df.to_dict(orient="records")
