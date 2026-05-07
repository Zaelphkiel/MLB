from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String, DateTime, Boolean, Text
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class PlayerNews(Base):
    __tablename__ = "player_news"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(30), index=True)  # rotoworld | cbs | rotowire | mlb
    player_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    player_name: Mapped[str] = mapped_column(String(150), index=True)
    team: Mapped[str | None] = mapped_column(String(20), nullable=True)
    position: Mapped[str | None] = mapped_column(String(10), nullable=True)
    headline: Mapped[str] = mapped_column(String(500))
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis: Mapped[str | None] = mapped_column(Text, nullable=True)
    impact: Mapped[str | None] = mapped_column(String(50), nullable=True)
    published_at: Mapped[str | None] = mapped_column(String(50), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Flags for quick filtering
    is_injury: Mapped[bool] = mapped_column(Boolean, default=False)
    is_lineup_change: Mapped[bool] = mapped_column(Boolean, default=False)
    is_transaction: Mapped[bool] = mapped_column(Boolean, default=False)
