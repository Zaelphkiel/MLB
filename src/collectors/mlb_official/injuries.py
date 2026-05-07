"""MLB Stats API — injuries, IL stints, day-to-day statuses."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

MLB_API = "https://statsapi.mlb.com/api/v1"


class InjuriesCollector(BaseCollector):
    source_name = "mlb_injuries"

    async def collect(self, **_: Any) -> list[dict]:
        return await self.get_all_injuries()

    async def get_all_injuries(self) -> list[dict]:
        """Collect IL/injury data across all 30 MLB teams."""
        teams = await self._get_all_team_ids()
        all_injuries: list[dict] = []
        for team_id in teams:
            injuries = await self.get_team_injuries(team_id)
            all_injuries.extend(injuries)
        log.info("injuries_fetched", total=len(all_injuries))
        return all_injuries

    async def get_team_injuries(self, team_id: int) -> list[dict]:
        url = f"{MLB_API}/teams/{team_id}/roster"
        injured = []
        for roster_type in ("injuredList", "active"):
            data = await self.get_json(url, params={"rosterType": roster_type})
            for p in data.get("roster", []):
                status = p.get("status", "")
                if roster_type == "injuredList" or "IL" in status or "Day-to-Day" in status:
                    injured.append({
                        "team_id": team_id,
                        "player_id": p.get("person", {}).get("id"),
                        "player_name": p.get("person", {}).get("fullName"),
                        "position": p.get("position", {}).get("abbreviation"),
                        "status": status,
                        "jersey_number": p.get("jerseyNumber"),
                    })
        return injured

    async def get_transaction_injuries(self, team_id: int, days_back: int = 7) -> list[dict]:
        """Transactions show IL placements with specific dates."""
        from datetime import date, timedelta

        start = (date.today() - timedelta(days=days_back)).strftime("%Y-%m-%d")
        end = date.today().strftime("%Y-%m-%d")
        url = f"{MLB_API}/transactions"
        params = {
            "teamId": team_id,
            "startDate": start,
            "endDate": end,
        }
        data = await self.get_json(url, params=params)
        transactions = data.get("transactions", [])
        return [
            {
                "team_id": team_id,
                "player_id": t.get("person", {}).get("id"),
                "player_name": t.get("person", {}).get("fullName"),
                "type": t.get("typeDesc"),
                "description": t.get("description"),
                "date": t.get("date"),
                "effective_date": t.get("effectiveDate"),
                "resolution_date": t.get("resolutionDate"),
            }
            for t in transactions
            if "IL" in t.get("typeDesc", "") or "Injured" in t.get("typeDesc", "")
        ]

    async def _get_all_team_ids(self) -> list[int]:
        url = f"{MLB_API}/teams"
        data = await self.get_json(url, params={"sportId": 1})
        return [t["id"] for t in data.get("teams", [])]
