"""Players router — stats, Statcast, splits, news."""
from __future__ import annotations

from fastapi import APIRouter, Query

from src.collectors.mlb_official import LineupsCollector, ProbablePitchersCollector
from src.collectors.advanced_stats import BaseballSavantCollector, FanGraphsCollector
from src.collectors.lineups_news import RotoworldCollector, CBSSportsCollector

router = APIRouter()


@router.get("/news")
async def get_player_news(limit: int = Query(default=50, ge=1, le=200)) -> list[dict]:
    """Latest MLB player news from Rotoworld + CBS."""
    rotoworld_news, cbs_news = [], []
    async with RotoworldCollector() as col:
        rotoworld_news = await col.get_player_news(limit // 2)
    async with CBSSportsCollector() as col:
        cbs_news = await col.get_player_news(limit // 2)
    combined = rotoworld_news + cbs_news
    return combined[:limit]


@router.get("/news/injuries")
async def get_injury_news() -> list[dict]:
    async with RotoworldCollector() as col:
        return await col.get_injury_news()


@router.get("/{player_id}/stats")
async def get_player_stats(
    player_id: int,
    season: int = Query(default=2025),
) -> dict:
    async with LineupsCollector() as col:
        return await col.get_player_stats(player_id, season)


@router.get("/{player_id}/pitcher-gamelog")
async def get_pitcher_gamelog(
    player_id: int,
    season: int = Query(default=2025),
) -> list[dict]:
    async with ProbablePitchersCollector() as col:
        return await col.get_pitcher_game_log(player_id, season)


@router.get("/{player_id}/statcast")
async def get_statcast(
    player_id: int,
    game_date_gt: str = Query(default=None),
    game_date_lt: str = Query(default=None),
) -> list[dict]:
    async with BaseballSavantCollector() as col:
        return await col.get_statcast_search(
            pitcher_id=player_id,
            game_date_gt=game_date_gt,
            game_date_lt=game_date_lt,
        )


@router.get("/{player_id}/pitch-arsenal")
async def get_pitch_arsenal(
    player_id: int,
    season: int = Query(default=2025),
) -> list[dict]:
    async with BaseballSavantCollector() as col:
        return await col.get_pitch_arsenal(player_id, season)


@router.get("/leaderboard/batting")
async def batting_leaderboard(
    season: int = Query(default=2025),
    min_pa: int = Query(default=50),
) -> list[dict]:
    async with FanGraphsCollector() as col:
        return await col.get_batting_leaderboard(season=season, min_pa=min_pa)


@router.get("/leaderboard/pitching")
async def pitching_leaderboard(
    season: int = Query(default=2025),
    min_ip: int = Query(default=10),
) -> list[dict]:
    async with FanGraphsCollector() as col:
        return await col.get_pitching_leaderboard(season=season, min_ip=min_ip)


@router.get("/leaderboard/statcast-batting")
async def statcast_batting_leaderboard(season: int = Query(default=2025)) -> list[dict]:
    async with BaseballSavantCollector() as col:
        return await col.get_expected_stats_batting(season=season)


@router.get("/leaderboard/statcast-pitching")
async def statcast_pitching_leaderboard(season: int = Query(default=2025)) -> list[dict]:
    async with BaseballSavantCollector() as col:
        return await col.get_expected_stats_pitching(season=season)
