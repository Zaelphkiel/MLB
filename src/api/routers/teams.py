"""Teams router — injuries, transactions, depth charts."""
from __future__ import annotations

from fastapi import APIRouter, Query

from src.collectors.mlb_official import InjuriesCollector, TransactionsCollector
from src.collectors.advanced_stats import RosterResourceCollector, FanGraphsCollector

router = APIRouter()


@router.get("/injuries")
async def get_all_injuries() -> list[dict]:
    """All active injuries across MLB (multi-source)."""
    async with InjuriesCollector() as mlb_col:
        mlb_injuries = await mlb_col.get_all_injuries()
    async with RosterResourceCollector() as rr_col:
        rr_injuries = await rr_col.get_injury_report()
    return mlb_injuries + rr_injuries


@router.get("/{team_id}/injuries")
async def get_team_injuries(team_id: int) -> list[dict]:
    async with InjuriesCollector() as col:
        return await col.get_team_injuries(team_id)


@router.get("/{team_id}/transactions")
async def get_team_transactions(
    team_id: int,
    days_back: int = Query(default=7, ge=1, le=30),
) -> list[dict]:
    async with TransactionsCollector() as col:
        return await col.get_team_transactions(team_id)


@router.get("/{team_abbr}/depth-chart")
async def get_depth_chart(team_abbr: str) -> dict:
    async with RosterResourceCollector() as col:
        return await col.get_team_depth_chart(team_abbr.upper())


@router.get("/stats/batting")
async def get_team_batting(season: int = Query(default=2025)) -> list[dict]:
    async with FanGraphsCollector() as col:
        return await col.get_team_batting(season)


@router.get("/stats/pitching")
async def get_team_pitching(season: int = Query(default=2025)) -> list[dict]:
    async with FanGraphsCollector() as col:
        return await col.get_team_pitching(season)
