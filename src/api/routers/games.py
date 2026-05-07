"""Games router — schedule, live scores, game detail."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from src.collectors.mlb_official import ScheduleCollector, ProbablePitchersCollector, LineupsCollector

router = APIRouter()


@router.get("/schedule")
async def get_schedule(game_date: date = Query(default=None)) -> list[dict]:
    """Today's (or specified date) MLB schedule."""
    d = game_date or date.today()
    async with ScheduleCollector() as col:
        return await col.get_schedule(d)


@router.get("/{game_pk}")
async def get_game(game_pk: int) -> dict:
    """Live game feed with box score and play-by-play."""
    async with ScheduleCollector() as col:
        return await col.get_game_detail(game_pk)


@router.get("/{game_pk}/lineups")
async def get_game_lineups(game_pk: int) -> dict:
    """Confirmed lineup and boxscore for a game."""
    async with LineupsCollector() as col:
        return await col.get_game_boxscore(game_pk)


@router.get("/probable-pitchers")
async def get_probable_pitchers(game_date: date = Query(default=None)) -> list[dict]:
    """Probable starters for today or specified date."""
    d = game_date or date.today()
    async with ProbablePitchersCollector() as col:
        return await col.get_probable_pitchers(d)
