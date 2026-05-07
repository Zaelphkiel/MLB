"""MLB Stats API — roster transactions (IL, recalls, options, DFA, trades)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

MLB_API = "https://statsapi.mlb.com/api/v1"


class TransactionsCollector(BaseCollector):
    source_name = "mlb_transactions"

    async def collect(self, days_back: int = 3, **_: Any) -> list[dict]:
        return await self.get_recent_transactions(days_back)

    async def get_recent_transactions(self, days_back: int = 3) -> list[dict]:
        start = (date.today() - timedelta(days=days_back)).strftime("%Y-%m-%d")
        end = date.today().strftime("%Y-%m-%d")
        url = f"{MLB_API}/transactions"
        data = await self.get_json(url, params={"startDate": start, "endDate": end, "sportId": 1})
        transactions = [
            self._parse_transaction(t) for t in data.get("transactions", [])
        ]
        log.info("transactions_fetched", days_back=days_back, count=len(transactions))
        return transactions

    async def get_team_transactions(
        self, team_id: int, start_date: date | None = None, end_date: date | None = None
    ) -> list[dict]:
        end = end_date or date.today()
        start = start_date or (end - timedelta(days=7))
        url = f"{MLB_API}/transactions"
        params = {
            "teamId": team_id,
            "startDate": start.strftime("%Y-%m-%d"),
            "endDate": end.strftime("%Y-%m-%d"),
        }
        data = await self.get_json(url, params=params)
        return [self._parse_transaction(t) for t in data.get("transactions", [])]

    def _parse_transaction(self, t: dict) -> dict:
        return {
            "id": t.get("id"),
            "type_code": t.get("typeCode"),
            "type_desc": t.get("typeDesc"),
            "description": t.get("description"),
            "date": t.get("date"),
            "effective_date": t.get("effectiveDate"),
            "resolution_date": t.get("resolutionDate"),
            "player_id": t.get("person", {}).get("id"),
            "player_name": t.get("person", {}).get("fullName"),
            "from_team_id": t.get("fromTeam", {}).get("id") if t.get("fromTeam") else None,
            "from_team_name": t.get("fromTeam", {}).get("name") if t.get("fromTeam") else None,
            "to_team_id": t.get("toTeam", {}).get("id") if t.get("toTeam") else None,
            "to_team_name": t.get("toTeam", {}).get("name") if t.get("toTeam") else None,
            # Classify for quick filtering
            "is_il": "IL" in t.get("typeDesc", "") or "Injured" in t.get("typeDesc", ""),
            "is_recall": "Recall" in t.get("typeDesc", "") or "Activation" in t.get("typeDesc", ""),
            "is_dfa": "DFA" in t.get("typeDesc", ""),
            "is_trade": "Trade" in t.get("typeDesc", ""),
        }
