"""Where fantasy prices come from: your saved table, the F1 Fantasy game's public feed, or the example CSV.

Your edits are saved to data/my_fantasy.csv (git-ignored), so they survive restarts
and stay out of the repo.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "data" / "fantasy.csv"
SAVED = ROOT / "data" / "my_fantasy.csv"
COLUMNS = ["name", "type", "price", "expected_points"]

# The F1 Fantasy game publishes one JSON feed per gameweek (= round) with every player's
# price, season fantasy points and that round's fantasy points. It's public (no login) but
# undocumented, so it may change; the feed's own timestamp is shown in the app.
FEED_URL = "https://fantasy.formula1.com/feeds/drivers/{gameday}_en.json"


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the four columns, with sensible types; drop blank rows."""
    df = df.copy()
    for c in COLUMNS:
        if c not in df:
            df[c] = None
    df = df[COLUMNS].dropna(subset=["name"])
    df["name"] = df["name"].astype(str).str.strip()
    df["type"] = df["type"].astype(str).str.strip().str.lower()
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["expected_points"] = pd.to_numeric(df["expected_points"], errors="coerce")
    return df[df["name"] != ""].reset_index(drop=True)


def load_example() -> pd.DataFrame:
    return clean(pd.read_csv(EXAMPLE, comment="#"))


def load_saved() -> pd.DataFrame | None:
    return clean(pd.read_csv(SAVED, comment="#")) if SAVED.exists() else None


def save(df: pd.DataFrame) -> Path:
    SAVED.parent.mkdir(parents=True, exist_ok=True)
    clean(df).to_csv(SAVED, index=False)
    return SAVED


def parse_feed(payload: dict) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    """Turn the F1 Fantasy feed into our table. Expected points are left blank to fill in."""
    data = payload.get("Data", {})
    rows = []
    for p in data.get("Value", []):
        if str(p.get("IsActive", "1")) != "1":
            continue
        kind = str(p.get("PositionName", "")).lower()
        if kind not in ("driver", "constructor"):
            continue
        rows.append({"name": p.get("FUllName") or p.get("DisplayName"), "type": kind,
                     "price": p.get("Value"), "expected_points": None})
    when = (data.get("FeedTime") or {}).get("UTCTime")
    stamp = pd.to_datetime(when, errors="coerce", format="%m/%d/%Y %I:%M:%S %p") if when else None
    return clean(pd.DataFrame(rows, columns=COLUMNS)), (None if stamp is None or pd.isna(stamp) else stamp)


def get_feed(gameday: int, timeout: float = 15) -> dict | None:
    """One gameweek's feed, or None if that gameweek isn't published (yet)."""
    import requests
    r = requests.get(FEED_URL.format(gameday=int(gameday)), timeout=timeout)
    if r.status_code in (403, 404):
        return None
    r.raise_for_status()
    return r.json()


def latest_gameday(hint: int = 1, limit: int = 40, get=get_feed) -> int | None:
    """The newest published gameweek. `hint` (e.g. completed rounds + 1) keeps it to a few requests."""
    g = max(1, int(hint))
    if get(g) is None:
        while g > 1:
            g -= 1
            if get(g) is not None:
                return g
        return None
    while g < limit and get(g + 1) is not None:
        g += 1
    return g


def fetch_feed(hint: int = 1) -> tuple[pd.DataFrame, pd.Timestamp | None, int]:
    """Prices from the newest gameweek: (table, feed time, gameweek)."""
    g = latest_gameday(hint)
    if g is None:
        raise RuntimeError("No F1 Fantasy feed is published right now.")
    df, stamp = parse_feed(get_feed(g))
    return df, stamp, g


def round_points(payload: dict) -> pd.DataFrame:
    """name, type, season points and this round's points from one gameweek feed."""
    rows = []
    for p in payload.get("Data", {}).get("Value", []):
        kind = str(p.get("PositionName", "")).lower()
        if kind in ("driver", "constructor"):
            rows.append({"name": p.get("FUllName") or p.get("DisplayName"), "type": kind,
                         "season": pd.to_numeric(p.get("OverallPpints"), errors="coerce"),
                         "round": pd.to_numeric(p.get("GamedayPoints"), errors="coerce")})
    return pd.DataFrame(rows, columns=["name", "type", "season", "round"])


def is_played(payload: dict) -> bool:
    """True once the gameweek's round has been scored (someone has non-zero round points)."""
    pts = round_points(payload)["round"]
    return bool(len(pts) and pts.fillna(0).abs().sum() > 0)


def fantasy_form(payloads: list[dict]) -> pd.Series:
    """Average fantasy points per round across the given (played) gameweek feeds, by name."""
    frames = [round_points(p) for p in payloads if p]
    if not frames:
        return pd.Series(dtype=float)
    return pd.concat(frames).groupby("name")["round"].mean()


def season_average(payload: dict, rounds_played: int) -> pd.Series:
    """Season fantasy points divided by rounds played, by name."""
    pts = round_points(payload).set_index("name")["season"]
    return pts / max(int(rounds_played), 1)
