from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String, Float, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class BatterStats(Base):
    __tablename__ = "batter_stats"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    player_id: Mapped[int] = mapped_column(Integer, index=True)
    player_name: Mapped[str] = mapped_column(String(150))
    team_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    season: Mapped[int] = mapped_column(Integer, index=True)
    split: Mapped[str] = mapped_column(String(30), default="season")  # season | vsLHP | vsRHP | home | away | last14 | last30
    source: Mapped[str] = mapped_column(String(30))
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Classic stats
    avg: Mapped[float | None] = mapped_column(Float, nullable=True)
    obp: Mapped[float | None] = mapped_column(Float, nullable=True)
    slg: Mapped[float | None] = mapped_column(Float, nullable=True)
    ops: Mapped[float | None] = mapped_column(Float, nullable=True)
    hr: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rbi: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sb: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pa: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ab: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Advanced (FanGraphs)
    woba: Mapped[float | None] = mapped_column(Float, nullable=True)
    wrc_plus: Mapped[float | None] = mapped_column(Float, nullable=True)
    iso: Mapped[float | None] = mapped_column(Float, nullable=True)
    babip: Mapped[float | None] = mapped_column(Float, nullable=True)
    k_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    bb_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    war: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Statcast
    xwoba: Mapped[float | None] = mapped_column(Float, nullable=True)
    xba: Mapped[float | None] = mapped_column(Float, nullable=True)
    xslg: Mapped[float | None] = mapped_column(Float, nullable=True)
    barrel_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    hard_hit_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_velocity: Mapped[float | None] = mapped_column(Float, nullable=True)
    launch_angle: Mapped[float | None] = mapped_column(Float, nullable=True)
    sprint_speed: Mapped[float | None] = mapped_column(Float, nullable=True)

    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)
