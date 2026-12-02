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

# The F1 Fantasy game publishes player prices as JSON. It is unofficial and undocumented,
# so it may lag behind the game or change format; the feed's own timestamp is shown in the app.
FEED_URL = "https://fantasy.formula1.com/feeds/drivers/1_en.json"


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


def fetch_feed(timeout: float = 15) -> tuple[pd.DataFrame, pd.Timestamp | None]:
    import requests
    r = requests.get(FEED_URL, timeout=timeout)
    r.raise_for_status()
    return parse_feed(r.json())
