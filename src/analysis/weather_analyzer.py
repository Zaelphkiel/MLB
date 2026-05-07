"""Weather impact analysis for MLB games."""
from __future__ import annotations

from dataclasses import dataclass, field

# Stadiums with retractable or fixed domes
DOME_STADIUMS = {
    "Tropicana Field",  # fixed dome
    "Rogers Centre",    # retractable
    "Minute Maid Park", # retractable
    "Globe Life Field", # retractable
    "American Family Field",  # retractable
    "Chase Field",      # retractable
    "loanDepot park",   # retractable
    "T-Mobile Park",    # retractable
}

# Wind impact by direction relative to field orientation (simplified)
WIND_DIRECTION_IMPACT = {
    "out": +1.5,   # blowing out — boosts HR
    "in": -1.5,    # blowing in — suppresses HR
    "left": 0.5,
    "right": 0.5,
    "calm": 0.0,
}


@dataclass
class WeatherImpact:
    venue_name: str
    temperature_f: float | None = None
    wind_speed_mph: float | None = None
    wind_direction: str | None = None
    precipitation_pct: float | None = None
    condition: str | None = None
    is_dome: bool = False
    roof_closed: bool = False

    # Computed impact
    total_run_factor: float = 1.0    # > 1 = more runs, < 1 = fewer
    hr_factor: float = 1.0
    rain_delay_risk: str = "low"      # low / medium / high / very_high
    wind_impact: str = "neutral"      # favorable_hitters / favorable_pitchers / neutral
    notes: list[str] = field(default_factory=list)


class WeatherAnalyzer:

    def analyze(self, weather: dict, venue_name: str = "") -> WeatherImpact:
        impact = WeatherImpact(
            venue_name=venue_name,
            temperature_f=self._to_float(weather.get("temperature_f")),
            wind_speed_mph=self._parse_wind_speed(weather.get("wind", "")),
            wind_direction=self._parse_wind_direction(weather.get("wind", "")),
            precipitation_pct=self._to_float(weather.get("precipitation_pct")),
            condition=weather.get("condition", ""),
            is_dome=venue_name in DOME_STADIUMS,
        )
        roof = str(weather.get("roof_status", "open")).lower()
        impact.roof_closed = roof == "closed" or (impact.is_dome and "closed" in roof)

        if impact.roof_closed or impact.is_dome:
            impact.notes.append("Dome/closed roof — weather neutralized")
            return impact

        self._compute_temperature_impact(impact)
        self._compute_wind_impact(impact)
        self._compute_rain_risk(impact)
        self._finalize(impact)
        return impact

    def _compute_temperature_impact(self, impact: WeatherImpact) -> None:
        temp = impact.temperature_f
        if temp is None:
            return
        if temp >= 80:
            factor = 1.0 + (temp - 80) * 0.005   # hot air helps carry
            impact.total_run_factor *= factor
            impact.hr_factor *= factor
            if temp >= 85:
                impact.notes.append(f"Hot ({temp}°F) — ball carries well, hitter-friendly")
        elif temp <= 50:
            factor = 1.0 - (50 - temp) * 0.008
            impact.total_run_factor *= factor
            impact.hr_factor *= factor
            impact.notes.append(f"Cold ({temp}°F) — ball doesn't carry, pitcher-friendly")

    def _compute_wind_impact(self, impact: WeatherImpact) -> None:
        speed = impact.wind_speed_mph or 0
        direction = (impact.wind_direction or "").lower()
        if speed < 5:
            return
        base = WIND_DIRECTION_IMPACT.get(direction, 0.0)
        factor = 1.0 + (base * speed / 15.0)
        impact.hr_factor *= factor
        impact.total_run_factor *= max(0.85, min(1.15, factor))
        if speed >= 15:
            if "out" in direction:
                impact.wind_impact = "favorable_hitters"
                impact.notes.append(f"Wind blowing out at {speed} mph — HR park today")
            elif "in" in direction:
                impact.wind_impact = "favorable_pitchers"
                impact.notes.append(f"Wind blowing in at {speed} mph — suppressed offense")
            else:
                impact.notes.append(f"Strong crosswind {speed} mph — unpredictable")
        elif speed >= 10 and "out" in direction:
            impact.notes.append(f"Moderate wind out ({speed} mph) — slight HR boost")

    def _compute_rain_risk(self, impact: WeatherImpact) -> None:
        pct = impact.precipitation_pct or 0
        condition = (impact.condition or "").lower()
        has_rain_word = any(w in condition for w in ["rain", "storm", "shower", "thunder"])

        if pct >= 60 or (has_rain_word and pct >= 30):
            impact.rain_delay_risk = "very_high"
            impact.notes.append("High rain risk — possible delay/postponement")
        elif pct >= 40 or has_rain_word:
            impact.rain_delay_risk = "high"
            impact.notes.append("Rain possible — monitor bullpen scenario")
        elif pct >= 20:
            impact.rain_delay_risk = "medium"
        else:
            impact.rain_delay_risk = "low"

    def _finalize(self, impact: WeatherImpact) -> None:
        factor = impact.total_run_factor
        if factor > 1.05:
            impact.wind_impact = "favorable_hitters"
        elif factor < 0.95:
            impact.wind_impact = "favorable_pitchers"

    def _parse_wind_speed(self, wind_str: str) -> float | None:
        import re
        m = re.search(r"(\d+(?:\.\d+)?)\s*mph", str(wind_str), re.IGNORECASE)
        if m:
            return float(m.group(1))
        try:
            return float(wind_str)
        except (ValueError, TypeError):
            return None

    def _parse_wind_direction(self, wind_str: str) -> str:
        w = str(wind_str).lower()
        for key in ("out", "in", "left", "right", "calm"):
            if key in w:
                return key
        return "unknown"

    @staticmethod
    def _to_float(val: object) -> float | None:
        try:
            return float(val)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
