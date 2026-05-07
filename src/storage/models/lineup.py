from __future__ import annotations

from sqlalchemy import Integer, String, Boolean, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime

from src.storage.database import Base


class Lineup(Base):
    __tablename__ = "lineups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_pk: Mapped[int] = mapped_column(Integer, index=True)
    team_id: Mapped[int] = mapped_column(Integer, index=True)
    side: Mapped[str] = mapped_column(String(5))  # home / away
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(50))  # mlb / rotowire / rotogrinders
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    raw_lineup: Mapped[dict] = mapped_column(JSON)


class LineupPlayer(Base):
    __tablename__ = "lineup_players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lineup_id: Mapped[int] = mapped_column(Integer, index=True)
    batting_order: Mapped[int] = mapped_column(Integer)
    player_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    player_name: Mapped[str] = mapped_column(String(150))
    position: Mapped[str | None] = mapped_column(String(10), nullable=True)
    bats: Mapped[str | None] = mapped_column(String(5), nullable=True)
