"""Celery tasks — all data collection and analysis jobs."""
from __future__ import annotations

import asyncio
import json
from datetime import date
from typing import Any

import structlog

from src.scheduler.celery_app import app

log = structlog.get_logger()


def run_async(coro: Any) -> Any:
    """Run async coroutine in a sync Celery task."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ─── MLB Official ──────────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.fetch_schedule", bind=True, max_retries=3)
def fetch_schedule(self: Any, game_date: str | None = None) -> dict:
    from src.collectors.mlb_official import ScheduleCollector

    async def _run() -> dict:
        d = date.fromisoformat(game_date) if game_date else date.today()
        async with ScheduleCollector() as col:
            games = await col.get_schedule(d)
        log.info("task_schedule_done", games=len(games), date=str(d))
        return {"games": len(games), "date": str(d)}

    try:
        return run_async(_run())
    except Exception as exc:
        log.error("task_schedule_failed", error=str(exc))
        raise self.retry(exc=exc, countdown=60)


@app.task(name="src.scheduler.tasks.fetch_probable_pitchers", bind=True, max_retries=3)
def fetch_probable_pitchers(self: Any, game_date: str | None = None) -> dict:
    from src.collectors.mlb_official import ProbablePitchersCollector

    async def _run() -> dict:
        d = date.fromisoformat(game_date) if game_date else date.today()
        async with ProbablePitchersCollector() as col:
            pitchers = await col.get_probable_pitchers(d)
        return {"pitchers": len(pitchers), "date": str(d)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


@app.task(name="src.scheduler.tasks.fetch_injuries", bind=True, max_retries=3)
def fetch_injuries(self: Any) -> dict:
    from src.collectors.mlb_official import InjuriesCollector

    async def _run() -> dict:
        async with InjuriesCollector() as col:
            injuries = await col.get_all_injuries()
        return {"injuries": len(injuries)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


@app.task(name="src.scheduler.tasks.fetch_transactions", bind=True, max_retries=3)
def fetch_transactions(self: Any, days_back: int = 3) -> dict:
    from src.collectors.mlb_official import TransactionsCollector

    async def _run() -> dict:
        async with TransactionsCollector() as col:
            txns = await col.get_recent_transactions(days_back)
        return {"transactions": len(txns)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


# ─── Advanced Stats ────────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.fetch_fangraphs_stats", bind=True, max_retries=3)
def fetch_fangraphs_stats(self: Any) -> dict:
    from src.collectors.advanced_stats import FanGraphsCollector

    async def _run() -> dict:
        async with FanGraphsCollector() as col:
            batting = await col.get_batting_leaderboard()
            pitching = await col.get_pitching_leaderboard()
        return {"batting": len(batting), "pitching": len(pitching)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=300)


@app.task(name="src.scheduler.tasks.fetch_savant_stats", bind=True, max_retries=3)
def fetch_savant_stats(self: Any) -> dict:
    from src.collectors.advanced_stats import BaseballSavantCollector

    async def _run() -> dict:
        async with BaseballSavantCollector() as col:
            batting = await col.get_expected_stats_batting()
            pitching = await col.get_expected_stats_pitching()
        return {"batting": len(batting), "pitching": len(pitching)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=300)


# ─── Lineups / News ────────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.fetch_rotowire_lineups", bind=True, max_retries=3)
def fetch_rotowire_lineups(self: Any) -> dict:
    from src.collectors.lineups_news import RotoWireCollector

    async def _run() -> dict:
        async with RotoWireCollector() as col:
            lineups = await col.get_lineups()
        return {"games": len(lineups)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


@app.task(name="src.scheduler.tasks.fetch_rotogrinders_lineups", bind=True, max_retries=3)
def fetch_rotogrinders_lineups(self: Any) -> dict:
    from src.collectors.lineups_news import RotoGrindersCollector

    async def _run() -> dict:
        async with RotoGrindersCollector() as col:
            lineups = await col.get_lineups()
        return {"games": len(lineups)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


@app.task(name="src.scheduler.tasks.fetch_player_news", bind=True, max_retries=3)
def fetch_player_news(self: Any) -> dict:
    from src.collectors.lineups_news import RotoworldCollector, CBSSportsCollector

    async def _run() -> dict:
        total = 0
        async with RotoworldCollector() as col:
            news = await col.get_player_news(50)
            total += len(news)
        async with CBSSportsCollector() as col:
            news = await col.get_player_news(50)
            total += len(news)
        return {"news_items": total}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


# ─── Weather ──────────────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.fetch_weather", bind=True, max_retries=3)
def fetch_weather(self: Any) -> dict:
    from src.collectors.weather import RotoGrindersWeatherCollector, BallparkPalCollector

    async def _run() -> dict:
        total = 0
        async with RotoGrindersWeatherCollector() as col:
            weather = await col.get_weather()
            total += len(weather)
        async with BallparkPalCollector() as col:
            parks = await col.get_park_factors()
            total += len(parks)
        return {"weather_records": total}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=180)


# ─── Predictions ──────────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.fetch_predictions", bind=True, max_retries=3)
def fetch_predictions(self: Any) -> dict:
    from src.collectors.predictions import (
        TeamRankingsCollector, DimersCollector,
        CoversCollector, PickswiseCollector,
    )

    async def _run() -> dict:
        total = 0
        async with TeamRankingsCollector() as col:
            picks = await col.get_picks()
            total += len(picks)
        async with DimersCollector() as col:
            preds = await col.get_predictions()
            total += len(preds)
        async with CoversCollector() as col:
            picks = await col.get_picks()
            total += len(picks)
        return {"predictions": total}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=300)


# ─── Full Analysis ────────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.run_pre_game_analysis", bind=True, max_retries=2)
def run_pre_game_analysis(self: Any, game_date: str | None = None) -> dict:
    """Run full matchup analysis for today's games and cache results."""
    from src.collectors.mlb_official import ScheduleCollector
    from src.analysis import MatchupAnalyzer, ReportGenerator

    async def _run() -> dict:
        d = date.fromisoformat(game_date) if game_date else date.today()
        async with ScheduleCollector() as col:
            games = await col.get_schedule(d)

        analyzer = MatchupAnalyzer()
        reporter = ReportGenerator()
        reports = []
        for game in games:
            verdict = analyzer.analyze(game)
            report = reporter.generate_dict(verdict)
            reports.append(report)
            log.info("pre_game_analysis_done", game_pk=game.get("game_pk"), summary=verdict.summary)

        return {"games_analyzed": len(reports)}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


