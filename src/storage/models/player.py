from __future__ import annotations

from sqlalchemy import Integer, String, Boolean, Float, Date
from sqlalchemy.orm import Mapped, mapped_column

from src.storage.database import Base


class Player(Base):
    __tablename__ = "players"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # MLB player ID
    full_name: Mapped[str] = mapped_column(String(150), index=True)
    first_name: Mapped[str | None] = mapped_column(String(75), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(75), nullable=True)
    team_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    position: Mapped[str | None] = mapped_column(String(10), nullable=True)
    bats: Mapped[str | None] = mapped_column(String(5), nullable=True)   # L / R / S
    throws: Mapped[str | None] = mapped_column(String(5), nullable=True)  # L / R
    birth_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    jersey_number: Mapped[str | None] = mapped_column(String(5), nullable=True)
    # Cross-reference IDs for external sources
    fangraphs_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    br_id: Mapped[str | None] = mapped_column(String(20), nullable=True)   # baseball-reference

    def __repr__(self) -> str:
        return f"<Player #{self.id} {self.full_name} [{self.position}]>"
