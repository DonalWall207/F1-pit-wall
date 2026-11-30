"""Shared data layer: every part of pit-wall loads F1 data through here.

Uses FastF1 (timing, tyres, telemetry) with an on-disk cache so repeat runs
are fast and we stay polite to the free data services.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

import fastf1
import pandas as pd

CACHE_DIR = Path(os.environ.get("PITWALL_CACHE", Path(__file__).resolve().parent.parent / "cache"))

# Hours to wait after a race before treating it as "done" (data needs time to settle).
SETTLE_HOURS = 3


def enable_cache() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(CACHE_DIR))


def load_session(year: int, event: int | str, kind: str = "R", telemetry: bool = False):
    """Load a session. `event` is a round number or a name like "Monza".
    `kind` is FastF1's identifier: "R" race, "Q" quali, "S" sprint, "FP1".. etc."""
    enable_cache()
    session = fastf1.get_session(year, event, kind)
    # FastF1 logs download/parse failures instead of raising, then later fails with a vague
    # "data not loaded" error. Capture its log so the real reason ends up in the exception.
    problems = _LogCapture()
    log = logging.getLogger("fastf1")
    log.addHandler(problems)
    try:
        session.load(laps=True, telemetry=telemetry, weather=False, messages=False)
    finally:
        log.removeHandler(problems)
    try:
        session.laps
    except Exception as exc:
        detail = " | ".join(problems.messages[-3:]) or "no log output"
        raise RuntimeError(f"{year} {event} {kind}: FastF1 could not load laps. "
                           f"{_probe_livetiming(session)} | {detail}") from exc
    return session


def _probe_livetiming(session) -> str:
    """HTTP status of the timing server and its mirror, to explain a failed load."""
    try:
        from fastf1 import _api
        from fastf1.req import Cache
        path = getattr(session, "api_path", None)
        if not path:
            return "probe: session has no api_path"
        out = []
        for label, base in (("livetiming", _api.base_url), ("mirror", _api.base_url_mirror)):
            try:
                r = Cache.requests_get(base + path + "SessionInfo.json", headers=_api.headers)
                out.append(f"{label} HTTP {r.status_code}")
            except Exception as exc:
                out.append(f"{label} {type(exc).__name__}: {str(exc)[:120]}")
        return "probe: " + ", ".join(out)
    except Exception as exc:
        return f"probe failed: {type(exc).__name__}: {exc}"


class _LogCapture(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.WARNING)
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        msg = record.getMessage()
        if record.exc_info and record.exc_info[1] is not None:
            msg += f" ({type(record.exc_info[1]).__name__}: {record.exc_info[1]})"
        self.messages.append(msg.replace("\n", " ")[:300])


def schedule(year: int) -> pd.DataFrame:
    enable_cache()
    return fastf1.get_event_schedule(year, include_testing=False)


def latest_completed_round(year: int, now: pd.Timestamp | None = None) -> int | None:
    """Round number of the most recent finished Grand Prix in `year`, or None."""
    sched = schedule(year)
    return _latest_from_schedule(sched, now)


def completed_rounds(year: int, now: pd.Timestamp | None = None) -> list[int]:
    """Round numbers of every finished Grand Prix in `year`, oldest first."""
    return _completed_from_schedule(schedule(year), now)


def _completed_from_schedule(sched: pd.DataFrame, now: pd.Timestamp | None = None) -> list[int]:
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC").tz_localize(None)
    cutoff = now - pd.Timedelta(hours=SETTLE_HOURS)
    race_times = pd.to_datetime(sched["Session5DateUtc"])  # Session5 = the race
    done = sched[race_times < cutoff]
    return sorted(int(r) for r in done["RoundNumber"])


def _latest_from_schedule(sched: pd.DataFrame, now: pd.Timestamp | None = None) -> int | None:
    rounds = _completed_from_schedule(sched, now)
    return rounds[-1] if rounds else None


def lap_seconds(laps: pd.DataFrame) -> pd.Series:
    """LapTime as float seconds (FastF1 gives Timedelta)."""
    lt = laps["LapTime"]
    if pd.api.types.is_timedelta64_dtype(lt):
        return lt.dt.total_seconds()
    return lt.astype(float)
