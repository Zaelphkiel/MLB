"""RotoGrinders Weather — hourly forecast, wind, rain delay risk for MLB stadiums."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

RG_BASE = "https://rotogrinders.com"

# Stadium coordinates for weather lookups
STADIUM_COORDS = {
    "Fenway Park": (42.3467, -71.0972),
    "Yankee Stadium": (40.8296, -73.9262),
    "Wrigley Field": (41.9484, -87.6553),
    "Guaranteed Rate Field": (41.8299, -87.6338),
    "Oriole Park at Camden Yards": (39.2839, -76.6216),
    "Truist Park": (33.8907, -84.4677),
    "Chase Field": (33.4455, -112.0667),
    "Busch Stadium": (38.6226, -90.1928),
    "Globe Life Field": (32.7473, -97.0822),
    "American Family Field": (43.0280, -87.9712),
    "PNC Park": (40.4469, -80.0057),
    "Citizens Bank Park": (39.9057, -75.1665),
    "Coors Field": (39.7559, -104.9942),
    "Comerica Park": (42.3390, -83.0485),
    "Dodger Stadium": (34.0739, -118.2400),
    "Oracle Park": (37.7786, -122.3893),
    "Petco Park": (32.7073, -117.1566),
    "T-Mobile Park": (47.5914, -122.3325),
    "Minute Maid Park": (29.7572, -95.3555),
    "Great American Ball Park": (39.0979, -84.5082),
    "Progressive Field": (41.4962, -81.6852),
    "Target Field": (44.9817, -93.2781),
    "Kauffman Stadium": (39.0517, -94.4803),
    "Angel Stadium": (33.8003, -117.8827),
    "Tropicana Field": (27.7682, -82.6534),
    "Rogers Centre": (43.6414, -79.3894),
    "loanDepot park": (25.7781, -80.2197),
    "Nationals Park": (38.8730, -77.0074),
    "Oakland Coliseum": (37.7516, -122.2005),
    "Citi Field": (40.7571, -73.8458),
}


class RotoGrindersWeatherCollector(BaseCollector):
    source_name = "rotogrinders_weather"

    async def collect(self, **_: Any) -> list[dict]:
        return await self.get_weather()

    async def get_weather(self) -> list[dict]:
        """Scrape MLB weather page for all today's games."""
        url = f"{RG_BASE}/weather/mlb"
        soup = await self.get_soup(url)
        games = []
        for card in soup.find_all("div", {"class": "weather-card"}):
            try:
                games.append(self._parse_weather_card(card))
            except Exception as e:
                log.warning("rg_weather_parse_error", error=str(e))
        log.info("rg_weather_fetched", games=len(games))
        return games

    async def get_weather_api(self) -> list[dict]:
        """Try JSON API endpoint."""
        url = "https://rotogrinders.com/api/v1/weather/mlb"
        try:
            data = await self.get_json(url)
            return data if isinstance(data, list) else data.get("data", [])
        except Exception as e:
            log.warning("rg_weather_api_failed", error=str(e))
            return await self.get_weather()

    def _parse_weather_card(self, div: Any) -> dict:
        teams_el = div.find_all("span", {"class": "team"})
        away = teams_el[0].get_text(strip=True) if teams_el else ""
        home = teams_el[1].get_text(strip=True) if len(teams_el) > 1 else ""

        temp_el = div.find("span", {"class": "temp"})
        wind_el = div.find("span", {"class": "wind"})
        condition_el = div.find("span", {"class": "condition"})
        precip_el = div.find("span", {"class": "precipitation"})
        roof_el = div.find("span", {"class": "roof"})
        delay_el = div.find("span", {"class": "delay-risk"})

        return {
            "away_team": away,
            "home_team": home,
            "temperature_f": temp_el.get_text(strip=True) if temp_el else "",
            "wind": wind_el.get_text(strip=True) if wind_el else "",
            "condition": condition_el.get_text(strip=True) if condition_el else "",
            "precipitation_pct": precip_el.get_text(strip=True) if precip_el else "",
            "roof_status": roof_el.get_text(strip=True) if roof_el else "open",
            "rain_delay_risk": delay_el.get_text(strip=True) if delay_el else "low",
        }
