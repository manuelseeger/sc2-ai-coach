"""What the Roam cockpit (roam/sc2-cockpit) shows beside the webapp."""

from __future__ import annotations

import os
from enum import Enum
from pathlib import Path

from fastapi import APIRouter, Query, Request
from pydantic import BaseModel

from src.api.state import get_persistence, get_settings
from src.mapstats import Matchup, get_matchup_totals, start_of_today

PROJECT_DIR = Path(__file__).resolve().parents[3]
# Enough for the most lines a caller may ask for, without reading a log of many MB
TAIL_BYTES = 256 * 1024


class LogName(str, Enum):
    coach = "coach"
    obs = "obs"


# The coach's log is what obs_client.py mirrors to its console; the OBS client's
# own log holds the screen changes it sends to OBS.
LOG_FILES = {
    LogName.coach: "_obs_watcher.log",
    LogName.obs: "obs_client.log",
}


class MatchupRecord(BaseModel):
    matchup: str
    wins: int
    losses: int


class CockpitStats(BaseModel):
    today: list[MatchupRecord]
    season: list[MatchupRecord]


class CockpitInfo(BaseModel):
    project_dir: str


class LogTail(BaseModel):
    lines: list[str]


def tail_lines(path: Path, limit: int) -> list[str]:
    """The last `limit` lines of a log that another process is writing."""
    try:
        with open(path, "rb") as f:
            size = f.seek(0, os.SEEK_END)
            start = max(0, size - TAIL_BYTES)
            f.seek(start)
            data = f.read()
    except FileNotFoundError:
        return []
    lines = data.decode("utf-8", errors="replace").splitlines()
    if start > 0:
        lines = lines[1:]  # cut off mid-line
    return lines[-limit:]


def _records(totals: dict[str, Matchup]) -> list[MatchupRecord]:
    return [
        MatchupRecord(matchup=name, wins=m.wins, losses=m.losses)
        for name, m in sorted(totals.items())
    ]


def build_cockpit_router(log_dir: Path = PROJECT_DIR / "logs") -> APIRouter:
    router = APIRouter(prefix="/api/cockpit", tags=["cockpit"])

    @router.get("", response_model=CockpitInfo)
    def get_info() -> CockpitInfo:
        return CockpitInfo(project_dir=str(PROJECT_DIR))

    @router.get("/stats", response_model=CockpitStats)
    def get_stats(request: Request) -> CockpitStats:
        settings = get_settings(request)
        today, season = (
            get_matchup_totals(
                min_date=min_date,
                replay_store=get_persistence(request).replay_store,
                settings=settings,
            )
            for min_date in (start_of_today(), settings.season_start)
        )
        return CockpitStats(today=_records(today), season=_records(season))

    @router.get("/logs/{name}", response_model=LogTail)
    def get_log(
        name: LogName, lines: int = Query(default=200, ge=1, le=1000)
    ) -> LogTail:
        return LogTail(lines=tail_lines(log_dir / LOG_FILES[name], lines))

    return router
