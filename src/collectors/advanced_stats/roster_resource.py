"""RosterResource (FanGraphs) — depth charts, IL, bullpen roles, minor league options."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

RR_BASE = "https://www.fangraphs.com/roster-resource"


# Maps FanGraphs team abbreviation -> RosterResource URL slug
TEAM_SLUGS = {
    "ARI": "arizona-diamondbacks", "ATL": "atlanta-braves", "BAL": "baltimore-orioles",
    "BOS": "boston-red-sox", "CHC": "chicago-cubs", "CHW": "chicago-white-sox",
    "CIN": "cincinnati-reds", "CLE": "cleveland-guardians", "COL": "colorado-rockies",
    "DET": "detroit-tigers", "HOU": "houston-astros", "KC": "kansas-city-royals",
    "LAA": "los-angeles-angels", "LAD": "los-angeles-dodgers", "MIA": "miami-marlins",
    "MIL": "milwaukee-brewers", "MIN": "minnesota-twins", "NYM": "new-york-mets",
    "NYY": "new-york-yankees", "OAK": "athletics", "PHI": "philadelphia-phillies",
    "PIT": "pittsburgh-pirates", "SD": "san-diego-padres", "SF": "san-francisco-giants",
    "SEA": "seattle-mariners", "STL": "st-louis-cardinals", "TB": "tampa-bay-rays",
    "TEX": "texas-rangers", "TOR": "toronto-blue-jays", "WSH": "washington-nationals",
}


class RosterResourceCollector(BaseCollector):
    source_name = "roster_resource"

    async def collect(self, **_: Any) -> dict:
        depth_charts = await self.get_all_depth_charts()
        injuries = await self.get_injury_report()
        return {"depth_charts": depth_charts, "injuries": injuries}

    async def get_injury_report(self) -> list[dict]:
        """Full injury dashboard from RosterResource."""
        url = f"{RR_BASE}/injury-report"
        soup = await self.get_soup(url)
        rows = []
        table = soup.find("table", {"id": "InjuryBoard"}) or soup.find("div", {"class": "injury"})
        if not table:
            # Try JSON endpoint
            data = await self.get_json(f"{RR_BASE}/json/injury-report")
            return data if isinstance(data, list) else []

        for tr in table.find_all("tr")[1:]:
            tds = tr.find_all("td")
            if len(tds) < 4:
                continue
            rows.append({
                "player_name": tds[0].get_text(strip=True),
                "team": tds[1].get_text(strip=True),
                "position": tds[2].get_text(strip=True),
                "status": tds[3].get_text(strip=True),
                "injury": tds[4].get_text(strip=True) if len(tds) > 4 else "",
                "return_date": tds[5].get_text(strip=True) if len(tds) > 5 else "",
            })
        log.info("rr_injuries_fetched", count=len(rows))
        return rows

    async def get_all_depth_charts(self) -> dict[str, dict]:
        """Depth charts for all 30 teams."""
        url = "https://www.fangraphs.com/api/depth-charts/roster"
        data = await self.get_json(url)
        return data if isinstance(data, dict) else {}

    async def get_team_depth_chart(self, team_abbr: str) -> dict:
        slug = TEAM_SLUGS.get(team_abbr.upper(), "")
        if not slug:
            return {}
        url = f"{RR_BASE}/{slug}"
        soup = await self.get_soup(url)
        result: dict = {
            "rotation": [],
            "bullpen": [],
            "lineup": [],
            "bench": [],
            "il": [],
        }
        # Parse rotation
        rotation_div = soup.find("div", {"class": "rotation"})
        if rotation_div:
            for row in rotation_div.find_all("div", {"class": "player-row"}):
                result["rotation"].append({
                    "name": row.get_text(strip=True),
                    "slot": row.get("data-slot", ""),
                })
        # Parse bullpen roles
        bullpen_div = soup.find("div", {"class": "bullpen"})
        if bullpen_div:
            for row in bullpen_div.find_all("div", {"class": "player-row"}):
                result["bullpen"].append({
                    "name": row.get_text(strip=True),
                    "role": row.get("data-role", ""),
                })
        return result