# ─── BetBoom ──────────────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.fetch_betboom_odds", bind=True, max_retries=2)
def fetch_betboom_odds(self: Any) -> dict:
    """Refresh BetBoom MLB odds via user's Chrome browser."""
    from src.collectors.betboom import BetBoomCollector

    async def _run() -> dict:
        col = BetBoomCollector()
        games = await col.collect()
        markets_total = sum(len(g.markets) for g in games)
        log.info("betboom_odds_refreshed", games=len(games), markets=markets_total)
        return {"games": len(games), "markets": markets_total}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)


# ─── Twitter / X.com ──────────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.fetch_twitter_news", bind=True, max_retries=2)
def fetch_twitter_news(self: Any) -> dict:
    """Fetch latest MLB news from X.com via user's Chrome."""
    from src.collectors.twitter import TwitterCollector

    async def _run() -> dict:
        col = TwitterCollector()
        tweets = await col.collect()
        injury_count = sum(1 for t in tweets if "injury" in (t.tags if hasattr(t, "tags") else []))
        log.info("twitter_news_refreshed", tweets=len(tweets), injuries=injury_count)
        return {"tweets": len(tweets), "injury_items": injury_count}

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=60)


# ─── Full Betting Pipeline ────────────────────────────────────────────────────

@app.task(name="src.scheduler.tasks.run_betting_pipeline", bind=True, max_retries=2)
def run_betting_pipeline(self: Any, game_date: str | None = None) -> dict:
    """Run AI betting pipeline — BetBoom + all sources → value bets."""
    from src.analysis.betting.betting_pipeline import BettingPipeline

    async def _run() -> dict:
        d = date.fromisoformat(game_date) if game_date else date.today()
        pipeline = BettingPipeline()
        card = await pipeline.run_daily(d)
        top_bets = card.top_bets(10)
        log.info(
            "betting_pipeline_complete",
            date=str(d),
            games=card.total_games,
            value_bets=len(top_bets),
        )
        return {
            "date": str(d),
            "total_games": card.total_games,
            "value_bets_found": len(top_bets),
            "summary": card.to_summary_text()[:500],
        }

    try:
        return run_async(_run())
    except Exception as exc:
        raise self.retry(exc=exc, countdown=120)
