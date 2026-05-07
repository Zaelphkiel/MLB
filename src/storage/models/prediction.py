from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String, Float, DateTime, JSON
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_pk: Mapped[int] = mapped_column(Integer, index=True)
    source: Mapped[str] = mapped_column(String(50))  # teamrankings | dimers | covers | pickswise | internal
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    home_win_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    away_win_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    projected_home_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    projected_away_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    projected_total: Mapped[float | None] = mapped_column(Float, nullable=True)

    moneyline_pick: Mapped[str | None] = mapped_column(String(20), nullable=True)
    run_line_pick: Mapped[str | None] = mapped_column(String(20), nullable=True)
    total_pick: Mapped[str | None] = mapped_column(String(10), nullable=True)  # over | under
    confidence: Mapped[str | None] = mapped_column(String(20), nullable=True)
    analysis_text: Mapped[str | None] = mapped_column(String(2000), nullable=True)

    raw: Mapped[dict | None] = mapped_column(JSON, nullable=True)
