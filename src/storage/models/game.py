from __future__ import annotations

import enum

from sqlalchemy import Integer, String, DateTime, Float, JSON, ForeignKey, Enum
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class GameStatus(str, enum.Enum):
    SCHEDULED = "Scheduled"
    WARMUP = "Warmup"
    IN_PROGRESS = "In Progress"
    FINAL = "Final"
    POSTPONED = "Postponed"
    SUSPENDED = "Suspended"
    CANCELLED = "Cancelled"


class Game(Base):
    __tablename__ = "games"

    game_pk: Mapped[int] = mapped_column(Integer, primary_key=True)
    game_date: Mapped[str] = mapped_column(String(30), index=True)
    status: Mapped[str] = mapped_column(String(30), default=GameStatus.SCHEDULED)

    home_team_id: Mapped[int] = mapped_column(Integer, index=True)
    home_team_name: Mapped[str] = mapped_column(String(100))
    away_team_id: Mapped[int] = mapped_column(Integer, index=True)
    away_team_name: Mapped[str] = mapped_column(String(100))

    home_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    away_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_runs: Mapped[int | None] = mapped_column(Integer, nullable=True)

    venue_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    venue_name: Mapped[str | None] = mapped_column(String(100), nullable=True)

    home_probable_pitcher_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    away_probable_pitcher_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    home_probable_pitcher_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    away_probable_pitcher_name: Mapped[str | None] = mapped_column(String(150), nullable=True)

    # Odds (latest)
    moneyline_home: Mapped[int | None] = mapped_column(Integer, nullable=True)
    moneyline_away: Mapped[int | None] = mapped_column(Integer, nullable=True)
    run_line: Mapped[float | None] = mapped_column(Float, nullable=True)
    total_line: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Raw API data
    raw_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    def __repr__(self) -> str:
        return f"<Game {self.game_pk}: {self.away_team_name} @ {self.home_team_name} ({self.game_date})>"
