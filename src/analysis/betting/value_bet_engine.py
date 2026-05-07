"""
Value Bet Engine — compares our estimated probability against BetBoom's implied odds.

Core concept:
  implied_probability = 1 / decimal_odds   (e.g. odds 2.10 → impl_prob = 47.6%)
  our_probability     = from AIPredictor / MatchupAnalyzer

  edge = our_probability - implied_probability
  expected_value (EV) = our_probability * (odds - 1) - (1 - our_probability)

  A bet has VALUE when: our_probability > implied_probability AND EV > 0

The engine scans EVERY market and sub-line from BetBoom and ranks by EV,
then picks the single BEST bet per game.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import structlog

from src.collectors.betboom.betboom_collector import BetBoomGame, BetBoomMarket, BetBoomOdds

log = structlog.get_logger()

# Minimum edge to consider a bet (avoid marginal plays)
MIN_EDGE = 0.04          # 4 percentage points
MIN_EV = 0.03            # 3% positive expected value
MIN_ODDS = 1.45          # avoid heavy favourites (low value ceiling)
MAX_ODDS = 5.0           # avoid longshots (high variance)
MIN_CONFIDENCE = 0.55    # our model confidence floor


@dataclass
class ValueBet:
    """A single identified value bet."""
    game_id: str
    away_team: str
    home_team: str
    market_name: str
    market_category: str
    bet_label: str           # e.g. "Хозяева", "Тотал Больше 8.5"
    odds: float              # BetBoom decimal odds
    line: float | None       # e.g. 8.5 for totals

    # Probabilities
    our_probability: float   # from AIPredictor
    implied_probability: float   # 1 / odds
    edge: float              # our_prob - implied_prob
    expected_value: float    # EV per unit staked

    # Meta
    confidence: str = "medium"   # low / medium / high / very_high
    reasoning: list[str] = field(default_factory=list)
    is_best_bet: bool = False    # top pick for this game


@dataclass
class GameBettingReport:
    """Complete betting analysis for one game."""
    game_id: str
    away_team: str
    home_team: str
    game_time: str
    betboom_url: str

    # All identified value bets, sorted by EV
    value_bets: list[ValueBet] = field(default_factory=list)
    best_bet: ValueBet | None = None

    # Summary
    recommendation: str = "PASS"   # BET / PASS / WATCH
    summary: str = ""
    red_flags: list[str] = field(default_factory=list)


class ValueBetEngine:
    """
    Scans all BetBoom markets for a game and finds the highest-value bet
    based on our predicted probabilities.
    """

    def analyze_game(
        self,
        bb_game: BetBoomGame,
        predictions: dict,
        analysis_verdict: Any | None = None,
        news_flags: list[str] | None = None,
    ) -> GameBettingReport:
        """
        bb_game: BetBoomGame with all markets populated
        predictions: output from AIPredictor.predict() for this game
        analysis_verdict: MatchupVerdict (optional, for red flags)
        news_flags: list of warning strings from Twitter/news
        """
        report = GameBettingReport(
            game_id=bb_game.game_id,
            away_team=bb_game.away_team,
            home_team=bb_game.home_team,
            game_time=bb_game.game_time,
            betboom_url=bb_game.url,
        )
        report.red_flags = list(news_flags or [])

        if analysis_verdict:
            report.red_flags.extend(getattr(analysis_verdict, "red_flags", []))

        all_value_bets: list[ValueBet] = []

        for market in bb_game.markets:
            for option in market.options:
                vb = self._evaluate_option(
                    bb_game, market, option, predictions, analysis_verdict
                )
                if vb:
                    all_value_bets.append(vb)

        # Sort by EV descending
        all_value_bets.sort(key=lambda x: x.expected_value, reverse=True)
        report.value_bets = all_value_bets

        if all_value_bets:
            report.best_bet = all_value_bets[0]
            report.best_bet.is_best_bet = True
            report.recommendation = self._make_recommendation(report.best_bet, report.red_flags)
        else:
            report.recommendation = "PASS"

        report.summary = self._write_summary(report)
        return report

    def _evaluate_option(
        self,
        game: BetBoomGame,
        market: BetBoomMarket,
        option: BetBoomOdds,
        predictions: dict,
        verdict: Any | None,
    ) -> ValueBet | None:
        """Calculate EV for a single betting option."""
        if option.odds < MIN_ODDS or option.odds > MAX_ODDS:
            return None

        our_prob = self._get_our_probability(market, option, game, predictions, verdict)
        if our_prob is None or our_prob < MIN_CONFIDENCE:
            return None

        implied = option.implied_prob
        edge = our_prob - implied
        ev = our_prob * (option.odds - 1) - (1 - our_prob)

        if edge < MIN_EDGE or ev < MIN_EV:
            return None

        confidence = self._classify_confidence(edge, ev)
        reasoning = self._build_reasoning(market, option, our_prob, implied, predictions, verdict)

        return ValueBet(
            game_id=game.game_id,
            away_team=game.away_team,
            home_team=game.home_team,
            market_name=market.name,
            market_category=market.category,
            bet_label=option.label,
            odds=option.odds,
            line=option.line,
            our_probability=round(our_prob, 4),
            implied_probability=round(implied, 4),
            edge=round(edge, 4),
            expected_value=round(ev, 4),
            confidence=confidence,
            reasoning=reasoning,
        )

    def _get_our_probability(
        self,
        market: BetBoomMarket,
        option: BetBoomOdds,
        game: BetBoomGame,
        predictions: dict,
        verdict: Any | None,
    ) -> float | None:
        """Map each market type to our predicted probability."""
        cat = market.category
        label_lower = option.label.lower()

        # ── Moneyline ──────────────────────────────────────────────────────
        if cat == "main":
            home_prob = predictions.get("home_win_probability", 0.5)
            away_prob = 1 - home_prob
            if any(w in label_lower for w in ["хозя", "home", "п1", game.home_team.lower()[:5]]):
                return home_prob
            if any(w in label_lower for w in ["гост", "away", "п2", game.away_team.lower()[:5]]):
                return away_prob
            return None

        # ── Total ──────────────────────────────────────────────────────────
        if cat == "total":
            proj_total = predictions.get("projected_total")
            if proj_total is None:
                return None
            line = option.line or self._extract_line_from_label(option.label)
            if line is None:
                return None
            if any(w in label_lower for w in ["больш", "over", "б"]):
                return self._over_probability(proj_total, line, predictions.get("total_std", 1.8))
            if any(w in label_lower for w in ["меньш", "under", "м"]):
                p = self._over_probability(proj_total, line, predictions.get("total_std", 1.8))
                return 1 - p
            return None

        # ── Run Line / Fora ────────────────────────────────────────────────
        if cat == "runline":
            run_diff = predictions.get("projected_run_diff")
            if run_diff is None:
                return None
            line = option.line or 1.5
            if any(w in label_lower for w in ["хозя", "home", game.home_team.lower()[:5]]):
                # Home -1.5: need home to win by 2+
                if "-" in option.label:
                    return self._cover_probability(run_diff, line, predictions.get("run_diff_std", 2.5))
                # Home +1.5: home wins or loses by 1
                return 1 - self._cover_probability(run_diff, -line, predictions.get("run_diff_std", 2.5))
            if any(w in label_lower for w in ["гост", "away", game.away_team.lower()[:5]]):
                if "-" in option.label:
                    return self._cover_probability(-run_diff, line, predictions.get("run_diff_std", 2.5))
                return 1 - self._cover_probability(-run_diff, -line, predictions.get("run_diff_std", 2.5))
            return None

        # ── Inning markets (1st inning total, etc.) ────────────────────────
        if cat == "inning":
            first_inning_total = predictions.get("first_inning_projected_total", 1.0)
            line = option.line or 0.5
            if any(w in label_lower for w in ["больш", "over"]):
                return self._over_probability(first_inning_total, line, 0.6)
            if any(w in label_lower for w in ["меньш", "under"]):
                return 1 - self._over_probability(first_inning_total, line, 0.6)

        return None

    @staticmethod
    def _over_probability(proj: float, line: float, std: float) -> float:
        """P(total > line) using normal approximation."""
        import math
        if std <= 0:
            return 1.0 if proj > line else 0.0
        z = (proj - line) / std
        # Standard normal CDF approximation
        p = 0.5 * (1 + math.erf(z / math.sqrt(2)))
        return round(max(0.05, min(0.95, p)), 4)

    @staticmethod
    def _cover_probability(run_diff: float, line: float, std: float) -> float:
        """P(run_diff > line) — for run line bets."""
        import math
        if std <= 0:
            return 1.0 if run_diff > line else 0.0
        z = (run_diff - line) / std
        p = 0.5 * (1 + math.erf(z / math.sqrt(2)))
        return round(max(0.05, min(0.95, p)), 4)

    @staticmethod
    def _extract_line_from_label(label: str) -> float | None:
        import re
        m = re.search(r"(\d+(?:[.,]\d+)?)", label)
        if m:
            try:
                return float(m.group(1).replace(",", "."))
            except ValueError:
                pass
        return None

    @staticmethod
    def _classify_confidence(edge: float, ev: float) -> str:
        score = edge * 10 + ev * 5
        if score >= 1.0:
            return "very_high"
        if score >= 0.6:
            return "high"
        if score >= 0.35:
            return "medium"
        return "low"

    def _make_recommendation(self, best: ValueBet, red_flags: list[str]) -> str:
        if red_flags and any(
            "rain" in f.lower() or "postpone" in f.lower() or "not confirmed" in f.lower()
            for f in red_flags
        ):
            return "WATCH"
        if best.confidence in ("high", "very_high") and best.expected_value >= 0.06:
            return "BET"
        if best.confidence == "medium" and best.expected_value >= 0.04:
            return "BET"
        return "WATCH"

    def _build_reasoning(
        self,
        market: BetBoomMarket,
        option: BetBoomOdds,
        our_prob: float,
        implied: float,
        predictions: dict,
        verdict: Any | None,
    ) -> list[str]:
        reasons: list[str] = []
        reasons.append(f"Our probability: {our_prob:.1%} vs BetBoom implied: {implied:.1%}")
        reasons.append(f"Edge: {(our_prob - implied):.1%}")

        if market.category == "total":
            proj = predictions.get("projected_total")
            if proj:
                reasons.append(f"Projected total: {proj} runs")

        if market.category == "main":
            home_prob = predictions.get("home_win_probability", 0.5)
            reasons.append(f"Win probability: Home {home_prob:.1%} / Away {(1-home_prob):.1%}")

        if verdict:
            pitch_edge = getattr(verdict, "pitching_edge", "even")
            if pitch_edge != "even":
                reasons.append(f"Pitching edge: {pitch_edge}")
            weather = getattr(verdict, "weather", None)
            if weather and weather.wind_impact != "neutral":
                reasons.append(f"Weather: {weather.wind_impact}")

        return reasons

    def _write_summary(self, report: GameBettingReport) -> str:
        parts = [f"{report.away_team} @ {report.home_team}"]
        if report.best_bet:
            b = report.best_bet
            parts.append(
                f"BEST BET: {b.bet_label} @ {b.odds} "
                f"(EV={b.expected_value:+.2%}, edge={b.edge:+.1%}, conf={b.confidence})"
            )
        parts.append(f"Recommendation: {report.recommendation}")
        if report.red_flags:
            parts.append(f"⚠ {len(report.red_flags)} red flags")
        return " | ".join(parts)
