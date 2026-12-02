"""Corner-by-corner lap analysis for any number of laps (different drivers, sessions or years).

Each lap is a telemetry frame with Distance (m), Seconds (elapsed), Speed (km/h),
Brake (0/1), Throttle (%) and nGear, as made by pitwall.compare.fastest_lap_telemetry.
Corners come from FastF1's circuit info (Number, Letter, Distance).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ZONE_HALF_WIDTH = 250.0   # metres either side of the apex marker, at most
BRAKE_LOOKBACK = 350.0    # how far before the corner to look for the braking point


def corner_zones(corners: pd.DataFrame, lap_length: float) -> pd.DataFrame:
    """A distance window around each corner: from halfway to the previous corner to halfway
    to the next, capped at ZONE_HALF_WIDTH either side so long straights aren't included."""
    c = corners.sort_values("Distance").reset_index(drop=True)
    d = c["Distance"].to_numpy(float)
    prev_mid = np.concatenate([[d[0] - ZONE_HALF_WIDTH], (d[:-1] + d[1:]) / 2])
    next_mid = np.concatenate([(d[:-1] + d[1:]) / 2, [d[-1] + ZONE_HALF_WIDTH]])
    start = np.maximum(np.maximum(prev_mid, d - ZONE_HALF_WIDTH), 0.0)
    end = np.minimum(np.minimum(next_mid, d + ZONE_HALF_WIDTH), lap_length)
    letters = c["Letter"].fillna("").astype(str) if "Letter" in c else pd.Series([""] * len(c))
    return pd.DataFrame({
        "Corner": [f"T{int(n)}{l}" for n, l in zip(c["Number"], letters)],
        "Distance": d, "Start": start, "End": end,
    })


def _at(tel: pd.DataFrame, col: str, dist: float) -> float:
    return float(np.interp(dist, tel["Distance"], tel[col]))


def corner_stats(tel: pd.DataFrame, zones: pd.DataFrame) -> pd.DataFrame:
    """Per corner: minimum (apex) speed, entry and exit speed, gear at the apex,
    braking point (metres before the corner, NaN if no braking) and time through the zone."""
    rows = []
    for z in zones.itertuples():
        seg = tel[(tel["Distance"] >= z.Start) & (tel["Distance"] <= z.End)]
        apex = seg.loc[seg["Speed"].idxmin()] if len(seg) else None
        look = tel[(tel["Distance"] >= z.Distance - BRAKE_LOOKBACK) & (tel["Distance"] <= z.Distance)]
        braking = look[look["Brake"] > 0] if "Brake" in look else look.iloc[0:0]
        rows.append({
            "Corner": z.Corner,
            "MinSpeed": float(apex["Speed"]) if apex is not None else _at(tel, "Speed", z.Distance),
            "EntrySpeed": _at(tel, "Speed", z.Start),
            "ExitSpeed": _at(tel, "Speed", z.End),
            "Gear": int(apex["nGear"]) if apex is not None and "nGear" in apex else None,
            "BrakePoint": float(z.Distance - braking["Distance"].iloc[0]) if len(braking) else np.nan,
            "Time": _at(tel, "Seconds", z.End) - _at(tel, "Seconds", z.Start),
        })
    return pd.DataFrame(rows)


def compare_corners(laps: dict[str, pd.DataFrame], zones: pd.DataFrame) -> pd.DataFrame:
    """corner_stats for every lap, long format, with TimeLost vs the quickest lap through each corner."""
    frames = [corner_stats(tel, zones).assign(Lap=label) for label, tel in laps.items()]
    out = pd.concat(frames, ignore_index=True)
    out["TimeLost"] = out["Time"] - out.groupby("Corner")["Time"].transform("min")
    return out


def minisector_leaders(laps: list[pd.DataFrame], n: int = 25) -> tuple[np.ndarray, np.ndarray]:
    """Split the lap into `n` equal mini-sectors. Returns the sector edges (m) and,
    per sector, the index of the lap that was quickest through it."""
    end = min(t["Distance"].max() for t in laps)
    edges = np.linspace(0.0, end, n + 1)
    times = np.vstack([np.diff(np.interp(edges, t["Distance"], t["Seconds"])) for t in laps])
    return edges, times.argmin(axis=0)


def window(tel: pd.DataFrame, start: float, end: float) -> pd.DataFrame:
    """Telemetry between two distances."""
    return tel[(tel["Distance"] >= start) & (tel["Distance"] <= end)]
