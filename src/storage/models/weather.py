from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String, Float, DateTime, JSON, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class GameWeather(Base):
    __tablename__ = "game_weather"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_pk: Mapped[int] = mapped_column(Integer, index=True)
    source: Mapped[str] = mapped_column(String(30))  # mlb | rotogrinders | ballparkpal | weather_gov
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    temperature_f: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_speed_mph: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_direction: Mapped[str | None] = mapped_column(String(20), nullable=True)
    wind_direction_degrees: Mapped[float | None] = mapped_column(Float, nullable=True)
    condition: Mapped[str | None] = mapped_column(String(100), nullable=True)
    precipitation_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    humidity_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Park-specific
    roof_status: Mapped[str | None] = mapped_column(String(20), nullable=True)  # open | closed | retractable
    rain_delay_risk: Mapped[str | None] = mapped_column(String(20), nullable=True)  # low | medium | high
    is_dome: Mapped[bool] = mapped_column(Boolean, default=False)

    # Computed impact scores
    total_impact_score: Mapped[float | None] = mapped_column(Float, nullable=True)  # + means hitter-friendly
    hr_factor: Mapped[float | None] = mapped_column(Float, nullable=True)

    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)
