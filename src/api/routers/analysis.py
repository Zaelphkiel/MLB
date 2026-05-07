"""Analysis router — matchup reports, weather, predictions aggregation."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from src.collectors.mlb_official import ScheduleCollector
from src.collectors.weather import RotoGrindersWeatherCollector, BallparkPalCollector, WeatherGovCollector
from src.collectors.predictions import TeamRankingsCollector, DimersCollector, CoversCollector
from src.analysis import MatchupAnalyzer, ReportGenerator

router = APIRouter()

analyzer = MatchupAnalyzer()
reporter = ReportGenerator()


@router.get("/matchup/{game_pk}")
async def get_matchup_analysis(game_pk: int) -> dict:
    """Full matchup analysis for a specific game."""
    async with ScheduleCollector() as col:
        game = await col.get_game_detail(game_pk)
    verdict = analyzer.analyze(game)
    return reporter.generate_dict(verdict)


@router.get("/matchup/{game_pk}/report")
async def get_matchup_report(game_pk: int) -> dict:
    """Full text matchup report for a specific game."""
    async with ScheduleCollector() as col:
        game = await col.get_game_detail(game_pk)
    verdict = analyzer.analyze(game)
    return {
        "game_pk": game_pk,
        "report": reporter.generate_text(verdict),
        "data": reporter.generate_dict(verdict),
    }


@router.get("/daily")
async def get_daily_analysis(game_date: date = Query(default=None)) -> list[dict]:
    """Analysis for all games on a given date."""
    d = game_date or date.today()
    async with ScheduleCollector() as col:
        games = await col.get_schedule(d)
    results = []
    for game in games:
        verdict = analyzer.analyze(game)
        results.append(reporter.generate_dict(verdict))
    return results


@router.get("/weather/today")
async def get_weather_today() -> dict:
    """Weather data for all today's games from multiple sources."""
    rg_weather, bp_weather = [], []
    async with RotoGrindersWeatherCollector() as col:
        rg_weather = await col.get_weather()
    async with BallparkPalCollector() as col:
        bp_weather = await col.get_park_factors()
    return {
        "rotogrinders": rg_weather,
        "ballparkpal": bp_weather,
    }


@router.get("/weather/stadium/{stadium_name}")
async def get_stadium_weather(stadium_name: str) -> dict | None:
    """NWS forecast for a specific stadium."""
    async with WeatherGovCollector() as col:
        return await col.get_stadium_forecast(stadium_name)


@router.get("/predictions/today")
async def get_predictions_today() -> dict:
    """Aggregated model predictions from all sources."""
    teamrankings, dimers, covers = [], [], []
    async with TeamRankingsCollector() as col:
        teamrankings = await col.get_win_probability()
    async with DimersCollector() as col:
        dimers = await col.get_predictions()
    async with CoversCollector() as col:
        covers_data = await col.get_matchups()
        covers = covers_data
    return {
        "teamrankings": teamrankings,
        "dimers": dimers,
        "covers": covers,
    }


@router.get("/checklist/{game_pk}")
async def get_pregame_checklist(game_pk: int) -> dict:
    """10-point pre-game checklist status for a game."""
    async with ScheduleCollector() as col:
        game = await col.get_game_detail(game_pk)
    verdict = analyzer.analyze(game)
    return {
        "game_pk": game_pk,
        "checklist": verdict.checklist,
        "red_flags": verdict.red_flags,
        "key_factors": verdict.key_factors,
    }
