"""
AI Predictor — advanced deduction engine.

Combines ALL data sources through weighted multi-layer reasoning:

Layer 1 — Raw Data (facts)
  • MLB API: confirmed lineups, injuries, transactions
  • FanGraphs: wRC+, FIP, xFIP, SIERA, K%, BB%
  • Statcast: xwOBA, xERA, Barrel%, Hard-Hit%, exit velocity
  • Baseball-Reference: recent game logs, form, H2H

Layer 2 — Context (signals)
  • Bullpen workload & closer availability
  • Weather: wind direction, temperature, rain risk
  • Park factors: run environment
  • Platoon matchups: lineup vs pitcher hand

Layer 3 — External Intelligence (validation)
  • Model predictions: TeamRankings, Dimers (convergence/divergence)
  • X.com: breaking news, late scratches, injury updates
  • BetBoom line movement: sharp money signals

Layer 4 — AI Deduction (synthesis)
  • Weight all signals with confidence multipliers
  • Detect contradictions and apply Bayesian updates
  • Produce final probabilities with reasoning chain
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import structlog

log = structlog.get_logger()

# Signal weights (sum to 1.0 within each category)
PITCHER_WEIGHT = 0.28
BATTING_WEIGHT = 0.18
BULLPEN_WEIGHT = 0.12
WEATHER_WEIGHT = 0.08
PARK_WEIGHT = 0.06
EXTERNAL_MODELS_WEIGHT = 0.16
NEWS_WEIGHT = 0.12   # Twitter / breaking news


@dataclass
class PredictionSignal:
    """A single quantified signal feeding into the prediction."""
    source: str
    category: str       # pitcher | batting | bullpen | weather | model | news
    direction: str      # home_favored | away_favored | over | under | neutral
    strength: float     # 0.0 – 1.0
    description: str
    confidence: float = 1.0   # how reliable this signal is (0–1)


@dataclass
class GamePrediction:
    """Full prediction output for one game."""
    game_pk: int | str
    away_team: str
    home_team: str

    # Core probabilities
    home_win_probability: float = 0.50
    away_win_probability: float = 0.50
    projected_total: float = 8.5
    projected_home_score: float = 4.25
    projected_away_score: float = 4.25
    projected_run_diff: float = 0.0  # home - away
    total_std: float = 1.8           # standard deviation for total
    run_diff_std: float = 2.5

    # First inning projection
    first_inning_projected_total: float = 1.0

    # Confidence
    overall_confidence: str = "medium"  # low / medium / high / very_high

    # Reasoning chain
    signals: list[PredictionSignal] = field(default_factory=list)
    key_factors: list[str] = field(default_factory=list)
    red_flags: list[str] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict:
        return {
            "game_pk": self.game_pk,
            "away_team": self.away_team,
            "home_team": self.home_team,
            "home_win_probability": self.home_win_probability,
            "away_win_probability": self.away_win_probability,
            "projected_total": self.projected_total,
            "projected_home_score": self.projected_home_score,
            "projected_away_score": self.projected_away_score,
            "projected_run_diff": self.projected_run_diff,
            "total_std": self.total_std,
            "run_diff_std": self.run_diff_std,
            "first_inning_projected_total": self.first_inning_projected_total,
            "overall_confidence": self.overall_confidence,
            "key_factors": self.key_factors,
            "red_flags": self.red_flags,
            "summary": self.summary,
        }


class AIPredictor:
    """
    Multi-layer prediction engine using advanced deduction.

    Input: all collected data for a game.
    Output: GamePrediction with probabilities and reasoning chain.
    """

    # MLB average baselines
    LEAGUE_AVG_RUNS_PER_GAME = 4.25
    LEAGUE_AVG_TOTAL = 8.5
    HOME_ADVANTAGE_PROB = 0.54   # empirical MLB home field advantage

    def predict(
        self,
        game: dict,
        home_pitcher: dict | None = None,
        away_pitcher: dict | None = None,
        home_lineup: list[dict] | None = None,
        away_lineup: list[dict] | None = None,
        home_bullpen: dict | None = None,
        away_bullpen: dict | None = None,
        weather: dict | None = None,
        park_factors: dict | None = None,
        external_predictions: list[dict] | None = None,
        twitter_news: list[dict] | None = None,
        matchup_verdict: Any | None = None,
    ) -> GamePrediction:

        pred = GamePrediction(
            game_pk=game.get("game_pk", game.get("game_id", 0)),
            away_team=game.get("away_team_name", game.get("away_team", "")),
            home_team=game.get("home_team_name", game.get("home_team", "")),
        )

        # Collect all signals
        signals: list[PredictionSignal] = []

        # ── Layer 1: Pitcher quality ────────────────────────────────────────
        pitcher_signals = self._analyze_pitcher_matchup(home_pitcher, away_pitcher)
        signals.extend(pitcher_signals)

        # ── Layer 2: Batting strength vs pitcher hand ───────────────────────
        batting_signals = self._analyze_batting_matchup(
            home_lineup, away_lineup, home_pitcher, away_pitcher
        )
        signals.extend(batting_signals)

        # ── Layer 3: Bullpen ────────────────────────────────────────────────
        bullpen_signals = self._analyze_bullpen(home_bullpen, away_bullpen)
        signals.extend(bullpen_signals)

        # ── Layer 4: Weather & Park ─────────────────────────────────────────
        env_signals = self._analyze_environment(weather, park_factors)
        signals.extend(env_signals)

        # ── Layer 5: External model consensus ──────────────────────────────
        model_signals = self._analyze_external_models(external_predictions)
        signals.extend(model_signals)

        # ── Layer 6: Twitter/news signals ──────────────────────────────────
        news_signals = self._analyze_news(twitter_news or [])
        signals.extend(news_signals)

        # ── Layer 7: Matchup verdict override ──────────────────────────────
        if matchup_verdict:
            verdict_signals = self._extract_verdict_signals(matchup_verdict)
            signals.extend(verdict_signals)

        pred.signals = signals

        # ── Synthesis: aggregate signals into probabilities ─────────────────
        self._synthesize(pred, signals)

        # ── Confidence assessment ───────────────────────────────────────────
        pred.overall_confidence = self._assess_confidence(pred, signals)

        # ── Build reasoning chain ───────────────────────────────────────────
        self._build_reasoning(pred, signals)

        log.info(
            "ai_prediction_complete",
            game=f"{pred.away_team}@{pred.home_team}",
            home_prob=pred.home_win_probability,
            total=pred.projected_total,
            confidence=pred.overall_confidence,
        )
        return pred

    # ── Signal generators ─────────────────────────────────────────────────

    def _analyze_pitcher_matchup(
        self, home_sp: dict | None, away_sp: dict | None
    ) -> list[PredictionSignal]:
        signals: list[PredictionSignal] = []
        if not home_sp and not away_sp:
            return signals

        home_quality = self._pitcher_quality_score(home_sp)
        away_quality = self._pitcher_quality_score(away_sp)
        diff = home_quality - away_quality

        if abs(diff) > 0.3:
            direction = "home_favored" if diff > 0 else "away_favored"
            strength = min(abs(diff), 1.0)
            signals.append(PredictionSignal(
                source="pitcher_matchup",
                category="pitcher",
                direction=direction,
                strength=strength,
                description=f"Pitcher quality diff: home={home_quality:.2f} away={away_quality:.2f}",
            ))

        # Projected runs allowed by each pitcher
        home_era_proj = self._project_runs_allowed(home_sp)
        away_era_proj = self._project_runs_allowed(away_sp)
        if home_era_proj and away_era_proj:
            total_proj = (home_era_proj + away_era_proj)
            over_under_signal = "over" if total_proj > self.LEAGUE_AVG_TOTAL + 0.5 else \
                                "under" if total_proj < self.LEAGUE_AVG_TOTAL - 0.5 else "neutral"
            if over_under_signal != "neutral":
                signals.append(PredictionSignal(
                    source="pitcher_total",
                    category="pitcher",
                    direction=over_under_signal,
                    strength=0.6,
                    description=f"Combined ERA projection: {total_proj:.1f} runs",
                ))

        # K% signals for total — high K means fewer balls in play, fewer runs
        home_k = self._to_float(home_sp.get("k_pct") if home_sp else None) or 22.0
        away_k = self._to_float(away_sp.get("k_pct") if away_sp else None) or 22.0
        avg_k = (home_k + away_k) / 2
        if avg_k > 26:
            signals.append(PredictionSignal(
                source="k_pct", category="pitcher", direction="under",
                strength=0.5,
                description=f"Both SPs high K% ({avg_k:.1f}%) — low-scoring game likely",
            ))
        elif avg_k < 18:
            signals.append(PredictionSignal(
                source="k_pct", category="pitcher", direction="over",
                strength=0.4,
                description=f"Low combined K% ({avg_k:.1f}%) — more contact, more runs",
            ))

        return signals

    def _analyze_batting_matchup(
        self,
        home_lineup: list[dict] | None,
        away_lineup: list[dict] | None,
        home_pitcher: dict | None,
        away_pitcher: dict | None,
    ) -> list[PredictionSignal]:
        signals: list[PredictionSignal] = []

        home_wrc = self._avg_wrc(home_lineup)
        away_wrc = self._avg_wrc(away_lineup)

        if home_wrc and away_wrc:
            diff = home_wrc - away_wrc
            if abs(diff) > 10:
                direction = "home_favored" if diff > 0 else "away_favored"
                signals.append(PredictionSignal(
                    source="batting_wrc",
                    category="batting",
                    direction=direction,
                    strength=min(abs(diff) / 40, 0.8),
                    description=f"wRC+ edge: home={home_wrc:.0f} away={away_wrc:.0f}",
                ))

        # Platoon advantage check
        home_throws = (home_pitcher or {}).get("throws", "R")
        away_throws = (away_pitcher or {}).get("throws", "R")

        for side, lineup, opp_throws in [
            ("home", home_lineup or [], away_throws),
            ("away", away_lineup or [], home_throws),
        ]:
            adv_count = sum(
                1 for p in lineup
                if self._has_platoon_adv(p.get("bats", "R"), opp_throws)
            )
            if lineup:
                adv_pct = adv_count / len(lineup)
                if adv_pct >= 0.7:
                    signals.append(PredictionSignal(
                        source=f"platoon_{side}",
                        category="batting",
                        direction=f"{side}_favored",
                        strength=0.35,
                        description=f"{side.capitalize()} lineup {adv_pct:.0%} platoon advantage vs {opp_throws}HP",
                    ))

        # xwOBA signals (Statcast)
        home_xwoba = self._avg_xwoba(home_lineup)
        away_xwoba = self._avg_xwoba(away_lineup)
        if home_xwoba and away_xwoba:
            if home_xwoba > away_xwoba + 0.015:
                signals.append(PredictionSignal(
                    source="xwoba_edge", category="batting", direction="home_favored",
                    strength=0.45,
                    description=f"Home lineup xwOBA {home_xwoba:.3f} > Away {away_xwoba:.3f}",
                ))
            elif away_xwoba > home_xwoba + 0.015:
                signals.append(PredictionSignal(
                    source="xwoba_edge", category="batting", direction="away_favored",
                    strength=0.45,
                    description=f"Away lineup xwOBA {away_xwoba:.3f} > Home {home_xwoba:.3f}",
                ))

        return signals

    def _analyze_bullpen(
        self, home_bp: dict | None, away_bp: dict | None
    ) -> list[PredictionSignal]:
        signals: list[PredictionSignal] = []
        for side, bp in [("home", home_bp), ("away", away_bp)]:
            if not bp:
                continue
            rating = bp.get("workload_rating", "fresh")
            if rating == "exhausted":
                signals.append(PredictionSignal(
                    source=f"bullpen_{side}", category="bullpen",
                    direction="over",
                    strength=0.6,
                    description=f"{side.capitalize()} bullpen exhausted — late-game runs expected",
                ))
            elif rating == "tired":
                signals.append(PredictionSignal(
                    source=f"bullpen_{side}", category="bullpen",
                    direction="over",
                    strength=0.35,
                    description=f"{side.capitalize()} bullpen tired",
                ))
            if not bp.get("closer_available", True):
                opp = "away" if side == "home" else "home"
                signals.append(PredictionSignal(
                    source=f"closer_{side}", category="bullpen",
                    direction=f"{opp}_favored",
                    strength=0.3,
                    description=f"{side.capitalize()} closer unavailable",
                ))
        return signals

    def _analyze_environment(
        self, weather: dict | None, park_factors: dict | None
    ) -> list[PredictionSignal]:
        signals: list[PredictionSignal] = []
        if weather:
            if weather.get("roof_closed") or weather.get("is_dome"):
                signals.append(PredictionSignal(
                    source="dome", category="weather", direction="neutral",
                    strength=0.0, description="Dome/closed roof — weather neutralized",
                    confidence=1.0,
                ))
            else:
                wind_impact = weather.get("wind_impact", "neutral")
                if wind_impact == "favorable_hitters":
                    signals.append(PredictionSignal(
                        source="wind", category="weather", direction="over",
                        strength=0.5,
                        description=f"Wind blowing out — HR/run boost",
                    ))
                elif wind_impact == "favorable_pitchers":
                    signals.append(PredictionSignal(
                        source="wind", category="weather", direction="under",
                        strength=0.5,
                        description="Wind blowing in — run suppression",
                    ))
                risk = weather.get("rain_delay_risk", "low")
                if risk in ("high", "very_high"):
                    signals.append(PredictionSignal(
                        source="rain_risk", category="weather", direction="under",
                        strength=0.4,
                        description=f"Rain delay risk {risk} — may cut game short",
                        confidence=0.7,
                    ))
        if park_factors:
            pf = self._to_float(park_factors.get("park_factor_runs") or park_factors.get("runs"))
            if pf:
                if pf > 105:
                    signals.append(PredictionSignal(
                        source="park_factor", category="weather", direction="over",
                        strength=(pf - 100) / 30,
                        description=f"Hitter-friendly park (PF={pf:.0f})",
                    ))
                elif pf < 95:
                    signals.append(PredictionSignal(
                        source="park_factor", category="weather", direction="under",
                        strength=(100 - pf) / 30,
                        description=f"Pitcher-friendly park (PF={pf:.0f})",
                    ))
        return signals

    def _analyze_external_models(self, predictions: list[dict] | None) -> list[PredictionSignal]:
        signals: list[PredictionSignal] = []
        if not predictions:
            return signals
        home_probs = [
            float(p["home_win_probability"].strip("%")) / 100
            if isinstance(p.get("home_win_probability"), str) and "%" in p["home_win_probability"]
            else self._to_float(p.get("home_win_probability"))
            for p in predictions
            if p.get("home_win_probability")
        ]
        home_probs = [p for p in home_probs if p and 0.1 <= p <= 0.9]
        if home_probs:
            avg_prob = sum(home_probs) / len(home_probs)
            # Consensus
            if avg_prob >= 0.58:
                signals.append(PredictionSignal(
                    source="model_consensus", category="model",
                    direction="home_favored",
                    strength=min((avg_prob - 0.5) * 3, 0.9),
                    description=f"Model consensus: home {avg_prob:.1%} ({len(home_probs)} models)",
                    confidence=0.8,
                ))
            elif avg_prob <= 0.42:
                signals.append(PredictionSignal(
                    source="model_consensus", category="model",
                    direction="away_favored",
                    strength=min((0.5 - avg_prob) * 3, 0.9),
                    description=f"Model consensus: away {(1-avg_prob):.1%} ({len(home_probs)} models)",
                    confidence=0.8,
                ))

        # Total projections from models
        totals = [self._to_float(p.get("projected_total")) for p in predictions if p.get("projected_total")]
        totals = [t for t in totals if t and 4 <= t <= 16]
        if totals:
            avg_total = sum(totals) / len(totals)
            if avg_total > 9.0:
                signals.append(PredictionSignal(
                    source="model_total", category="model", direction="over",
                    strength=min((avg_total - 8.5) / 3, 0.7),
                    description=f"Models project high total: {avg_total:.1f}",
                ))
            elif avg_total < 8.0:
                signals.append(PredictionSignal(
                    source="model_total", category="model", direction="under",
                    strength=min((8.5 - avg_total) / 3, 0.7),
                    description=f"Models project low total: {avg_total:.1f}",
                ))
        return signals

    def _analyze_news(self, news: list[dict]) -> list[PredictionSignal]:
        """Process Twitter/news signals — adjust for late scratches, injuries."""
        signals: list[PredictionSignal] = []
        injury_items = [n for n in news if "injury" in n.get("tags", [])]
        lineup_items = [n for n in news if "lineup" in n.get("tags", [])]

        if len(injury_items) >= 3:
            signals.append(PredictionSignal(
                source="injury_news", category="news", direction="under",
                strength=0.25,
                description=f"{len(injury_items)} injury-related news items — lineup uncertainty",
                confidence=0.6,
            ))
        for item in injury_items[:3]:
            text = item.get("text", "").lower()
            if any(w in text for w in ["scratched", "out tonight", "not in lineup", "dnp"]):
                signals.append(PredictionSignal(
                    source="late_scratch", category="news", direction="neutral",
                    strength=0.4,
                    description=f"Late scratch/injury: {item.get('text', '')[:80]}",
                    confidence=0.9,
                ))
        for item in lineup_items[:2]:
            text = item.get("text", "")
            if "confirmed" in text.lower() or "official" in text.lower():
                signals.append(PredictionSignal(
                    source="lineup_confirmed", category="news", direction="neutral",
                    strength=0.1,
                    description=f"Lineup confirmed: {text[:60]}",
                    confidence=1.0,
                ))
        return signals

    def _extract_verdict_signals(self, verdict: Any) -> list[PredictionSignal]:
        signals: list[PredictionSignal] = []
        pitching_edge = getattr(verdict, "pitching_edge", "even")
        batting_edge = getattr(verdict, "batting_edge", "even")
        if pitching_edge == "home":
            signals.append(PredictionSignal(
                source="verdict_pitching", category="pitcher", direction="home_favored",
                strength=0.5, description="MatchupAnalyzer: home pitching edge",
            ))
        elif pitching_edge == "away":
            signals.append(PredictionSignal(
                source="verdict_pitching", category="pitcher", direction="away_favored",
                strength=0.5, description="MatchupAnalyzer: away pitching edge",
            ))
        if batting_edge == "home":
            signals.append(PredictionSignal(
                source="verdict_batting", category="batting", direction="home_favored",
                strength=0.35, description="MatchupAnalyzer: home batting edge",
            ))
        elif batting_edge == "away":
            signals.append(PredictionSignal(
                source="verdict_batting", category="batting", direction="away_favored",
                strength=0.35, description="MatchupAnalyzer: away batting edge",
            ))
        return signals

    # ── Synthesis ─────────────────────────────────────────────────────────

    def _synthesize(self, pred: GamePrediction, signals: list[PredictionSignal]) -> None:
        """Aggregate all signals into final probabilities."""
        home_score = 0.0
        away_score = 0.0
        over_score = 0.0
        under_score = 0.0
        total_weight = 0.0

        category_weights = {
            "pitcher": PITCHER_WEIGHT,
            "batting": BATTING_WEIGHT,
            "bullpen": BULLPEN_WEIGHT,
            "weather": WEATHER_WEIGHT,
            "model": EXTERNAL_MODELS_WEIGHT,
            "news": NEWS_WEIGHT,
        }

        for sig in signals:
            w = category_weights.get(sig.category, 0.05) * sig.strength * sig.confidence
            total_weight += w
            if sig.direction == "home_favored":
                home_score += w
            elif sig.direction == "away_favored":
                away_score += w
            elif sig.direction == "over":
                over_score += w
            elif sig.direction == "under":
                under_score += w

        # Win probability
        base = self.HOME_ADVANTAGE_PROB
        if total_weight > 0:
            net = (home_score - away_score) / max(total_weight, 0.1)
            home_prob = base + net * 0.35   # cap adjustment to ±35%
        else:
            home_prob = base

        pred.home_win_probability = round(max(0.10, min(0.90, home_prob)), 4)
        pred.away_win_probability = round(1 - pred.home_win_probability, 4)

        # Projected total
        base_total = self.LEAGUE_AVG_TOTAL
        if total_weight > 0:
            net_total = (over_score - under_score) / max(total_weight, 0.1)
            total_adj = net_total * 2.5
        else:
            total_adj = 0.0
        pred.projected_total = round(max(4.0, min(16.0, base_total + total_adj)), 2)

        # Split total between teams (home wins → home scores more)
        win_prob = pred.home_win_probability
        pred.projected_home_score = round(pred.projected_total * (0.3 + win_prob * 0.4), 2)
        pred.projected_away_score = round(pred.projected_total - pred.projected_home_score, 2)
        pred.projected_run_diff = round(pred.projected_home_score - pred.projected_away_score, 2)

        # First inning projection: ~11% of game total, affected by starter quality
        pred.first_inning_projected_total = round(pred.projected_total * 0.115, 2)

        # Standard deviations
        pred.total_std = 1.8
        pred.run_diff_std = 2.5

    def _assess_confidence(self, pred: GamePrediction, signals: list[PredictionSignal]) -> str:
        n_strong = sum(1 for s in signals if s.strength >= 0.5 and s.confidence >= 0.8)
        n_confirming = self._count_confirming(signals)
        if n_strong >= 3 and n_confirming >= 3:
            return "very_high"
        if n_strong >= 2 or n_confirming >= 2:
            return "high"
        if signals:
            return "medium"
        return "low"

    def _count_confirming(self, signals: list[PredictionSignal]) -> int:
        """Count signals pointing in the same direction."""
        from collections import Counter
        dirs = Counter(s.direction for s in signals if s.direction != "neutral")
        return max(dirs.values()) if dirs else 0

    def _build_reasoning(self, pred: GamePrediction, signals: list[PredictionSignal]) -> None:
        # Key factors — top 5 strongest signals
        top = sorted(signals, key=lambda s: s.strength * s.confidence, reverse=True)[:6]
        pred.key_factors = [s.description for s in top]
        # Red flags — late scratches, injury news, rain
        for s in signals:
            if s.source in ("late_scratch", "rain_risk") or "exhausted" in s.description.lower():
                pred.red_flags.append(s.description)
        # Summary
        pred.summary = (
            f"{pred.away_team} @ {pred.home_team}: "
            f"Home {pred.home_win_probability:.1%} | "
            f"Total {pred.projected_total} | "
            f"Score {pred.projected_away_score:.1f}-{pred.projected_home_score:.1f} | "
            f"Conf: {pred.overall_confidence}"
        )

    # ── Helpers ───────────────────────────────────────────────────────────

    def _pitcher_quality_score(self, sp: dict | None) -> float:
        if not sp:
            return 0.5
        siera = self._to_float(sp.get("siera"))
        xfip = self._to_float(sp.get("xfip"))
        fip = self._to_float(sp.get("fip"))
        era = self._to_float(sp.get("era"))
        metric = siera or xfip or fip or era or 4.5
        # Convert ERA-scale to 0-1 (lower ERA = higher score)
        return round(max(0.0, min(1.0, (7.0 - metric) / 5.0)), 3)

    def _project_runs_allowed(self, sp: dict | None) -> float | None:
        if not sp:
            return None
        era = self._to_float(sp.get("era")) or self._to_float(sp.get("fip")) or 4.5
        # Typical starter: ~6 IP → era/9 * 6
        return round(era / 9 * 5.8, 2)

    def _avg_wrc(self, lineup: list[dict] | None) -> float | None:
        if not lineup:
            return None
        vals = [self._to_float(p.get("wrc_plus")) for p in lineup if p.get("wrc_plus")]
        return round(sum(vals) / len(vals), 1) if vals else None

    def _avg_xwoba(self, lineup: list[dict] | None) -> float | None:
        if not lineup:
            return None
        vals = [self._to_float(p.get("xwoba")) for p in lineup if p.get("xwoba")]
        return round(sum(vals) / len(vals), 3) if vals else None

    @staticmethod
    def _has_platoon_adv(bats: str, pitcher_throws: str) -> bool:
        if bats == "S":
            return True
        return bats != pitcher_throws

    @staticmethod
    def _to_float(val: Any) -> float | None:
        try:
            return float(val)
        except (TypeError, ValueError):
            return None
