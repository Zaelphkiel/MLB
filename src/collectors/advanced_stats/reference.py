"""Baseball-Reference — game logs, splits, box scores, H2H history."""
from __future__ import annotations

import io
from datetime import date
from typing import Any

import pandas as pd
import structlog

from src.collectors.base import BaseCollector

log = structlog.get_logger()

BR_BASE = "https://www.baseball-reference.com"


class BaseballReferenceCollector(BaseCollector):
    source_name = "baseball_reference"

    async def collect(self, **_: Any) -> dict:
        return {}

    async def get_team_game_log(self, team_abbr: str, season: int = 2025) -> list[dict]:
        """Game log for a team: results, runs, opponent, pitcher."""
        url = f"{BR_BASE}/teams/{team_abbr}/{season}-schedule-scores.shtml"
        soup = await self.get_soup(url)
        table = soup.find("table", {"id": "team_schedule"})
        if not table:
            log.warning("no_team_gamelog", team=team_abbr, season=season)
            return []
        rows = []
        for tr in table.find("tbody").find_all("tr"):
            if "thead" in tr.get("class", []):
                continue
            tds = tr.find_all("td")
            if not tds:
                continue
            cells = {td.get("data-stat"): td.get_text(strip=True) for td in tds}
            rows.append({
                "date": cells.get("date_game", ""),
                "home_away": cells.get("homeORvis", ""),
                "opponent": cells.get("opp", ""),
                "result": cells.get("game_result", ""),
                "runs": cells.get("R", ""),
                "runs_allowed": cells.get("RA", ""),
                "innings": cells.get("innings_game", ""),
                "win_loss": cells.get("win_loss_record", ""),
                "pitcher_win": cells.get("winning_pitcher", ""),
                "pitcher_loss": cells.get("losing_pitcher", ""),
                "save": cells.get("saving_pitcher", ""),
            })
        log.info("team_gamelog_fetched", team=team_abbr, games=len(rows))
        return rows

    async def get_pitcher_game_log(self, br_player_id: str, season: int = 2025) -> list[dict]:
        """Last N starts/appearances from BR game log page."""
        url = f"{BR_BASE}/players/{br_player_id[0]}/{br_player_id}/pitching_gamelogs/{season}/"
        soup = await self.get_soup(url)
        table = soup.find("table", {"id": "pitching_gamelogs"})
        if not table:
            return []
        rows = []
        for tr in table.find("tbody").find_all("tr"):
            if "thead" in tr.get("class", []):
                continue
            tds = tr.find_all("td")
            if not tds:
                continue
            cells = {td.get("data-stat"): td.get_text(strip=True) for td in tds}
            rows.append({
                "date": cells.get("date_game", ""),
                "team": cells.get("team_ID", ""),
                "home_away": cells.get("game_location", ""),
                "opp": cells.get("opp_ID", ""),
                "result": cells.get("game_result", ""),
                "ip": cells.get("IP", ""),
                "h": cells.get("H", ""),
                "r": cells.get("R", ""),
                "er": cells.get("ER", ""),
                "bb": cells.get("BB", ""),
                "so": cells.get("SO", ""),
                "hr": cells.get("HR", ""),
                "era": cells.get("earned_run_avg", ""),
                "pitches": cells.get("pitches", ""),
                "strikes": cells.get("strikes_total", ""),
            })
        return rows

    async def get_head_to_head(
        self, team_abbr_home: str, team_abbr_away: str, seasons: int = 3
    ) -> list[dict]:
        """Recent H2H games between two teams."""
        current_year = date.today().year
        all_games = []
        for season in range(current_year - seasons + 1, current_year + 1):
            log = await self.get_team_game_log(team_abbr_home, season)
            h2h = [g for g in log if g.get("opponent") == team_abbr_away]
            all_games.extend(h2h)
        return all_games

    async def get_splits_csv(
        self, player_id: str, split: str = "vs_LHP", season: int = 2025
    ) -> list[dict]:
        """Download splits as CSV using BR's export feature."""
        url = f"{BR_BASE}/players/{player_id[0]}/{player_id}/splits/{season}/batting/"
        soup = await self.get_soup(url)
        # Find the specific split table
        table = soup.find("table", {"id": f"splits{season}batting"})
        if not table:
            return []
        rows = []
        for tr in table.find("tbody").find_all("tr"):
            tds = tr.find_all("td")
            if not tds:
                continue
            cells = {td.get("data-stat"): td.get_text(strip=True) for td in tds}
            split_label = tr.find("th")
            rows.append({
                "split": split_label.get_text(strip=True) if split_label else "",
                **cells,
            })
        return rows
