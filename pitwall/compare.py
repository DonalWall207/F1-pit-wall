"""Head-to-head driver comparison: fastest-lap telemetry, time delta, track dominance, lap times.

Functions take plain DataFrames where possible so they can be tested offline.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from pitwall.data import lap_seconds

TELEMETRY_COLS = ["Distance", "Speed", "Throttle", "Brake", "nGear", "RPM", "DRS", "X", "Y"]


def fastest_lap_telemetry(session, driver: str) -> tuple[pd.Series, pd.DataFrame]:
    """The driver's fastest lap and its telemetry (car data merged with track position)."""
    lap = session.laps.pick_drivers(driver).pick_fastest()
    if lap is None or (hasattr(lap, "empty") and lap.empty):
        raise ValueError(f"{driver} has no timed lap in this session")
    tel = lap.get_telemetry()
    if "Distance" not in tel:
        tel = tel.add_distance()
    tel["Seconds"] = tel["Time"].dt.total_seconds()
    tel["Brake"] = tel["Brake"].astype(float)
    return lap, tel[[c for c in TELEMETRY_COLS if c in tel] + ["Seconds"]].reset_index(drop=True)


def time_delta(ref: pd.DataFrame, other: pd.DataFrame, step: float = 5.0) -> pd.DataFrame:
    """Gap of `other` to `ref` (seconds, positive = `other` is behind) along the lap.

    Both frames need Distance and Seconds columns. Each lap's elapsed time is
    interpolated onto a shared distance grid, so the samples don't need to line up.
    """
    end = min(ref["Distance"].max(), other["Distance"].max())
    grid = np.arange(0.0, end, step)
    t_ref = np.interp(grid, ref["Distance"], ref["Seconds"])
    t_other = np.interp(grid, other["Distance"], other["Seconds"])
    return pd.DataFrame({"Distance": grid, "Delta": t_other - t_ref})


def minisector_dominance(a: pd.DataFrame, b: pd.DataFrame, n: int = 25) -> tuple[pd.DataFrame, np.ndarray]:
    """Split the lap into `n` equal-distance mini-sectors and find who was quicker through each.

    Returns `a`'s track points (X, Y, Distance) tagged with Sector and Faster (0 = a, 1 = b),
    and the time each driver lost (+) or gained (-) to the other per sector, from `a`'s view.
    """
    end = min(a["Distance"].max(), b["Distance"].max())
    edges = np.linspace(0.0, end, n + 1)
    ta = np.diff(np.interp(edges, a["Distance"], a["Seconds"]))
    tb = np.diff(np.interp(edges, b["Distance"], b["Seconds"]))
    faster = (tb < ta).astype(int)
    track = a[["X", "Y", "Distance"]].copy()
    track["Sector"] = np.clip(np.searchsorted(edges, track["Distance"], side="right") - 1, 0, n - 1)
    track["Faster"] = faster[track["Sector"]]
    return track, ta - tb


def lap_times(session, drivers: list[str], clean_only: bool = True) -> pd.DataFrame:
    """Lap number, lap time (s) and compound per driver. `clean_only` drops pit and slow laps."""
    laps = session.laps.pick_drivers(drivers)
    if clean_only:
        laps = laps.pick_wo_box().pick_quicklaps()
    out = pd.DataFrame({
        "Driver": laps["Driver"],
        "LapNumber": laps["LapNumber"],
        "LapTime": lap_seconds(laps),
        "Compound": laps["Compound"],
    })
    return out.dropna(subset=["LapTime"])


def sector_times(lap: pd.Series) -> list[float | None]:
    """Sector 1-3 times in seconds (None where missing)."""
    out = []
    for k in ("Sector1Time", "Sector2Time", "Sector3Time"):
        v = lap.get(k)
        out.append(None if v is None or pd.isna(v) else v.total_seconds())
    return out


def format_laptime(seconds: float) -> str:
    m, s = divmod(float(seconds), 60)
    return f"{int(m)}:{s:06.3f}"
