"""RotoWire — projected/confirmed lineups, starters, weather, umpires."""
from __future__ import annotations

from typing import Any

import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

RW_BASE = "https://www.rotowire.com"


class RotoWireCollector(BaseCollector):
    source_name = "rotowire"

    async def collect(self, **_: Any) -> dict:
        lineups = await self.get_lineups()
        return {"lineups": lineups}

    async def get_lineups(self) -> list[dict]:
        """Daily MLB lineups page — projected + confirmed batting orders."""
        url = f"{RW_BASE}/baseball/daily-lineups.php"
        soup = await self.get_soup(url)
        games = []
        for game_div in soup.find_all("div", {"class": "lineup"}):
            try:
                games.append(self._parse_game_block(game_div))
            except Exception as e:
                log.warning("rotowire_parse_error", error=str(e))
        log.info("rotowire_lineups_fetched", games=len(games))
        return games

    async def get_player_news(self, limit: int = 50) -> list[dict]:
        url = f"{RW_BASE}/baseball/news.php"
        soup = await self.get_soup(url)
        news = []
        for item in soup.find_all("div", {"class": "news-update"})[:limit]:
            title_el = item.find("a", {"class": "news-update__title"})
            body_el = item.find("div", {"class": "news-update__news"})
            analysis_el = item.find("div", {"class": "news-update__analysis"})
            player_el = item.find("a", {"class": "news-update__player-link"})
            team_el = item.find("span", {"class": "news-update__team"})
            timestamp_el = item.find("span", {"class": "news-update__timestamp"})
            news.append({
                "player_name": player_el.get_text(strip=True) if player_el else "",
                "team": team_el.get_text(strip=True) if team_el else "",
                "title": title_el.get_text(strip=True) if title_el else "",
                "body": body_el.get_text(strip=True) if body_el else "",
                "analysis": analysis_el.get_text(strip=True) if analysis_el else "",
                "timestamp": timestamp_el.get_text(strip=True) if timestamp_el else "",
            })
        log.info("rotowire_news_fetched", count=len(news))
        return news

    def _parse_game_block(self, div: Any) -> dict:
        header = div.find("div", {"class": "lineup__matchup"})
        teams = header.find_all("a") if header else []
        away_name = teams[0].get_text(strip=True) if teams else ""
        home_name = teams[1].get_text(strip=True) if len(teams) > 1 else ""

        time_el = div.find("div", {"class": "lineup__time"})
        status_el = div.find("div", {"class": "lineup__status"})

        away_lineup, home_lineup = self._extract_lineups(div)
        away_sp, home_sp = self._extract_pitchers(div)

        umpire_el = div.find("div", {"class": "lineup__umpire"})
        weather_el = div.find("div", {"class": "lineup__weather"})

        return {
            "away_team": away_name,
            "home_team": home_name,
            "game_time": time_el.get_text(strip=True) if time_el else "",
            "status": status_el.get_text(strip=True) if status_el else "",
            "away_lineup": away_lineup,
            "home_lineup": home_lineup,
            "away_starter": away_sp,
            "home_starter": home_sp,
            "umpire": umpire_el.get_text(strip=True) if umpire_el else "",
            "weather_note": weather_el.get_text(strip=True) if weather_el else "",
        }

    def _extract_lineups(self, div: Any) -> tuple[list[dict], list[dict]]:
        lineups = div.find_all("ul", {"class": "lineup__list"})
        away, home = [], []
        if len(lineups) >= 1:
            away = self._parse_lineup_list(lineups[0])
        if len(lineups) >= 2:
            home = self._parse_lineup_list(lineups[1])
        return away, home

    def _parse_lineup_list(self, ul: Any) -> list[dict]:
        players = []
        for i, li in enumerate(ul.find_all("li", {"class": "lineup__player"}), 1):
            name_el = li.find("a")
            pos_el = li.find("span", {"class": "lineup__pos"})
            hand_el = li.find("span", {"class": "lineup__bats"})
            players.append({
                "order": i,
                "name": name_el.get_text(strip=True) if name_el else "",
                "position": pos_el.get_text(strip=True) if pos_el else "",
                "bats": hand_el.get_text(strip=True) if hand_el else "",
            })
        return players

    def _extract_pitchers(self, div: Any) -> tuple[dict, dict]:
        sp_divs = div.find_all("div", {"class": "lineup__pitcher"})
        away_sp = home_sp = {}
        if sp_divs:
            away_sp = self._parse_pitcher_block(sp_divs[0])
        if len(sp_divs) > 1:
            home_sp = self._parse_pitcher_block(sp_divs[1])
        return away_sp, home_sp

    def _parse_pitcher_block(self, div: Any) -> dict:
        name_el = div.find("a")
        era_el = div.find("span", {"class": "lineup__pitcher-era"})
        hand_el = div.find("span", {"class": "lineup__pitcher-throws"})
        return {
            "name": name_el.get_text(strip=True) if name_el else "",
            "era": era_el.get_text(strip=True) if era_el else "",
            "throws": hand_el.get_text(strip=True) if hand_el else "",
        }
