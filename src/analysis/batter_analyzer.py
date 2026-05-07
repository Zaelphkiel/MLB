"""Batter analysis: wRC+, xwOBA, platoon splits, recent form."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class BatterProfile:
    player_id: int
    name: str
    team: str
    bats: str  # L / R / S
    batting_order: int | None = None
    quality_tier: str = "average"  # elite / good / average / below_average / bad
    # Season stats
    avg: float | None = None
    obp: float | None = None
    slg: float | None = None
    ops: float | None = None
    woba: float | None = None
    wrc_plus: float | None = None
    iso: float | None = None
    k_pct: float | None = None
    bb_pct: float | None = None
    # Statcast
    xwoba: float | None = None
    barrel_pct: float | None = None
    hard_hit_pct: float | None = None
    exit_velocity: float | None = None
    # Splits
    vs_lhp: dict = field(default_factory=dict)
    vs_rhp: dict = field(default_factory=dict)
    platoon_advantage: bool | None = None  # True if favorable
    notes: list[str] = field(default_factory=list)


class BatterAnalyzer:

    WRC_TIERS = {"elite": 140, "good": 120, "average": 100, "below_average": 85}

    def analyze(self, stats: dict, splits: dict | None = None) -> BatterProfile:
        profile = BatterProfile(
            player_id=stats.get("player_id", 0),
            name=stats.get("player_name", stats.get("full_name", "")),
            team=stats.get("team", ""),
            bats=stats.get("bats", "R"),
            batting_order=stats.get("batting_order"),
            avg=self._to_float(stats.get("avg")),
            obp=self._to_float(stats.get("obp")),
            slg=self._to_float(stats.get("slg")),
            ops=self._to_float(stats.get("ops")),
            woba=self._to_float(stats.get("woba")),
            wrc_plus=self._to_float(stats.get("wrc_plus")),
            iso=self._to_float(stats.get("iso")),
            k_pct=self._to_float(stats.get("k_pct")),
            bb_pct=self._to_float(stats.get("bb_pct")),
            xwoba=self._to_float(stats.get("xwoba")),
            barrel_pct=self._to_float(stats.get("barrel_pct")),
            hard_hit_pct=self._to_float(stats.get("hard_hit_pct")),
            exit_velocity=self._to_float(stats.get("exit_velocity")),
        )
        if splits:
            profile.vs_lhp = splits.get("vsLHP", {})
            profile.vs_rhp = splits.get("vsRHP", {})
        profile.quality_tier = self._classify_quality(profile)
        self._add_notes(profile)
        return profile

    def compute_platoon_advantage(
        self, batter: BatterProfile, pitcher_throws: str
    ) -> dict:
        """Returns advantage score and key metrics for this matchup."""
        split = batter.vs_lhp if pitcher_throws == "L" else batter.vs_rhp
        wrc = self._to_float(split.get("wRC+")) or batter.wrc_plus
        woba_split = self._to_float(split.get("wOBA")) or batter.woba

        # Switch hitters have no platoon disadvantage
        if batter.bats == "S":
            advantage = True
            note = "Switch hitter — no platoon disadvantage"
        elif batter.bats == "L" and pitcher_throws == "L":
            advantage = False
            note = "LHB vs LHP — platoon disadvantage"
        elif batter.bats == "R" and pitcher_throws == "R":
            advantage = False
            note = "RHB vs RHP — platoon disadvantage"
        else:
            advantage = True
            note = "Platoon advantage"

        return {
            "batter": batter.name,
            "bats": batter.bats,
            "pitcher_throws": pitcher_throws,
            "platoon_advantage": advantage,
            "split_wrc_plus": wrc,
            "split_woba": woba_split,
            "note": note,
        }

    def _classify_quality(self, p: BatterProfile) -> str:
        metric = p.wrc_plus
        if metric is None:
            ops = p.ops
            if ops is None:
                return "unknown"
            metric = ops * 100 / 0.72  # rough conversion
        if metric >= self.WRC_TIERS["elite"]:
            return "elite"
        if metric >= self.WRC_TIERS["good"]:
            return "good"
        if metric >= self.WRC_TIERS["average"]:
            return "average"
        if metric >= self.WRC_TIERS["below_average"]:
            return "below_average"
        return "bad"

    def _add_notes(self, p: BatterProfile) -> None:
        if p.k_pct and p.k_pct > 28:
            p.notes.append("High strikeout rate — vulnerable to swing-and-miss stuff")
        if p.bb_pct and p.bb_pct > 12:
            p.notes.append("Patient hitter — draws walks")
        if p.barrel_pct and p.barrel_pct > 10:
            p.notes.append("Elite barrel rate — serious HR threat")
        if p.xwoba and p.woba and (p.xwoba - p.woba) > 0.030:
            p.notes.append("xwOBA >> wOBA — positive regression expected")
        if p.xwoba and p.woba and (p.woba - p.xwoba) > 0.030:
            p.notes.append("wOBA >> xwOBA — performance above expected, regression risk")

    @staticmethod
    def _to_float(val: Any) -> float | None:
        try:
            return float(val)
        except (TypeError, ValueError):
            return None
