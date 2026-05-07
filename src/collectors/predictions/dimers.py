"""Dimers — win probability, score projections, moneyline/run line/totals."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

DIMERS_BASE = "https://www.dimers.com/bet-hub/mlb"


class DimersCollector(BaseCollector):
    source_name = "dimers"

    async def collect(self, **_: Any) -> list[dict]:
        return await self.get_predictions()

    async def get_predictions(self) -> list[dict]:
        """Today's MLB predictions: win %, projected score, best bets."""
        url = f"{DIMERS_BASE}/schedule"
        soup = await self.get_soup(url)
        games = []
        for card in soup.find_all("div", {"class": "game-card"}):
            try:
                games.append(self._parse_game_card(card))
            except Exception as e:
                log.warning("dimers_parse_error", error=str(e))
        log.info("dimers_predictions_fetched", games=len(games))
        return games

    async def get_best_bets(self) -> list[dict]:
        url = f"{DIMERS_BASE}/best-bets"
        soup = await self.get_soup(url)
        bets = []
        for item in soup.find_all("div", {"class": "best-bet-item"}):
            game_el = item.find("span", {"class": "game"})
            bet_el = item.find("span", {"class": "bet"})
            edge_el = item.find("span", {"class": "edge"})
            odds_el = item.find("span", {"class": "odds"})
            bets.append({
                "source": "dimers",
                "game": game_el.get_text(strip=True) if game_el else "",
                "bet": bet_el.get_text(strip=True) if bet_el else "",
                "edge": edge_el.get_text(strip=True) if edge_el else "",
                "odds": odds_el.get_text(strip=True) if odds_el else "",
            })
        return bets

    def _parse_game_card(self, card: Any) -> dict:
        teams = card.find_all("span", {"class": "team-name"})
        away = teams[0].get_text(strip=True) if teams else ""
        home = teams[1].get_text(strip=True) if len(teams) > 1 else ""
        away_prob_el = card.find("span", {"class": "away-win-prob"})
        home_prob_el = card.find("span", {"class": "home-win-prob"})
        total_el = card.find("span", {"class": "projected-total"})
        score_el = card.find("span", {"class": "projected-score"})
        best_bet_el = card.find("div", {"class": "best-bet"})
        return {
            "source": "dimers",
            "away_team": away,
            "home_team": home,
            "away_win_probability": away_prob_el.get_text(strip=True) if away_prob_el else "",
            "home_win_probability": home_prob_el.get_text(strip=True) if home_prob_el else "",
            "projected_total": total_el.get_text(strip=True) if total_el else "",
            "projected_score": score_el.get_text(strip=True) if score_el else "",
            "best_bet": best_bet_el.get_text(strip=True) if best_bet_el else "",
        }
