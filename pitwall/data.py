"""FastF1 loading with an on-disk cache.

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
    """Grand Prix weekends for `year` (testing excluded)."""
    enable_cache()
    return fastf1.get_event_schedule(year, include_testing=False)


def lap_seconds(laps: pd.DataFrame) -> pd.Series:
    """LapTime as float seconds (FastF1 gives Timedelta)."""
    lt = laps["LapTime"]
    if pd.api.types.is_timedelta64_dtype(lt):
        return lt.dt.total_seconds()
    return lt.astype(float)
