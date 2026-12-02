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

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Read F1_USERNAME / F1_PASSWORD (and any other settings) from the repo's .env file.

    Values already set in the real environment win. Empty values are ignored so a
    blank template doesn't count as configured.
    """
    try:
        from dotenv import dotenv_values
    except ImportError:
        return
    for key, value in dotenv_values(ROOT / ".env").items():
        if value and not os.environ.get(key):
            os.environ[key] = value


_load_dotenv()
CACHE_DIR = Path(os.environ.get("PITWALL_CACHE", ROOT / "cache"))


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
        probe = _probe_livetiming(session)
        if "HTTP 401" in probe or "HTTP 403" in probe:
            raise SignInRequired(
                f"{year} {event} {kind} isn't downloaded yet, and F1's timing server needs you to be signed in "
                "to a free F1 account. Run `python -m pitwall.login` in a terminal, then reload.") from exc
        raise RuntimeError(f"{year} {event} {kind}: FastF1 could not load laps. {probe} | {detail}") from exc
    return session


class SignInRequired(RuntimeError):
    """F1's timing server refused the download because there is no valid F1 account sign-in."""


def _token_file() -> Path:
    import platformdirs
    return Path(platformdirs.user_data_dir("fastf1")) / "f1auth_token.json"


def f1_signin_expiry() -> pd.Timestamp | None:
    """When the stored F1 account sign-in expires (local time), or None if there is none.

    FastF1 stores the sign-in after a successful login and reuses it until it expires
    (a few days). Only the expiry time is read here, never the token itself.
    """
    import json
    try:
        data = json.loads(_token_file().read_text())
        return pd.Timestamp(float(data["expires_at"]), unit="s", tz="UTC").tz_convert(None)             + (pd.Timestamp.now() - pd.Timestamp.utcnow().tz_localize(None))
    except Exception:
        return None


def auto_signin_configured() -> bool:
    """True if F1_USERNAME and F1_PASSWORD are set, so FastF1 can renew the sign-in by itself."""
    return bool(os.environ.get("F1_USERNAME") and os.environ.get("F1_PASSWORD"))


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


# Location names that refer to the same circuit in different seasons.
_CIRCUIT_ALIASES = {
    "monte carlo": "monaco", "yas island": "yas marina", "miami gardens": "miami",
    "singapore": "marina bay", "spa": "spa-francorchamps", "bahrain": "sakhir",
    "interlagos": "sao paulo", "losail": "lusail", "montmelo": "barcelona", "catalunya": "barcelona",
    "le castellet": "paul ricard", "portimao": "algarve", "sochi": "sochi", "mugello": "mugello",
}


def circuit_key(location: str) -> str:
    """Normalised circuit name: lower case, no accents, known aliases merged."""
    import unicodedata
    k = unicodedata.normalize("NFKD", str(location)).encode("ascii", "ignore").decode().lower().strip()
    return _CIRCUIT_ALIASES.get(k, k)


def match_event(sched: pd.DataFrame, location: str, country: str | None = None) -> pd.Series | None:
    """The event in `sched` held at the same circuit as `location`, or None.

    Location names drift between seasons ('Miami' / 'Miami Gardens', 'Yas Island' /
    'Yas Marina', accents), so names are normalised and aliased, then fuzzy-matched.
    """
    import difflib
    key = circuit_key(location)
    keys = sched["Location"].map(circuit_key)
    exact = sched[keys == key]
    if len(exact):
        return exact.iloc[0]
    scores = keys.map(lambda k: difflib.SequenceMatcher(None, k, key).ratio())
    if len(scores) and scores.max() >= 0.8:
        return sched.loc[scores.idxmax()]
    return None


