"""CLI for manual data collection and analysis runs."""
from __future__ import annotations

from datetime import date
from typing import Optional

import asyncio
import typer
from rich.console import Console
from rich.table import Table
import structlog

app = typer.Typer(help="MLB Analysis CLI")
console = Console()
log = structlog.get_logger()


def run(coro):
    return asyncio.run(coro)


@app.command()
def schedule(
    game_date: Optional[str] = typer.Argument(None, help="Date YYYY-MM-DD (default: today)")
):
    """Fetch and display today's MLB schedule."""
    from src.collectors.mlb_official import ScheduleCollector

    async def _run():
        d = date.fromisoformat(game_date) if game_date else date.today()
        async with ScheduleCollector() as col:
            games = await col.get_schedule(d)
        table = Table(title=f"MLB Schedule — {d}", show_lines=True)
        table.add_column("Game PK", style="dim")
        table.add_column("Away")
        table.add_column("Home")
        table.add_column("Time")
        table.add_column("Status")
        table.add_column("Away SP")
        table.add_column("Home SP")
        for g in games:
            away_sp = (g.get("away_probable_pitcher") or {}).get("full_name", "TBD")
            home_sp = (g.get("home_probable_pitcher") or {}).get("full_name", "TBD")
            table.add_row(
                str(g.get("game_pk", "")),
                g.get("away_team_name", ""),
                g.get("home_team_name", ""),
                g.get("game_date", "")[-8:],
                g.get("status", ""),
                away_sp,
                home_sp,
            )
        console.print(table)

    run(_run())


@app.command()
def analyze(
    game_pk: int = typer.Argument(..., help="Game PK to analyze"),
):
    """Run full matchup analysis for a game."""
    from src.collectors.mlb_official import ScheduleCollector
    from src.analysis import MatchupAnalyzer, ReportGenerator

    async def _run():
        async with ScheduleCollector() as col:
            game = await col.get_game_detail(game_pk)
        a = MatchupAnalyzer()
        r = ReportGenerator()
        verdict = a.analyze(game)
        console.print(r.generate_text(verdict))

    run(_run())


@app.command()
def weather(stadium: Optional[str] = typer.Argument(None)):
    """Show weather for all stadiums or a specific one."""
    from src.collectors.weather import WeatherGovCollector, RotoGrindersWeatherCollector

    async def _run():
        if stadium:
            async with WeatherGovCollector() as col:
                data = await col.get_stadium_forecast(stadium)
                console.print_json(data=data)
        else:
            async with RotoGrindersWeatherCollector() as col:
                games = await col.get_weather()
            table = Table(title="MLB Weather Today", show_lines=True)
            table.add_column("Away")
            table.add_column("Home")
            table.add_column("Temp")
            table.add_column("Wind")
            table.add_column("Rain%")
            table.add_column("Roof")
            table.add_column("Delay Risk")
            for g in games:
                table.add_row(
                    g.get("away_team", ""),
                    g.get("home_team", ""),
                    g.get("temperature_f", ""),
                    g.get("wind", ""),
                    g.get("precipitation_pct", ""),
                    g.get("roof_status", ""),
                    g.get("rain_delay_risk", ""),
                )
            console.print(table)

    run(_run())


@app.command()
def news(limit: int = typer.Option(20, help="Number of news items to show")):
    """Latest player news from all sources."""
    from src.collectors.lineups_news import RotoworldCollector

    async def _run():
        async with RotoworldCollector() as col:
            items = await col.get_player_news(limit)
        table = Table(title=f"Player News (latest {limit})", show_lines=True)
        table.add_column("Player", style="bold")
        table.add_column("Team")
        table.add_column("Headline")
        table.add_column("Time")
        for item in items:
            table.add_row(
                item.get("player_name", ""),
                item.get("team", ""),
                item.get("headline", "")[:80],
                item.get("timestamp", "")[:16],
            )
        console.print(table)

    run(_run())


@app.command()
def daily(
    game_date: Optional[str] = typer.Argument(None),
    text: bool = typer.Option(False, "--text", help="Print full text reports"),
):
    """Run full analysis for all games on a date."""
    from src.collectors.mlb_official import ScheduleCollector
    from src.analysis import MatchupAnalyzer, ReportGenerator

    async def _run():
        d = date.fromisoformat(game_date) if game_date else date.today()
        async with ScheduleCollector() as col:
            games = await col.get_schedule(d)
        a = MatchupAnalyzer()
        r = ReportGenerator()
        for game in games:
            verdict = a.analyze(game)
            if text:
                console.print(r.generate_text(verdict))
            else:
                console.print(f"[bold]{verdict.summary}[/bold]")

    run(_run())


if __name__ == "__main__":
    app()
