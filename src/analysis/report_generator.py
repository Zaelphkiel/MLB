"""Full pre-game report generator — rich text output for each matchup."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from src.analysis.matchup_analyzer import MatchupVerdict


class ReportGenerator:

    def generate_text(self, verdict: MatchupVerdict) -> str:
        lines: list[str] = []
        sep = "=" * 60

        lines += [
            sep,
            f"MLB MATCH REPORT — {verdict.game_date}",
            f"  {verdict.away_team} (Away)  vs  {verdict.home_team} (Home)",
            f"  Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            sep,
        ]

        # Starting Pitchers
        lines.append("\n[ STARTING PITCHERS ]")
        for side, sp in [("Away", verdict.away_starter), ("Home", verdict.home_starter)]:
            if sp:
                lines.append(
                    f"  {side}: {sp.name} ({sp.throws}HP) — "
                    f"ERA {sp.era or 'N/A'} | FIP {sp.fip or 'N/A'} | "
                    f"xFIP {sp.xfip or 'N/A'} | SIERA {sp.siera or 'N/A'} | "
                    f"K% {sp.k_pct or 'N/A'} | BB% {sp.bb_pct or 'N/A'}"
                )
                lines.append(f"  Quality: {sp.quality_tier.upper()}")
                if sp.recent_form_score is not None:
                    lines.append(f"  Recent form score: {sp.recent_form_score}/10.0")
                for note in sp.notes:
                    lines.append(f"    ⚠ {note}")
            else:
                lines.append(f"  {side}: NOT CONFIRMED")
        lines.append(f"  Pitching edge: {verdict.pitching_edge.upper()}")

        # Lineups
        if verdict.home_lineup or verdict.away_lineup:
            lines.append("\n[ LINEUP STRENGTH ]")
            for side, lu in [("Away", verdict.away_lineup), ("Home", verdict.home_lineup)]:
                if lu:
                    wrc_vals = [b.wrc_plus for b in lu if b.wrc_plus]
                    avg_wrc = round(sum(wrc_vals) / len(wrc_vals), 0) if wrc_vals else "N/A"
                    lines.append(f"  {side}: avg wRC+ {avg_wrc} ({len(lu)} batters)")
            lines.append(f"  Batting edge: {verdict.batting_edge.upper()}")

        # Bullpen
        lines.append("\n[ BULLPEN STATUS ]")
        for side, bp in [("Away", verdict.away_bullpen), ("Home", verdict.home_bullpen)]:
            if bp:
                closer_info = f"Closer: {bp.closer_name or 'unknown'} ({'available' if bp.closer_available else 'UNAVAILABLE'})"
                lines.append(
                    f"  {side} [{bp.workload_rating.upper()}]: {closer_info}"
                )
                for note in bp.notes:
                    lines.append(f"    ⚠ {note}")

        # Weather
        if verdict.weather:
            w = verdict.weather
            lines.append("\n[ WEATHER & PARK ]")
            if w.roof_closed:
                lines.append("  DOME/ROOF CLOSED — weather neutralized")
            else:
                lines.append(
                    f"  Temp: {w.temperature_f or 'N/A'}°F | "
                    f"Wind: {w.wind_speed_mph or 0} mph {w.wind_direction or ''} | "
                    f"Rain: {w.precipitation_pct or 0}%"
                )
                lines.append(f"  Rain delay risk: {w.rain_delay_risk.upper()}")
                lines.append(f"  Wind impact: {w.wind_impact}")
                for note in w.notes:
                    lines.append(f"    → {note}")

        # External model predictions
        if verdict.model_predictions:
            lines.append("\n[ MODEL PREDICTIONS ]")
            for pred in verdict.model_predictions[:5]:
                source = pred.get("source", "model")
                home_prob = pred.get("home_win_probability", "?")
                total = pred.get("projected_total", "?")
                pick = pred.get("best_bet") or pred.get("pick", "")
                lines.append(
                    f"  [{source.upper()}] Home win: {home_prob} | Total: {total}"
                    + (f" | Pick: {pick}" if pick else "")
                )

        # Projection
        lines.append("\n[ PROJECTION ]")
        if verdict.total_projection:
            lines.append(f"  Projected total runs: {verdict.total_projection}")
        if verdict.home_win_probability:
            away_prob = round(1 - verdict.home_win_probability, 3)
            lines.append(
                f"  Win probability: Home {verdict.home_win_probability:.1%} | "
                f"Away {away_prob:.1%}"
            )

        # Key Factors
        if verdict.key_factors:
            lines.append("\n[ KEY FACTORS ]")
            for f in verdict.key_factors[:8]:
                lines.append(f"  • {f}")

        # Red Flags
        if verdict.red_flags:
            lines.append("\n[ RED FLAGS ]")
            for r in verdict.red_flags:
                lines.append(f"  🚨 {r}")

        # Checklist
        lines.append("\n[ PRE-GAME CHECKLIST ]")
        checklist_labels = {
            "1_starter_confirmed": "Starter confirmed",
            "2_lineup_confirmed": "Lineup confirmed",
            "3_injuries_checked": "Injuries checked",
            "4_weather_checked": "Weather checked",
            "5_bullpen_available": "Bullpen available",
            "6_pitcher_quality_checked": "Pitcher quality (FIP/xFIP/xERA)",
            "7_batting_splits_checked": "Batting splits (vs LHP/RHP)",
            "8_park_factor_checked": "Park factor checked",
            "9_models_compared": "3+ models compared",
            "10_fresh_news_checked": "Fresh news checked (last 30-60 min)",
        }
        for key, label in checklist_labels.items():
            status = "✓" if verdict.checklist.get(key) else "✗"
            lines.append(f"  [{status}] {label}")

        lines.append(f"\n{sep}")
        lines.append(f"SUMMARY: {verdict.summary}")
        lines.append(sep)

        return "\n".join(lines)

    def generate_dict(self, verdict: MatchupVerdict) -> dict:
        return {
            "game_pk": verdict.game_pk,
            "game_date": verdict.game_date,
            "away_team": verdict.away_team,
            "home_team": verdict.home_team,
            "pitching_edge": verdict.pitching_edge,
            "batting_edge": verdict.batting_edge,
            "total_projection": verdict.total_projection,
            "home_win_probability": verdict.home_win_probability,
            "away_win_probability": round(1 - (verdict.home_win_probability or 0.5), 3),
            "home_starter": self._starter_dict(verdict.home_starter),
            "away_starter": self._starter_dict(verdict.away_starter),
            "home_bullpen": self._bullpen_dict(verdict.home_bullpen),
            "away_bullpen": self._bullpen_dict(verdict.away_bullpen),
            "weather": self._weather_dict(verdict.weather),
            "model_predictions": verdict.model_predictions,
            "key_factors": verdict.key_factors,
            "red_flags": verdict.red_flags,
            "checklist": verdict.checklist,
            "summary": verdict.summary,
        }

    def _starter_dict(self, sp: Any) -> dict | None:
        if not sp:
            return None
        return {
            "name": sp.name,
            "throws": sp.throws,
            "quality_tier": sp.quality_tier,
            "era": sp.era,
            "fip": sp.fip,
            "xfip": sp.xfip,
            "siera": sp.siera,
            "k_pct": sp.k_pct,
            "bb_pct": sp.bb_pct,
            "notes": sp.notes,
            "recent_form_score": sp.recent_form_score,
        }

    def _bullpen_dict(self, bp: Any) -> dict | None:
        if not bp:
            return None
        return {
            "workload_rating": bp.workload_rating,
            "closer_name": bp.closer_name,
            "closer_available": bp.closer_available,
            "notes": bp.notes,
        }

    def _weather_dict(self, w: Any) -> dict | None:
        if not w:
            return None
        return {
            "temperature_f": w.temperature_f,
            "wind_speed_mph": w.wind_speed_mph,
            "wind_direction": w.wind_direction,
            "precipitation_pct": w.precipitation_pct,
            "condition": w.condition,
            "rain_delay_risk": w.rain_delay_risk,
            "wind_impact": w.wind_impact,
            "total_run_factor": w.total_run_factor,
            "hr_factor": w.hr_factor,
            "notes": w.notes,
        }
