"""
Full Betting Pipeline — orchestrates everything for one analysis run.

Flow:
  1. Fetch today's MLB schedule
  2. For each game: collect all data sources in parallel
  3. Fetch BetBoom markets for the game
  4. Fetch X.com news for both teams
  5. Run AIPredictor to get probabilities
  6. Run ValueBetEngine to find best bet
  7. Generate final report with recommendation
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date
from typing import Any

import structlog

from src.analysis.betting.ai_predictor import AIPredictor, GamePrediction
from src.analysis.betting.value_bet_engine import ValueBetEngine, GameBettingReport
from src.analysis.matchup_analyzer import MatchupAnalyzer
from src.analysis.report_generator import ReportGenerator

log = structlog.get_logger()


@dataclass
class FinalBettingCard:
    """Complete betting card for one day."""
    analysis_date: str
    total_games: int
    games_analyzed: int
    bet_recommendations: list[GameBettingReport]
    pass_games: list[str]   # game summaries where we pass
    watch_games: list[str]  # games to monitor closer

    def top_bets(self, n: int = 5) -> list[GameBettingReport]:
        bets = [g for g in self.bet_recommendations if g.recommendation == "BET"]
        bets.sort(key=lambda g: g.best_bet.expected_value if g.best_bet else 0, reverse=True)
        return bets[:n]

    def to_summary_text(self) -> str:
        lines = [
            "=" * 70,
            f"  MLB BETTING CARD — {self.analysis_date}",
            f"  Games: {self.total_games} total | {self.games_analyzed} analyzed",
            "=" * 70,
        ]
        top = self.top_bets()
        if top:
            lines.append(f"\n🎯 TOP {len(top)} VALUE BETS:")
            for i, g in enumerate(top, 1):
                b = g.best_bet
                lines.append(
                    f"  {i}. {g.away_team} @ {g.home_team}"
                )
                if b:
                    lines.append(
                        f"     ★ {b.bet_label} @ {b.odds} "
                        f"[{b.market_name}]"
                    )
                    lines.append(
                        f"     EV: {b.expected_value:+.2%} | Edge: {b.edge:+.1%} | "
                        f"Conf: {b.confidence.upper()}"
                    )
                    lines.append(f"     Our prob: {b.our_probability:.1%} vs Implied: {b.implied_probability:.1%}")
                    for reason in b.reasoning[:2]:
                        lines.append(f"     → {reason}")
                if g.red_flags:
                    for rf in g.red_flags[:2]:
                        lines.append(f"     ⚠ {rf}")
                lines.append("")
        else:
            lines.append("\n  No value bets found today — PASS all games.")

        watch = [g for g in self.bet_recommendations if g.recommendation == "WATCH"]
        if watch:
            lines.append(f"\n👀 WATCH ({len(watch)} games — monitor for late news):")
            for g in watch[:3]:
                b = g.best_bet
                lines.append(
                    f"  • {g.away_team} @ {g.home_team}" +
                    (f" | Potential: {b.bet_label} @ {b.odds} (EV={b.expected_value:+.2%})" if b else "")
                )
        lines.append("\n" + "=" * 70)
        return "\n".join(lines)


class BettingPipeline:
    """
    Main orchestrator: runs the full data → prediction → value bet pipeline.
    """

    def __init__(self) -> None:
        self.ai = AIPredictor()
        self.value_engine = ValueBetEngine()
        self.matchup_analyzer = MatchupAnalyzer()
        self.reporter = ReportGenerator()

    async def run_daily(self, game_date: date | None = None) -> FinalBettingCard:
        """Run full analysis and betting recommendations for all games today."""
        from src.collectors.mlb_official import ScheduleCollector
        from src.collectors.betboom import BetBoomCollector
        from src.collectors.twitter import TwitterCollector

        d = game_date or date.today()
        log.info("betting_pipeline_start", date=str(d))

        # Fetch schedule
        async with ScheduleCollector() as col:
            games = await col.get_schedule(d)

        if not games:
            return FinalBettingCard(
                analysis_date=str(d),
                total_games=0, games_analyzed=0,
                bet_recommendations=[], pass_games=[], watch_games=[],
            )

        # Fetch BetBoom and Twitter in parallel (they use Chrome)
        bb_collector = BetBoomCollector()
        tw_collector = TwitterCollector()

        bb_games, twitter_news = await asyncio.gather(
            bb_collector.collect(),
            tw_collector.collect(),
            return_exceptions=True,
        )
        if isinstance(bb_games, Exception):
            log.warning("betboom_fetch_failed", error=str(bb_games))
            bb_games = []
        if isinstance(twitter_news, Exception):
            log.warning("twitter_fetch_failed", error=str(twitter_news))
            twitter_news = []

        # Index BetBoom games by team name for matching
        bb_index = self._index_betboom(bb_games)
        twitter_by_team = self._index_twitter(twitter_news)

        # Analyze each game
        reports: list[GameBettingReport] = []
        pass_games: list[str] = []
        watch_games: list[str] = []

        for game in games:
            try:
                report = await self._analyze_single_game(
                    game, bb_index, twitter_by_team, twitter_news
                )
                reports.append(report)
                if report.recommendation == "PASS":
                    pass_games.append(f"{game.get('away_team_name')} @ {game.get('home_team_name')}")
                elif report.recommendation == "WATCH":
                    watch_games.append(report.summary)
            except Exception as e:
                log.warning("game_analysis_failed", game=game.get("game_pk"), error=str(e))

        card = FinalBettingCard(
            analysis_date=str(d),
            total_games=len(games),
            games_analyzed=len(reports),
            bet_recommendations=reports,
            pass_games=pass_games,
            watch_games=watch_games,
        )
        log.info("betting_pipeline_done", bets=len(card.top_bets()), date=str(d))
        return card

    async def _analyze_single_game(
        self,
        game: dict,
        bb_index: dict,
        twitter_by_team: dict,
        all_twitter: list,
    ) -> GameBettingReport:
        from src.collectors.mlb_official import ProbablePitchersCollector, LineupsCollector, InjuriesCollector
        from src.collectors.predictions import TeamRankingsCollector, DimersCollector
        from src.collectors.weather import RotoGrindersWeatherCollector

        home_name = game.get("home_team_name", "")
        away_name = game.get("away_team_name", "")
        home_id = game.get("home_team_id")
        away_id = game.get("away_team_id")
        game_pk = game.get("game_pk")

        # Collect supporting data in parallel (HTTP-only, no Chrome)
        results = await asyncio.gather(
            self._safe(self._get_pitcher_stats, game.get("home_probable_pitcher")),
            self._safe(self._get_pitcher_stats, game.get("away_probable_pitcher")),
            self._safe(self._get_weather, home_name),
            self._safe(self._get_external_preds),
            return_exceptions=False,
        )
        home_sp_stats, away_sp_stats, weather_data, ext_preds = results

        # Match BetBoom game
        bb_game = self._find_bb_game(bb_index, home_name, away_name)

        # Twitter news for these teams
        team_news = (
            twitter_by_team.get(home_name, []) +
            twitter_by_team.get(away_name, [])
        )
        news_dicts = [n if isinstance(n, dict) else vars(n) for n in team_news]

        # Run matchup analysis
        matchup = self.matchup_analyzer.analyze(
            game,
            home_pitcher_stats=home_sp_stats,
            away_pitcher_stats=away_sp_stats,
            weather_data=weather_data,
            predictions=ext_preds,
            injuries=[],
        )

        # Run AI prediction
        prediction = self.ai.predict(
            game=game,
            home_pitcher=home_sp_stats,
            away_pitcher=away_sp_stats,
            weather=weather_data,
            external_predictions=ext_preds,
            twitter_news=news_dicts,
            matchup_verdict=matchup,
        )

        # Find value bets in BetBoom markets
        if bb_game:
            report = self.value_engine.analyze_game(
                bb_game=bb_game,
                predictions=prediction.to_dict(),
                analysis_verdict=matchup,
                news_flags=[n.get("text", "")[:60] for n in news_dicts
                            if "injury" in n.get("tags", []) or "scratch" in n.get("text", "").lower()],
            )
        else:
            # No BetBoom data — create minimal report from prediction
            from src.collectors.betboom.betboom_collector import BetBoomGame
            dummy_game = BetBoomGame(
                game_id=str(game_pk),
                home_team=home_name,
                away_team=away_name,
                game_time=game.get("game_date", ""),
                markets=[],
            )
            report = self.value_engine.analyze_game(
                bb_game=dummy_game,
                predictions=prediction.to_dict(),
                analysis_verdict=matchup,
            )
            report.recommendation = "WATCH"
            report.summary = f"{away_name} @ {home_name} — no BetBoom data, monitor manually"

        return report

    async def run_single_game(self, game_pk: int) -> GameBettingReport:
        """Run full analysis for a single game by PK."""
        from src.collectors.mlb_official import ScheduleCollector
        async with ScheduleCollector() as col:
            game = await col.get_game_detail(game_pk)
        return await self._analyze_single_game(game, {}, {}, [])

    # ── Helpers ───────────────────────────────────────────────────────────

    @staticmethod
    async def _safe(fn: Any, *args: Any) -> Any:
        try:
            if asyncio.iscoroutinefunction(fn):
                return await fn(*args)
            return fn(*args)
        except Exception as e:
            log.debug("pipeline_safe_call_failed", fn=fn.__name__ if hasattr(fn, '__name__') else str(fn), error=str(e))
            return None

    @staticmethod
    async def _get_pitcher_stats(pitcher: dict | None) -> dict | None:
        if not pitcher:
            return None
        from src.collectors.mlb_official import ProbablePitchersCollector
        player_id = pitcher.get("id") if isinstance(pitcher, dict) else None
        if not player_id:
            return pitcher
        async with ProbablePitchersCollector() as col:
            return await col.get_pitcher_stats(player_id)

    @staticmethod
    async def _get_weather(venue_name: str) -> dict | None:
        from src.collectors.weather import RotoGrindersWeatherCollector
        from src.analysis.weather_analyzer import WeatherAnalyzer
        try:
            async with RotoGrindersWeatherCollector() as col:
                all_weather = await col.get_weather()
            for w in all_weather:
                if any(t.lower() in venue_name.lower() or venue_name.lower() in t.lower()
                       for t in [w.get("home_team", ""), w.get("away_team", "")]):
                    analyzer = WeatherAnalyzer()
                    impact = analyzer.analyze(w, venue_name)
                    return {
                        "temperature_f": impact.temperature_f,
                        "wind_speed_mph": impact.wind_speed_mph,
                        "wind_direction": impact.wind_direction,
                        "precipitation_pct": impact.precipitation_pct,
                        "rain_delay_risk": impact.rain_delay_risk,
                        "wind_impact": impact.wind_impact,
                        "total_run_factor": impact.total_run_factor,
                        "hr_factor": impact.hr_factor,
                        "roof_closed": impact.roof_closed,
                        "is_dome": impact.is_dome,
                        "notes": impact.notes,
                    }
        except Exception as e:
            log.debug("weather_fetch_failed", error=str(e))
        return None

    @staticmethod
    async def _get_external_preds() -> list[dict]:
        from src.collectors.predictions import TeamRankingsCollector, DimersCollector
        preds: list[dict] = []
        try:
            async with TeamRankingsCollector() as col:
                wp = await col.get_win_probability()
                preds.extend(wp)
        except Exception:
            pass
        try:
            async with DimersCollector() as col:
                dp = await col.get_predictions()
                preds.extend(dp)
        except Exception:
            pass
        return preds

    @staticmethod
    def _index_betboom(bb_games: list) -> dict:
        idx: dict = {}
        for g in bb_games:
            home = getattr(g, "home_team", "") or ""
            away = getattr(g, "away_team", "") or ""
            key = f"{away.lower()[:6]}_{home.lower()[:6]}"
            idx[key] = g
        return idx

    @staticmethod
    def _find_bb_game(bb_index: dict, home: str, away: str) -> Any:
        key = f"{away.lower()[:6]}_{home.lower()[:6]}"
        if key in bb_index:
            return bb_index[key]
        # Fuzzy match on first 4 chars
        for k, g in bb_index.items():
            if home.lower()[:4] in k or away.lower()[:4] in k:
                return g
        return None

    @staticmethod
    def _index_twitter(news: list) -> dict[str, list]:
        idx: dict[str, list] = {}
        for item in news:
            text = getattr(item, "text", "") or item.get("text", "") if isinstance(item, dict) else ""
            for team_name in [
                "Yankees", "Red Sox", "Dodgers", "Astros", "Braves", "Cubs",
                "Giants", "Mets", "Phillies", "Blue Jays", "Twins", "Rays",
                "Mariners", "Padres", "Guardians", "Orioles", "Diamondbacks",
                "Rangers", "White Sox", "Rockies", "Reds", "Pirates",
                "Brewers", "Royals", "Tigers", "Angels", "Athletics",
                "Marlins", "Nationals", "Cardinals",
            ]:
                if team_name.lower() in text.lower():
                    if team_name not in idx:
                        idx[team_name] = []
                    idx[team_name].append(item)
        return idx
