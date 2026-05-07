from __future__ import annotations

from sqlalchemy import Integer, String, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.storage.database import Base


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)  # MLB team ID
    name: Mapped[str] = mapped_column(String(100))
    abbreviation: Mapped[str] = mapped_column(String(10), index=True)
    city: Mapped[str] = mapped_column(String(100))
    division: Mapped[str] = mapped_column(String(50))
    league: Mapped[str] = mapped_column(String(5))  # AL / NL
    venue_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    venue_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # Park factors
    park_factor_runs: Mapped[float | None] = mapped_column(Float, nullable=True)
    park_factor_hr: Mapped[float | None] = mapped_column(Float, nullable=True)

    def __repr__(self) -> str:
        return f"<Team {self.abbreviation} — {self.name}>"
