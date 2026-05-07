from __future__ import annotations

from datetime import datetime

from sqlalchemy import Integer, String, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    mlb_transaction_id: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True)
    type_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    type_desc: Mapped[str] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    transaction_date: Mapped[str | None] = mapped_column(String(30), nullable=True, index=True)
    effective_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    resolution_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    player_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    player_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    from_team_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    from_team_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    to_team_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_team_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_il: Mapped[bool] = mapped_column(Boolean, default=False)
    is_recall: Mapped[bool] = mapped_column(Boolean, default=False)
    is_dfa: Mapped[bool] = mapped_column(Boolean, default=False)
    is_trade: Mapped[bool] = mapped_column(Boolean, default=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
