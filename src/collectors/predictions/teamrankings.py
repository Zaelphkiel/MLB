"""TeamRankings — power ratings, win probability, team stats, trends."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

TR_BASE = "https://www.teamrankings.com/mlb"


class TeamRankingsCollector(BaseCollector):
    source_name = "teamrankings"

    async def collect(self, **_: Any) -> dict:
        picks = await self.get_picks()
        stats = await self.get_team_stats()
        return {"picks": picks, "team_stats": stats}

    async def get_picks(self) -> list[dict]:
        """Today's model predictions: ML, run line, totals."""
        url = f"{TR_BASE}/picks/"
        soup = await self.get_soup(url)
        picks = []
        for row in soup.find_all("tr", {"class": "odd"}) + soup.find_all("tr", {"class": "even"}):
            tds = row.find_all("td")
            if len(tds) < 5:
                continue
            picks.append({
                "source": "teamrankings",
                "game": tds[0].get_text(strip=True),
                "pick": tds[1].get_text(strip=True),
                "pick_type": tds[2].get_text(strip=True),
                "confidence": tds[3].get_text(strip=True),
                "predicted_score": tds[4].get_text(strip=True) if len(tds) > 4 else "",
            })
        log.info("teamrankings_picks_fetched", count=len(picks))
        return picks

    async def get_team_stats(self, stat: str = "runs-scored-per-game") -> list[dict]:
        url = f"{TR_BASE}/stat/{stat}"
        soup = await self.get_soup(url)
        rows = []
        table = soup.find("table", {"class": "tr-table"})
        if not table:
            return []
        headers = [th.get_text(strip=True).lower().replace(" ", "_")
                   for th in table.find("thead").find_all("th")]
        for tr in table.find("tbody").find_all("tr"):
            cells = [td.get_text(strip=True) for td in tr.find_all("td")]
            if cells:
                rows.append(dict(zip(headers, cells)))
        return rows

    async def get_win_probability(self) -> list[dict]:
        url = f"{TR_BASE}/win-probability/"
        soup = await self.get_soup(url)
        games = []
        for row in soup.find_all("tr")[1:]:
            tds = row.find_all("td")
            if len(tds) < 3:
                continue
            games.append({
                "source": "teamrankings",
                "game": tds[0].get_text(strip=True),
                "home_win_prob": tds[1].get_text(strip=True),
                "away_win_prob": tds[2].get_text(strip=True),
                "projected_total": tds[3].get_text(strip=True) if len(tds) > 3 else "",
            })
        return games

    async def get_trends(self, trend_type: str = "ats-trends") -> list[dict]:
        """ATS, totals, or moneyline trends."""
        url = f"{TR_BASE}/{trend_type}/"
        soup = await self.get_soup(url)
        trends = []
        for row in soup.find_all("tr")[1:]:
            tds = row.find_all("td")
            if len(tds) < 3:
                continue
            trends.append({
                "team": tds[0].get_text(strip=True),
                "record": tds[1].get_text(strip=True),
                "pct": tds[2].get_text(strip=True),
                "trend": trend_type,
            })
        return trends
