"""Bullpen analysis: workload, leverage, closer availability, fatigue."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class BullpenReport:
    team_id: int
    team_name: str
    closer_available: bool = True
    closer_name: str | None = None
    high_leverage_available: bool = True
    workload_rating: str = "fresh"  # fresh / moderate / tired / exhausted
    days_since_rest: dict = field(default_factory=dict)   # {pitcher_name: days}
    recent_appearances: list[dict] = field(default_factory=list)  # last 3 days
    era: float | None = None
    fip: float | None = None
    k_bb_pct: float | None = None
    notes: list[str] = field(default_factory=list)


class BullpenAnalyzer:

    # Pitch count thresholds for fatigue flags
    TIRED_APPEARANCES_IN_3_DAYS = 3
    HIGH_PITCH_COUNT = 25

    def analyze(self, team_id: int, team_name: str, relievers: list[dict]) -> BullpenReport:
        report = BullpenReport(team_id=team_id, team_name=team_name)
        if not relievers:
            return report

        # Identify closer and setup men
        closer = self._find_closer(relievers)
        if closer:
            report.closer_name = closer.get("player_name", "")
            report.closer_available = not closer.get("pitched_yesterday", False)

        # Check high-leverage availability
        hl_pitchers = [r for r in relievers if r.get("is_high_leverage")]
        report.high_leverage_available = any(
            not r.get("pitched_yesterday") for r in hl_pitchers
        ) if hl_pitchers else True

        # Workload summary
        recent = [r for r in relievers if r.get("appearances_last_3_days", 0) > 0]
        report.recent_appearances = recent
        report.workload_rating = self._rate_workload(relievers)

        # Aggregate bullpen stats
        eras = [r.get("era") for r in relievers if r.get("era") is not None]
        report.era = round(sum(eras) / len(eras), 2) if eras else None

        self._add_notes(report, relievers)
        return report

    def analyze_from_game_log(
        self, team_id: int, team_name: str, game_logs: list[dict]
    ) -> BullpenReport:
        """Build workload picture from recent game logs (last 3 days)."""
        report = BullpenReport(team_id=team_id, team_name=team_name)
        pitcher_appearances: dict[str, list[dict]] = {}
        for game in game_logs:
            for pitcher in game.get("pitchers", []):
                name = pitcher.get("player_name", "")
                if name not in pitcher_appearances:
                    pitcher_appearances[name] = []
                pitcher_appearances[name].append({
                    "date": game.get("date"),
                    "pitches": pitcher.get("pitches", 0),
                    "ip": pitcher.get("ip", 0),
                })
        report.days_since_rest = {
            name: self._days_since_last(apps)
            for name, apps in pitcher_appearances.items()
        }
        report.workload_rating = self._rate_workload_from_appearances(pitcher_appearances)
        self._add_notes(report, [])
        return report

    def _find_closer(self, relievers: list[dict]) -> dict | None:
        for r in relievers:
            if r.get("role", "").lower() in ("closer", "sv", "cl"):
                return r
            if r.get("saves", 0) > 5:
                return r
        return None

    def _rate_workload(self, relievers: list[dict]) -> str:
        heavy_count = sum(
            1 for r in relievers
            if r.get("appearances_last_3_days", 0) >= self.TIRED_APPEARANCES_IN_3_DAYS
        )
        if heavy_count >= 4:
            return "exhausted"
        if heavy_count >= 2:
            return "tired"
        pitched_yesterday = sum(1 for r in relievers if r.get("pitched_yesterday"))
        if pitched_yesterday >= 3:
            return "moderate"
        return "fresh"

    def _rate_workload_from_appearances(
        self, appearances: dict[str, list[dict]]
    ) -> str:
        heavy = sum(1 for apps in appearances.values() if len(apps) >= 3)
        if heavy >= 4:
            return "exhausted"
        if heavy >= 2:
            return "tired"
        if heavy >= 1:
            return "moderate"
        return "fresh"

    def _days_since_last(self, appearances: list[dict]) -> int:
        from datetime import date
        if not appearances:
            return 99
        try:
            last = max(a["date"] for a in appearances if a.get("date"))
            delta = (date.today() - date.fromisoformat(last[:10])).days
            return delta
        except (ValueError, TypeError):
            return 0

    def _add_notes(self, report: BullpenReport, relievers: list[dict]) -> None:
        if report.workload_rating in ("tired", "exhausted"):
            report.notes.append(f"Bullpen is {report.workload_rating} — late-game runs more likely")
        if not report.closer_available:
            report.notes.append(f"Closer ({report.closer_name}) unavailable — blown save risk higher")
        if not report.high_leverage_available:
            report.notes.append("High-leverage relievers unavailable")
        if report.era and report.era > 5.0:
            report.notes.append("Weak bullpen ERA — fade in late-game scenarios")
