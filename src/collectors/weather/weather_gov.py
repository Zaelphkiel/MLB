"""Weather.gov — official US weather forecasts for stadium locations."""
from __future__ import annotations

import math
from typing import Any

import structlog

from src.collectors.base import BaseCollector
from src.collectors.weather.rotogrinders_weather import STADIUM_COORDS

log = structlog.get_logger()

NWS_API = "https://api.weather.gov"


class WeatherGovCollector(BaseCollector):
    source_name = "weather_gov"

    async def collect(self, **_: Any) -> dict[str, dict]:
        results = {}
        for stadium, (lat, lon) in STADIUM_COORDS.items():
            try:
                forecast = await self.get_forecast(lat, lon)
                results[stadium] = forecast
            except Exception as e:
                log.warning("weather_gov_fetch_failed", stadium=stadium, error=str(e))
        return results

    async def get_forecast(self, lat: float, lon: float) -> dict:
        """Get NWS hourly forecast for coordinates."""
        # Step 1: get grid point
        points_url = f"{NWS_API}/points/{lat:.4f},{lon:.4f}"
        points_data = await self.get_json(points_url)
        props = points_data.get("properties", {})
        forecast_hourly_url = props.get("forecastHourly")
        forecast_url = props.get("forecast")
        office = props.get("cwa", "")
        city = props.get("relativeLocation", {}).get("properties", {}).get("city", "")

        if not forecast_hourly_url:
            return {"error": "no forecast URL"}

        # Step 2: get hourly forecast
        hourly = await self.get_json(forecast_hourly_url)
        periods = hourly.get("properties", {}).get("periods", [])

        return {
            "city": city,
            "office": office,
            "hourly": [self._parse_period(p) for p in periods[:12]],  # next 12 hours
            "current": self._parse_period(periods[0]) if periods else {},
        }

    async def get_stadium_forecast(self, stadium_name: str) -> dict | None:
        coords = STADIUM_COORDS.get(stadium_name)
        if not coords:
            log.warning("stadium_not_found", stadium=stadium_name)
            return None
        return await self.get_forecast(*coords)

    async def check_rain_risk(self, lat: float, lon: float, hours_ahead: int = 4) -> dict:
        """Check precipitation probability over next N hours."""
        forecast = await self.get_forecast(lat, lon)
        hourly = forecast.get("hourly", [])[:hours_ahead]
        max_precip_pct = max((p.get("precipitation_probability", 0) for p in hourly), default=0)
        has_rain = any(
            any(kw in p.get("short_forecast", "").lower() for kw in ["rain", "storm", "shower"])
            for p in hourly
        )
        return {
            "max_precipitation_probability": max_precip_pct,
            "has_precipitation_risk": has_rain or max_precip_pct >= 30,
            "hours_checked": len(hourly),
            "details": hourly,
        }

    def _parse_period(self, period: dict) -> dict:
        return {
            "start_time": period.get("startTime", ""),
            "end_time": period.get("endTime", ""),
            "temperature_f": period.get("temperature"),
            "temperature_unit": period.get("temperatureUnit", "F"),
            "wind_speed": period.get("windSpeed", ""),
            "wind_direction": period.get("windDirection", ""),
            "short_forecast": period.get("shortForecast", ""),
            "detailed_forecast": period.get("detailedForecast", ""),
            "precipitation_probability": period.get("probabilityOfPrecipitation", {}).get("value", 0),
            "humidity": period.get("relativeHumidity", {}).get("value"),
            "is_daytime": period.get("isDaytime", True),
        }
