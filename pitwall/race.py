"""Race analysis on a FastF1 session's laps and results."""
from __future__ import annotations

import pandas as pd

from pitwall.data import lap_seconds


def stints(laps: pd.DataFrame) -> pd.DataFrame:
    """One row per driver stint: compound, first and last lap, length."""
    df = laps.dropna(subset=["Stint"])
    g = df.groupby(["Driver", "Stint"])
    out = g.agg(Compound=("Compound", "first"), Start=("LapNumber", "min"),
                End=("LapNumber", "max")).reset_index()
    out["Laps"] = out["End"] - out["Start"] + 1
    return out


def gap_to_leader(laps: pd.DataFrame) -> pd.DataFrame:
    """Seconds behind the leader at the end of each lap."""
    df = laps.dropna(subset=["Time"])[["Driver", "LapNumber", "Time"]].copy()
    df["Seconds"] = df["Time"].dt.total_seconds()
    lead = df.groupby("LapNumber")["Seconds"].transform("min")
    df["Gap"] = df["Seconds"] - lead
    return df[["Driver", "LapNumber", "Gap"]]


def places_gained(results: pd.DataFrame) -> pd.DataFrame:
    """Grid vs finish per driver. A grid of 0 (pit lane start) counts as last on the grid."""
    r = results.dropna(subset=["Position"]).copy()
    grid = r["GridPosition"].where(r["GridPosition"] > 0, len(r))
    out = pd.DataFrame({"Driver": r["Abbreviation"], "Grid": grid.astype(int),
                        "Finish": r["Position"].astype(int)})
    out["Gained"] = out["Grid"] - out["Finish"]
    return out.sort_values("Gained", ascending=False)


def race_pace(laps: pd.DataFrame) -> pd.DataFrame:
    """Clean green-flag laps (no pit laps, within 7% of the driver's best) in seconds."""
    df = laps[laps["PitInTime"].isna() & laps["PitOutTime"].isna()].copy()
    df["LapTime"] = lap_seconds(df)
    df = df.dropna(subset=["LapTime"])
    best = df.groupby("Driver")["LapTime"].transform("min")
    return df[df["LapTime"] <= best * 1.07][["Driver", "LapNumber", "LapTime", "Compound"]]
