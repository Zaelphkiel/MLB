"""Pickswise — daily expert predictions: ML, run line, totals, parlays."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

PW_BASE = "https://www.pickswise.com/baseball/mlb"


class PickswiseCollector(BaseCollector):
    source_name = "pickswise"

    async def collect(self, **_: Any) -> list[dict]:
        return await self.get_picks()

    async def get_picks(self) -> list[dict]:
        url = f"{PW_BASE}/picks/"
        soup = await self.get_soup(url)
        picks = []
        for card in soup.find_all("div", {"class": "picks-card"}):
            try:
                picks.append(self._parse_pick_card(card))
            except Exception as e:
                log.warning("pickswise_parse_error", error=str(e))
        log.info("pickswise_picks_fetched", count=len(picks))
        return picks

    async def get_predictions(self) -> list[dict]:
        url = f"{PW_BASE}/predictions/"
        soup = await self.get_soup(url)
        preds = []
        for card in soup.find_all("div", {"class": "prediction-card"}):
            try:
                game_el = card.find("span", {"class": "game-matchup"})
                pred_el = card.find("span", {"class": "prediction"})
                odds_el = card.find("span", {"class": "odds"})
                confidence_el = card.find("span", {"class": "confidence"})
                analysis_el = card.find("p", {"class": "analysis"})
                preds.append({
                    "source": "pickswise",
                    "game": game_el.get_text(strip=True) if game_el else "",
                    "prediction": pred_el.get_text(strip=True) if pred_el else "",
                    "odds": odds_el.get_text(strip=True) if odds_el else "",
                    "confidence": confidence_el.get_text(strip=True) if confidence_el else "",
                    "analysis": analysis_el.get_text(strip=True) if analysis_el else "",
                })
            except Exception as e:
                log.warning("pickswise_pred_parse_error", error=str(e))
        return preds

    async def get_todays_best_bets(self) -> list[dict]:
        url = f"{PW_BASE}/best-bets/"
        soup = await self.get_soup(url)
        bets = []
        for item in soup.find_all("div", {"class": "best-bet"}):
            game_el = item.find("span", {"class": "matchup"})
            bet_el = item.find("span", {"class": "bet-type"})
            pick_el = item.find("span", {"class": "pick"})
            odds_el = item.find("span", {"class": "odds"})
            bets.append({
                "source": "pickswise",
                "game": game_el.get_text(strip=True) if game_el else "",
                "bet_type": bet_el.get_text(strip=True) if bet_el else "",
                "pick": pick_el.get_text(strip=True) if pick_el else "",
                "odds": odds_el.get_text(strip=True) if odds_el else "",
            })
        return bets

    def _parse_pick_card(self, card: Any) -> dict:
        game_el = card.find("span", {"class": "game"}) or card.find("h3")
        pick_el = card.find("span", {"class": "pick"})
        type_el = card.find("span", {"class": "bet-type"})
        odds_el = card.find("span", {"class": "odds"})
        analysis_el = card.find("p")
        return {
            "source": "pickswise",
            "game": game_el.get_text(strip=True) if game_el else "",
            "pick": pick_el.get_text(strip=True) if pick_el else "",
            "bet_type": type_el.get_text(strip=True) if type_el else "",
            "odds": odds_el.get_text(strip=True) if odds_el else "",
            "analysis": analysis_el.get_text(strip=True) if analysis_el else "",
        }
