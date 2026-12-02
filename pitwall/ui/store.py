"""Cached data access for the app, plus driver/team lookups (names, colours, headshots)."""
from __future__ import annotations

import re

import pandas as pd
import streamlit as st

from pitwall import data

GREY = "#8A8A96"
# Names one source uses for a team that the other source calls something else.
TEAM_ALIASES = {"rb": "bulls", "visa cash app rb": "bulls", "alphatauri": "bulls", "toro rosso": "bulls",
                "sauber": "audi", "kick sauber": "audi", "alfa romeo": "audi", "racing point": "aston martin"}


# Used when the session data has no colour for a team (older seasons, or no F1 sign-in).
FALLBACK_COLOURS = {"red bull": "#3671C6", "ferrari": "#E8002D", "mercedes": "#27F4D2", "mclaren": "#FF8000",
                    "aston martin": "#229971", "alpine": "#0093CC", "renault": "#FFF500", "williams": "#64C4FF",
                    "bulls": "#6692FF", "audi": "#52E252", "haas": "#B6BABD", "cadillac": "#C9A86A",
                    "force india": "#F596C8"}


def team_key(name: str) -> str:
    """Normalise a team name so 'Red Bull' matches 'Red Bull Racing' and 'RB F1 Team' matches 'Racing Bulls'."""
    k = re.sub(r"\b(f1 team|formula one team|scuderia|racing|team|f1)\b", " ", str(name).lower())
    k = re.sub(r"\s+", " ", k).strip()
    return TEAM_ALIASES.get(k, k)


# ------------------------------------------------------------------ cached loaders

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def schedule(year: int) -> pd.DataFrame:
    return data.schedule(year)


@st.cache_data(ttl=3600, show_spinner=False)
def completed_events(year: int) -> pd.DataFrame:
    return data.completed_events(year)


@st.cache_data(ttl=3600, show_spinner=False)
def next_event(year: int):
    return data.next_event(year)


@st.cache_data(ttl=3600, show_spinner="Fetching season results...")
def _results(year: int, kind: str) -> pd.DataFrame:
    return data.season_results(year, kind)  # raises on failure, so failures aren't cached


def results(year: int, kind: str = "race") -> pd.DataFrame:
    """Season results, or an empty frame if the API can't be reached right now."""
    try:
        return _results(year, kind)
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=3600, show_spinner=False)
def driver_standings(year: int) -> pd.DataFrame:
    return data.driver_standings(year)


@st.cache_data(ttl=3600, show_spinner=False)
def constructor_standings(year: int) -> pd.DataFrame:
    return data.constructor_standings(year)


@st.cache_data(ttl=6 * 3600, show_spinner="Loading drivers...")
def driver_info(year: int) -> pd.DataFrame:
    return data.driver_info(year)


@st.cache_resource(show_spinner="Downloading session data (the first time can take a minute)...", max_entries=8)
def session(year: int, rnd: int, kind: str, telemetry: bool = False):
    return data.load_session(year, rnd, kind, telemetry=telemetry)


# ------------------------------------------------------------------ people and teams

@st.cache_data(ttl=6 * 3600, show_spinner=False)
def team_colours(year: int) -> dict[str, str]:
    info = driver_info(year)
    out = dict(FALLBACK_COLOURS)
    out.update({team_key(t): c for t, c in zip(info["TeamName"], info["TeamColor"]) if isinstance(c, str)})
    return out


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def team_names(year: int) -> dict[str, str]:
    info = driver_info(year)
    return {team_key(t): t for t in info["TeamName"]}


def team_colour(year: int, name: str) -> str:
    return team_colours(year).get(team_key(name), GREY)


def team_display(year: int, name: str) -> str:
    return team_names(year).get(team_key(name), name)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def people(year: int) -> dict[str, dict]:
    """Driver code -> first, last, team, colour, headshot, number. Every driver who raced this season."""
    out: dict[str, dict] = {}
    race = results(year, "race")
    if len(race):
        latest = race.sort_values("round").groupby("driverCode").tail(1)
        for _, r in latest.iterrows():
            out[r["driverCode"]] = {
                "code": r["driverCode"], "first": r["givenName"], "last": r["familyName"],
                "team": team_display(year, r["constructorName"]),
                "colour": team_colour(year, r["constructorName"]),
                "number": "" if pd.isna(r.get("driverNumber")) else int(r["driverNumber"]),
                "headshot": "",
            }
    info = driver_info(year)
    for code, r in info.iterrows():
        p = out.setdefault(code, {"code": code})
        p.update({"first": r["FirstName"] or p.get("first", ""), "last": r["LastName"] or p.get("last", code),
                  "team": r["TeamName"] or p.get("team", ""),
                  "colour": r["TeamColor"] if isinstance(r["TeamColor"], str) else team_colour(year, r["TeamName"]),
                  "headshot": r["HeadshotUrl"],
                  "number": r["DriverNumber"] or p.get("number", "")})
    return out


def person(year: int, code: str) -> dict:
    return people(year).get(code) or {"code": code, "first": "", "last": code, "team": "", "colour": GREY,
                                      "headshot": "", "number": ""}


def person_by_name(year: int, name: str) -> dict | None:
    """Match a free-text driver name (e.g. from the fantasy CSV) by full name, then surname."""
    name = str(name).strip().lower()
    ppl = people(year).values()
    for p in ppl:
        if f"{p.get('first', '')} {p.get('last', '')}".lower() == name:
            return p
    surname = name.split()[-1] if name else ""
    matches = [p for p in ppl if str(p.get("last", "")).lower() == surname]
    return matches[0] if len(matches) == 1 else None


def line_styles(codes: list[str], year: int) -> dict[str, dict]:
    """Colour and dash per driver: team colour, with the second driver of a team dashed."""
    seen: dict[str, int] = {}
    out = {}
    for c in codes:
        p = person(year, c)
        n = seen.get(p["team"], 0)
        seen[p["team"]] = n + 1
        out[c] = {"color": p["colour"], "dash": "solid" if n == 0 else "dot"}
    return out


# ------------------------------------------------------------------ circuits and sessions

def _now_utc() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC").tz_localize(None)


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def event_at(year: int, location: str) -> dict | None:
    """The `year` event held at the circuit called `location`, if its race has already run."""
    try:
        m = data.match_event(data.schedule(year), location)
    except Exception:
        return None
    if m is None or pd.isna(m["Session5DateUtc"]) or pd.Timestamp(m["Session5DateUtc"]) > _now_utc():
        return None
    return m.to_dict()


def past_sessions(event) -> list[str]:
    """Names of the event's sessions that have already started, in weekend order."""
    out = []
    for n in range(1, 6):
        name, when = event.get(f"Session{n}"), event.get(f"Session{n}DateUtc")
        if isinstance(name, str) and name and when is not None and not pd.isna(when) \
                and pd.Timestamp(when) < _now_utc():
            out.append(name)
    return out