def completed_events(year: int, now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Schedule rows for weekends whose race has already started."""
    sched = schedule(year)
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC").tz_localize(None)
    return sched[pd.to_datetime(sched["Session5DateUtc"]) < now]


def next_event(year: int, now: pd.Timestamp | None = None) -> pd.Series | None:
    """The next weekend whose race hasn't started, or None after the season."""
    sched = schedule(year)
    now = pd.Timestamp(now) if now is not None else pd.Timestamp.now(tz="UTC").tz_localize(None)
    upcoming = sched[pd.to_datetime(sched["Session5DateUtc"]) >= now]
    return upcoming.iloc[0] if len(upcoming) else None


# ------------------------------------------------------------- Jolpica (Ergast)
# Season results and standings come from the open Jolpica API (the Ergast
# successor) through FastF1's client. No F1 login needed.

def _ergast():
    from fastf1.ergast import Ergast
    enable_cache()
    return Ergast(result_type="pandas", auto_cast=True)


def _with_retry(fetch, *args, tries: int = 3, **kwargs):
    """Call a Jolpica request, waiting and retrying if the API says we're going too fast (HTTP 429)."""
    import time
    for attempt in range(tries):
        try:
            return fetch(*args, **kwargs)
        except Exception as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status != 429 or attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def _all_pages(resp) -> pd.DataFrame:
    """Flatten a multi-race Ergast response (it pages at 100 rows) into one frame."""
    frames = []
    while True:
        for (_, race), content in zip(resp.description.iterrows(), resp.content):
            frames.append(content.assign(round=int(race["round"]), raceName=race["raceName"]))
        try:
            resp = _with_retry(resp.get_next_result_page)
        except ValueError:  # no more pages
            break
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def season_results(year: int, kind: str = "race") -> pd.DataFrame:
    """Every classified result of the season. `kind`: race, sprint or qualifying."""
    e = _ergast()
    fetch = {"race": e.get_race_results, "sprint": e.get_sprint_results,
             "qualifying": e.get_qualifying_results}[kind]
    return _all_pages(_with_retry(fetch, year, limit=100))


def driver_standings(year: int) -> pd.DataFrame:
    resp = _with_retry(_ergast().get_driver_standings, year)
    return resp.content[0] if resp.content else pd.DataFrame()


def constructor_standings(year: int) -> pd.DataFrame:
    resp = _with_retry(_ergast().get_constructor_standings, year)
    return resp.content[0] if resp.content else pd.DataFrame()


# ------------------------------------------------------------- driver info

def driver_info(year: int, lookback: int = 3) -> pd.DataFrame:
    """Name, team, team colour and headshot URL per driver code, from the last few races.

    Only results are loaded (no laps), so this is quick once cached.
    """
    enable_cache()
    rounds = list(completed_events(year)["RoundNumber"])[-lookback:]
    frames = []
    for rnd in rounds:
        try:
            s = fastf1.get_session(year, int(rnd), "R")
            s.load(laps=False, telemetry=False, weather=False, messages=False)
            frames.append(s.results.assign(Round=int(rnd)))
        except Exception:
            continue
    if not frames:
        return pd.DataFrame(columns=["FullName", "TeamName", "TeamColor", "HeadshotUrl"])
    res = pd.concat(frames).sort_values("Round").groupby("Abbreviation").tail(1)
    out = res.set_index("Abbreviation")[["FullName", "FirstName", "LastName", "DriverNumber",
                                         "TeamName", "TeamColor", "HeadshotUrl", "CountryCode"]].copy()
    colour = out["TeamColor"].fillna("").astype(str).str.lstrip("#")
    out["TeamColor"] = ("#" + colour).where(colour.str.fullmatch(r"[0-9A-Fa-f]{6}"), None)
    out["HeadshotUrl"] = out["HeadshotUrl"].fillna("").str.replace("/1col/", "/3col/", regex=False)
    return out


def lap_seconds(laps: pd.DataFrame) -> pd.Series:
    """LapTime as float seconds (FastF1 gives Timedelta)."""
    lt = laps["LapTime"]
    if pd.api.types.is_timedelta64_dtype(lt):
        return lt.dt.total_seconds()
    return lt.astype(float)
