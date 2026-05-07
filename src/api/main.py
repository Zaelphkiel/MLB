"""FastAPI application — MLB analysis REST API."""
from __future__ import annotations

from contextlib import asynccontextmanager

import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routers import games, teams, players, analysis, betting

log = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("mlb_api_startup")
    yield
    log.info("mlb_api_shutdown")


app = FastAPI(
    title="MLB Analysis API",
    description=(
        "Ultra MLB match analysis — stats, lineups, injuries, weather, "
        "predictions from 50+ sources. BetBoom integration with AI value bet engine."
    ),
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(games.router, prefix="/games", tags=["games"])
app.include_router(teams.router, prefix="/teams", tags=["teams"])
app.include_router(players.router, prefix="/players", tags=["players"])
app.include_router(analysis.router, prefix="/analysis", tags=["analysis"])
app.include_router(betting.router, prefix="/betting", tags=["betting"])


@app.get("/", tags=["root"])
async def root() -> dict:
    return {
        "service": "MLB Analysis API",
        "version": "0.1.0",
        "docs": "/docs",
    }


@app.get("/health", tags=["root"])
async def health() -> dict:
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("src.api.main:app", host="0.0.0.0", port=8000, reload=True)
