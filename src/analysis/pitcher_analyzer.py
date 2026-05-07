"""Pitcher analysis: form, quality metrics, pitch mix, vs-team splits."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PitcherProfile:
    player_id: int
    name: str
    team: str
    throws: str  # L / R
    # Quality tier: elite / good / average / below_average / bad
    quality_tier: str = "average"
    era: float | None = None
    fip: float | None = None
    xfip: float | None = None
    siera: float | None = None
    xera: float | None = None
    k_pct: float | None = None
    bb_pct: float | None = None
    k_bb_pct: float | None = None
    whip: float | None = None
    swstr_pct: float | None = None
    csw_pct: float | None = None
    barrel_pct_against: float | None = None
    hard_hit_pct_against: float | None = None
    recent_form_score: float | None = None  # 0-10 scale
    last_5_starts: list[dict] = field(default_factory=list)
    velocity_trend: str = "stable"  # up / down / stable
    pitch_mix: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


class PitcherAnalyzer:

    # FIP quality tiers for SP
    FIP_TIERS = {"elite": 3.0, "good": 3.6, "average": 4.2, "below_average": 4.8}

    def analyze(self, stats: dict, game_log: list[dict] | None = None) -> PitcherProfile:
        profile = PitcherProfile(
            player_id=stats.get("player_id", 0),
            name=stats.get("player_name", stats.get("full_name", "")),
            team=stats.get("team", ""),
            throws=stats.get("throws", "R"),
            era=self._to_float(stats.get("era")),
            fip=self._to_float(stats.get("fip")),
            xfip=self._to_float(stats.get("xfip")),
            siera=self._to_float(stats.get("siera")),
            xera=self._to_float(stats.get("xera")),
            k_pct=self._to_float(stats.get("k_pct")),
            bb_pct=self._to_float(stats.get("bb_pct")),
            k_bb_pct=self._to_float(stats.get("k_bb_pct")),
            whip=self._to_float(stats.get("whip")),
            swstr_pct=self._to_float(stats.get("swstr_pct")),
            csw_pct=self._to_float(stats.get("csw_pct")),
            barrel_pct_against=self._to_float(stats.get("barrel_pct_against")),
            hard_hit_pct_against=self._to_float(stats.get("hard_hit_pct_against")),
        )
        profile.quality_tier = self._classify_quality(profile)
        if game_log:
            profile.last_5_starts = game_log[-5:]
            profile.recent_form_score = self._score_recent_form(game_log[-5:])
            profile.velocity_trend = self._detect_velocity_trend(game_log)
        self._add_notes(profile)
        return profile

    def _classify_quality(self, p: PitcherProfile) -> str:
        # Use best available estimator: SIERA > xFIP > FIP > ERA
        metric = p.siera or p.xfip or p.fip or p.era
        if metric is None:
            return "unknown"
        if metric < self.FIP_TIERS["elite"]:
            return "elite"
        if metric < self.FIP_TIERS["good"]:
            return "good"
        if metric < self.FIP_TIERS["average"]:
            return "average"
        if metric < self.FIP_TIERS["below_average"]:
            return "below_average"
        return "bad"

    def _score_recent_form(self, starts: list[dict]) -> float:
        if not starts:
            return 5.0
        scores = []
        for s in starts:
            er = self._to_float(s.get("er", s.get("ER", 0))) or 0
            ip_raw = s.get("ip", s.get("IP", "0"))
            ip = self._parse_ip(str(ip_raw))
            # Simple form score: 6 IP, 0 ER = 10; <4 IP or >3 ER = 2
            ip_score = min(ip / 6.0, 1.0) * 5
            er_score = max(0, 5 - er)
            scores.append(ip_score + er_score)
        return round(sum(scores) / len(scores), 2)

    def _detect_velocity_trend(self, game_log: list[dict]) -> str:
        # Requires velocity data in game log entries
        velos = [g.get("avg_velocity") for g in game_log if g.get("avg_velocity")]
        if len(velos) < 3:
            return "stable"
        trend = velos[-1] - velos[0]
        if trend > 1.0:
            return "up"
        if trend < -1.0:
            return "down"
        return "stable"

    def _add_notes(self, p: PitcherProfile) -> None:
        if p.bb_pct and p.bb_pct > 10:
            p.notes.append("High walk rate — control concern")
        if p.k_pct and p.k_pct > 28:
            p.notes.append("Elite strikeout pitcher")
        if p.barrel_pct_against and p.barrel_pct_against > 10:
            p.notes.append("Giving up hard contact — regression risk")
        if p.hard_hit_pct_against and p.hard_hit_pct_against > 40:
            p.notes.append("High hard-hit% allowed")
        if p.velocity_trend == "down":
            p.notes.append("Velocity declining — fatigue or injury risk")
        if p.era and p.fip and (p.era - p.fip) > 1.0:
            p.notes.append("ERA much higher than FIP — positive regression likely")
        if p.era and p.fip and (p.fip - p.era) > 1.0:
            p.notes.append("ERA much lower than FIP — negative regression risk")

    @staticmethod
    def _to_float(val: Any) -> float | None:
        try:
            return float(val)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _parse_ip(ip_str: str) -> float:
        try:
            if "." in ip_str:
                whole, frac = ip_str.split(".")
                return int(whole) + int(frac) / 3.0
            return float(ip_str)
        except (ValueError, TypeError):
            return 0.0
