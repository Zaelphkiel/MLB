"""RotoGrinders — confirmed lineups, DFS data, game totals, projected ownership."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

RG_BASE = "https://rotogrinders.com"
RG_API = "https://rotogrinders.com/api/v1"


class RotoGrindersCollector(BaseCollector):
    source_name = "rotogrinders"

    async def collect(self, **_: Any) -> dict:
        lineups = await self.get_lineups()
        return {"lineups": lineups}

    async def get_lineups(self) -> list[dict]:
        """MLB lineups with confirmation status, odds, total."""
        url = f"{RG_BASE}/lineups/mlb"
        soup = await self.get_soup(url)
        games = []
        for block in soup.find_all("div", {"class": "game-card"}):
            try:
                games.append(self._parse_game_card(block))
            except Exception as e:
                log.warning("rg_parse_error", error=str(e))
        log.info("rg_lineups_fetched", games=len(games))
        return games

    async def get_lineup_api(self) -> list[dict]:
        """Try JSON API endpoint for lineups."""
        url = f"{RG_API}/lineup/mlb"
        try:
            data = await self.get_json(url)
            return data if isinstance(data, list) else data.get("data", [])
        except Exception as e:
            log.warning("rg_api_failed", error=str(e))
            return []

    async def get_player_news(self) -> list[dict]:
        url = f"{RG_BASE}/player-news/mlb"
        soup = await self.get_soup(url)
        news = []
        for item in soup.find_all("article", {"class": "player-news-item"}):
            headline_el = item.find("h3")
            body_el = item.find("p")
            player_el = item.find("a", {"class": "player-link"})
            team_el = item.find("span", {"class": "team"})
            ts_el = item.find("time")
            news.append({
                "player_name": player_el.get_text(strip=True) if player_el else "",
                "team": team_el.get_text(strip=True) if team_el else "",
                "headline": headline_el.get_text(strip=True) if headline_el else "",
                "body": body_el.get_text(strip=True) if body_el else "",
                "timestamp": ts_el.get("datetime", "") if ts_el else "",
            })
        return news

    def _parse_game_card(self, div: Any) -> dict:
        teams_el = div.find_all("span", {"class": "team-name"})
        away = teams_el[0].get_text(strip=True) if teams_el else ""
        home = teams_el[1].get_text(strip=True) if len(teams_el) > 1 else ""
        total_el = div.find("span", {"class": "total"})
        time_el = div.find("span", {"class": "game-time"})
        confirmed_el = div.find("span", {"class": "confirmed"})
        away_players = self._parse_player_list(div, "away")
        home_players = self._parse_player_list(div, "home")
        return {
            "away_team": away,
            "home_team": home,
            "game_time": time_el.get_text(strip=True) if time_el else "",
            "game_total": total_el.get_text(strip=True) if total_el else "",
            "lineup_confirmed": bool(confirmed_el),
            "away_players": away_players,
            "home_players": home_players,
        }

    def _parse_player_list(self, div: Any, side: str) -> list[dict]:
        container = div.find("ul", {"class": f"{side}-lineup"})
        if not container:
            return []
        players = []
        for li in container.find_all("li"):
            name_el = li.find("a", {"class": "player-name"})
            pos_el = li.find("span", {"class": "position"})
            players.append({
                "name": name_el.get_text(strip=True) if name_el else "",
                "position": pos_el.get_text(strip=True) if pos_el else "",
            })
        return players
