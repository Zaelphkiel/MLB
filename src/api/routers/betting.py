"""Betting router — BetBoom markets, AI predictions, value bets."""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

router = APIRouter()


@router.get("/daily")
async def get_daily_betting_card(game_date: date = Query(default=None)) -> dict:
    """
    Full daily betting card:
    - BetBoom markets for all MLB games
    - AI predictions (all data sources)
    - Value bets ranked by EV
    - Best bet per game
    """
    from src.analysis.betting.betting_pipeline import BettingPipeline
    pipeline = BettingPipeline()
    card = await pipeline.run_daily(game_date)
    return {
        "analysis_date": card.analysis_date,
        "total_games": card.total_games,
        "games_analyzed": card.games_analyzed,
        "top_bets": [
            _bet_report_to_dict(g) for g in card.top_bets(10)
        ],
        "watch_games": card.watch_games,
        "pass_games": card.pass_games,
        "summary": card.to_summary_text(),
    }


@router.get("/daily/text")
async def get_daily_betting_card_text(game_date: date = Query(default=None)) -> dict:
    """Plain-text betting card for easy reading."""
    from src.analysis.betting.betting_pipeline import BettingPipeline
    pipeline = BettingPipeline()
    card = await pipeline.run_daily(game_date)
    return {"text": card.to_summary_text()}


@router.get("/game/{game_pk}")
async def get_game_betting(game_pk: int) -> dict:
    """Full betting analysis for a single game."""
    from src.analysis.betting.betting_pipeline import BettingPipeline
    pipeline = BettingPipeline()
    report = await pipeline.run_single_game(game_pk)
    return _bet_report_to_dict(report)


@router.get("/betboom/markets")
async def get_betboom_markets() -> list[dict]:
    """All current BetBoom MLB markets and odds (live)."""
    from src.collectors.betboom import BetBoomCollector
    col = BetBoomCollector()
    games = await col.collect()
    return col.to_dict_list(games)


@router.get("/predict/{game_pk}")
async def predict_game(game_pk: int) -> dict:
    """AI prediction for a specific game (probabilities + reasoning)."""
    from src.collectors.mlb_official import ScheduleCollector
    from src.analysis.betting.ai_predictor import AIPredictor
    async with ScheduleCollector() as col:
        game = await col.get_game_detail(game_pk)
    predictor = AIPredictor()
    prediction = predictor.predict(game)
    return prediction.to_dict()


@router.get("/news/mlb")
async def get_twitter_mlb_news(
    teams: str = Query(default=None, description="Comma-separated team names"),
) -> list[dict]:
    """Latest MLB news from X.com (Twitter) via your Chrome browser."""
    from src.collectors.twitter import TwitterCollector
    col = TwitterCollector()
    team_list = [t.strip() for t in teams.split(",")] if teams else None
    tweets = await col.collect(teams=team_list)
    return col.to_dict_list(tweets)


@router.get("/news/team/{team_name}")
async def get_team_twitter_news(team_name: str) -> list[dict]:
    from src.collectors.twitter import TwitterCollector
    col = TwitterCollector()
    tweets = await col.search_team_news(team_name)
    return col.to_dict_list(tweets)


@router.get("/news/player/{player_name}")
async def get_player_twitter_news(player_name: str) -> list[dict]:
    from src.collectors.twitter import TwitterCollector
    col = TwitterCollector()
    tweets = await col.search_player_news(player_name)
    return col.to_dict_list(tweets)


def _bet_report_to_dict(report: Any) -> dict:
    best = report.best_bet
    return {
        "game_id": report.game_id,
        "away_team": report.away_team,
        "home_team": report.home_team,
        "game_time": report.game_time,
        "betboom_url": report.betboom_url,
        "recommendation": report.recommendation,
        "summary": report.summary,
        "red_flags": report.red_flags,
        "best_bet": {
            "market_name": best.market_name,
            "market_category": best.market_category,
            "bet_label": best.bet_label,
            "odds": best.odds,
            "line": best.line,
            "our_probability": best.our_probability,
            "implied_probability": best.implied_probability,
            "edge": best.edge,
            "expected_value": best.expected_value,
            "confidence": best.confidence,
            "reasoning": best.reasoning,
        } if best else None,
        "all_value_bets": [
            {
                "market": v.market_name,
                "category": v.market_category,
                "label": v.bet_label,
                "odds": v.odds,
                "line": v.line,
                "our_prob": v.our_probability,
                "implied_prob": v.implied_probability,
                "edge": v.edge,
                "ev": v.expected_value,
                "confidence": v.confidence,
            }
            for v in report.value_bets[:8]
        ],
    }


# needed for type hint in _bet_report_to_dict
from typing import Any
