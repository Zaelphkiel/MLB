from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String, Float, DateTime, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class PitcherStats(Base):
    __tablename__ = "pitcher_stats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(Integer, index=True)
    player_name: Mapped[str] = mapped_column(String(150))
    team_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    season: Mapped[int] = mapped_column(Integer, index=True)
    source: Mapped[str] = mapped_column(String(30))  # mlb / fangraphs / savant
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    is_starter: Mapped[bool] = mapped_column(Boolean, default=True)

    # Classic stats
    era: Mapped[float | None] = mapped_column(Float, nullable=True)
    whip: Mapped[float | None] = mapped_column(Float, nullable=True)
    ip: Mapped[float | None] = mapped_column(Float, nullable=True)
    wins: Mapped[int | None] = mapped_column(Integer, nullable=True)
    losses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    saves: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strikeouts: Mapped[int | None] = mapped_column(Integer, nullable=True)
    walks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hr_allowed: Mapped[int | None] = mapped_column(Integer, nullable=True)
    games: Mapped[int | None] = mapped_column(Integer, nullable=True)
    games_started: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Advanced (FanGraphs)
    fip: Mapped[float | None] = mapped_column(Float, nullable=True)
    xfip: Mapped[float | None] = mapped_column(Float, nullable=True)
    siera: Mapped[float | None] = mapped_column(Float, nullable=True)
    war: Mapped[float | None] = mapped_column(Float, nullable=True)
    k_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    bb_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    k_bb_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    hr9: Mapped[float | None] = mapped_column(Float, nullable=True)
    lob_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    swstr_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    csw_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Statcast
    xera: Mapped[float | None] = mapped_column(Float, nullable=True)
    barrel_pct_against: Mapped[float | None] = mapped_column(Float, nullable=True)
    hard_hit_pct_against: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_velocity_against: Mapped[float | None] = mapped_column(Float, nullable=True)
    xwoba_against: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Raw data blob
    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)
