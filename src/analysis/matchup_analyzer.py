"""Full matchup analysis — aggregates all data sources into a structured verdict."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.analysis.pitcher_analyzer import PitcherAnalyzer, PitcherProfile
from src.analysis.batter_analyzer import BatterAnalyzer, BatterProfile
from src.analysis.bullpen_analyzer import BullpenAnalyzer, BullpenReport
from src.analysis.weather_analyzer import WeatherAnalyzer, WeatherImpact


@dataclass
class MatchupVerdict:
    game_pk: int
    game_date: str
    away_team: str
    home_team: str

    # Pitcher matchup
    home_starter: PitcherProfile | None = None
    away_starter: PitcherProfile | None = None
    pitching_edge: str = "even"  # home / away / even

    # Lineup matchup
    home_lineup: list[BatterProfile] = field(default_factory=list)
    away_lineup: list[BatterProfile] = field(default_factory=list)
    batting_edge: str = "even"

    # Bullpen
    home_bullpen: BullpenReport | None = None
    away_bullpen: BullpenReport | None = None

    # Weather
    weather: WeatherImpact | None = None

    # External predictions
    model_predictions: list[dict] = field(default_factory=list)

    # Derived
    total_projection: float | None = None
    home_win_probability: float | None = None
    checklist: dict = field(default_factory=dict)  # from document's 10-point checklist
    key_factors: list[str] = field(default_factory=list)
    red_flags: list[str] = field(default_factory=list)

    # Overall recommendation summary
    summary: str = ""


class MatchupAnalyzer:
    """Combines all analysis components into a single matchup verdict."""

    def __init__(self) -> None:
        self.pitcher_analyzer = PitcherAnalyzer()
        self.batter_analyzer = BatterAnalyzer()
        self.bullpen_analyzer = BullpenAnalyzer()
        self.weather_analyzer = WeatherAnalyzer()

    def analyze(
        self,
        game: dict,
        home_pitcher_stats: dict | None = None,
        away_pitcher_stats: dict | None = None,
        home_lineup_stats: list[dict] | None = None,
        away_lineup_stats: list[dict] | None = None,
        home_bullpen_data: list[dict] | None = None,
        away_bullpen_data: list[dict] | None = None,
        weather_data: dict | None = None,
        predictions: list[dict] | None = None,
        injuries: list[dict] | None = None,
    ) -> MatchupVerdict:
        verdict = MatchupVerdict(
            game_pk=game.get("game_pk", 0),
            game_date=game.get("game_date", ""),
            away_team=game.get("away_team_name", game.get("away_team", "")),
            home_team=game.get("home_team_name", game.get("home_team", "")),
        )

        # Analyze starters
        if home_pitcher_stats:
            verdict.home_starter = self.pitcher_analyzer.analyze(
                home_pitcher_stats,
                home_pitcher_stats.get("game_log"),
            )
        if away_pitcher_stats:
            verdict.away_starter = self.pitcher_analyzer.analyze(
                away_pitcher_stats,
                away_pitcher_stats.get("game_log"),
            )
        verdict.pitching_edge = self._compare_pitchers(
            verdict.home_starter, verdict.away_starter
        )

        # Analyze lineups
        if home_lineup_stats:
            verdict.home_lineup = [
                self.batter_analyzer.analyze(s) for s in home_lineup_stats
            ]
        if away_lineup_stats:
            verdict.away_lineup = [
                self.batter_analyzer.analyze(s) for s in away_lineup_stats
            ]
        verdict.batting_edge = self._compare_lineups(
            verdict.home_lineup, verdict.away_lineup, verdict
        )

        # Analyze bullpens
        if home_bullpen_data:
            verdict.home_bullpen = self.bullpen_analyzer.analyze(
                game.get("home_team_id", 0), verdict.home_team, home_bullpen_data
            )
        if away_bullpen_data:
            verdict.away_bullpen = self.bullpen_analyzer.analyze(
                game.get("away_team_id", 0), verdict.away_team, away_bullpen_data
            )

        # Analyze weather
        if weather_data:
            venue = game.get("venue_name", "")
            verdict.weather = self.weather_analyzer.analyze(weather_data, venue)

        # Store predictions
        verdict.model_predictions = predictions or []

        # Compute total projection
        verdict.total_projection = self._project_total(verdict)
        verdict.home_win_probability = self._estimate_win_probability(verdict)

        # Build checklist
        verdict.checklist = self._build_checklist(verdict, injuries or [])

        # Aggregate key factors and red flags
        self._collect_factors(verdict, injuries or [])

        # Write summary
        verdict.summary = self._write_summary(verdict)

        return verdict

    def _compare_pitchers(
        self, home: PitcherProfile | None, away: PitcherProfile | None
    ) -> str:
        if not home and not away:
            return "even"
        if not home:
            return "away"
        if not away:
            return "home"
        tier_order = ["elite", "good", "average", "below_average", "bad", "unknown"]
        h_tier = tier_order.index(home.quality_tier)
        a_tier = tier_order.index(away.quality_tier)
        if h_tier < a_tier - 1:
            return "home"
        if a_tier < h_tier - 1:
            return "away"
        return "even"

    def _compare_lineups(
        self,
        home: list[BatterProfile],
        away: list[BatterProfile],
        verdict: MatchupVerdict,
    ) -> str:
        def avg_wrc(lineup: list[BatterProfile]) -> float:
            vals = [b.wrc_plus for b in lineup if b.wrc_plus]
            return sum(vals) / len(vals) if vals else 100.0

        h_wrc = avg_wrc(home)
        a_wrc = avg_wrc(away)
        if h_wrc > a_wrc + 10:
            return "home"
        if a_wrc > h_wrc + 10:
            return "away"
        return "even"

    def _project_total(self, v: MatchupVerdict) -> float | None:
        """Very rough total projection based on pitcher quality and weather."""
        base = 8.5  # MLB average

        # Adjust for pitcher quality
        if v.home_starter:
            tier = v.home_starter.quality_tier
            adjustments = {"elite": -1.2, "good": -0.6, "average": 0, "below_average": 0.5, "bad": 1.0}
            base += adjustments.get(tier, 0)
        if v.away_starter:
            tier = v.away_starter.quality_tier
            adjustments = {"elite": -1.2, "good": -0.6, "average": 0, "below_average": 0.5, "bad": 1.0}
            base += adjustments.get(tier, 0)

        # Weather
        if v.weather and not v.weather.roof_closed:
            base *= v.weather.total_run_factor

        return round(base, 1)

    def _estimate_win_probability(self, v: MatchupVerdict) -> float | None:
        """Simple model: 50% base + pitching edge + batting edge."""
        prob = 0.50
        if v.pitching_edge == "home":
            prob += 0.06
        elif v.pitching_edge == "away":
            prob -= 0.06
        if v.batting_edge == "home":
            prob += 0.04
        elif v.batting_edge == "away":
            prob -= 0.04
        # Average in external model predictions
        if v.model_predictions:
            ext_probs = [
                float(p["home_win_probability"].strip("%")) / 100
                for p in v.model_predictions
                if p.get("home_win_probability")
            ]
            if ext_probs:
                ext_avg = sum(ext_probs) / len(ext_probs)
                prob = prob * 0.4 + ext_avg * 0.6
        return round(max(0.05, min(0.95, prob)), 3)

    def _build_checklist(self, v: MatchupVerdict, injuries: list[dict]) -> dict:
        """10-point pre-game checklist from the source document."""
        return {
            "1_starter_confirmed": v.home_starter is not None and v.away_starter is not None,
            "2_lineup_confirmed": bool(v.home_lineup and v.away_lineup),
            "3_injuries_checked": bool(injuries),
            "4_weather_checked": v.weather is not None,
            "5_bullpen_available": (
                (v.home_bullpen.closer_available if v.home_bullpen else True) and
                (v.away_bullpen.closer_available if v.away_bullpen else True)
            ),
            "6_pitcher_quality_checked": all(
                p is not None for p in [v.home_starter, v.away_starter]
            ),
            "7_batting_splits_checked": any(
                b.vs_lhp or b.vs_rhp for b in v.home_lineup + v.away_lineup
            ),
            "8_park_factor_checked": v.weather is not None,
            "9_models_compared": len(v.model_predictions) >= 2,
            "10_fresh_news_checked": bool(injuries),
        }

    def _collect_factors(self, v: MatchupVerdict, injuries: list[dict]) -> None:
        # Pitching
        if v.pitching_edge != "even":
            v.key_factors.append(f"Pitching edge: {v.pitching_edge} team")
        # Bullpen
        for bp, side in [(v.home_bullpen, "Home"), (v.away_bullpen, "Away")]:
            if bp:
                v.key_factors.extend([f"{side} bullpen: {n}" for n in bp.notes])
                if bp.workload_rating in ("tired", "exhausted"):
                    v.red_flags.append(f"{side} bullpen {bp.workload_rating}")
        # Weather
        if v.weather:
            v.key_factors.extend(v.weather.notes)
            if v.weather.rain_delay_risk in ("high", "very_high"):
                v.red_flags.append(f"Rain delay risk: {v.weather.rain_delay_risk}")
        # Injuries
        for inj in injuries[:5]:
            v.red_flags.append(
                f"Injury: {inj.get('player_name')} ({inj.get('team')}) — {inj.get('status')}"
            )
        # Starters
        if v.home_starter:
            v.key_factors.extend(
                [f"Home SP ({v.home_starter.name}): {n}" for n in v.home_starter.notes[:2]]
            )
        if v.away_starter:
            v.key_factors.extend(
                [f"Away SP ({v.away_starter.name}): {n}" for n in v.away_starter.notes[:2]]
            )

    def _write_summary(self, v: MatchupVerdict) -> str:
        parts = [f"{v.away_team} @ {v.home_team}"]
        if v.total_projection:
            parts.append(f"Projected total: {v.total_projection}")
        if v.home_win_probability:
            parts.append(f"Home win prob: {v.home_win_probability:.1%}")
        if v.pitching_edge != "even":
            parts.append(f"Pitching edge: {v.pitching_edge}")
        if v.red_flags:
            parts.append(f"Red flags: {len(v.red_flags)}")
        return " | ".join(parts)
