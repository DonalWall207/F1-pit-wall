"""Head-to-head driver comparison: fastest-lap telemetry, time delta and lap times.

Functions take plain DataFrames where possible so they can be tested offline.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from pitwall.data import lap_seconds

TELEMETRY_COLS = ["Distance", "Speed", "Throttle", "Brake", "nGear", "RPM", "DRS"]


def fastest_lap_telemetry(session, driver: str) -> tuple[pd.Series, pd.DataFrame]:
    """The driver's fastest lap and its car telemetry, with distance and elapsed seconds."""
    lap = session.laps.pick_drivers(driver).pick_fastest()
    if lap is None or (hasattr(lap, "empty") and lap.empty):
        raise ValueError(f"{driver} has no timed lap in this session")
    tel = lap.get_car_data().add_distance()
    tel["Seconds"] = tel["Time"].dt.total_seconds()
    tel["Brake"] = tel["Brake"].astype(float)
    return lap, tel[[c for c in TELEMETRY_COLS if c in tel] + ["Seconds"]]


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


def format_laptime(seconds: float) -> str:
    m, s = divmod(float(seconds), 60)
    return f"{int(m)}:{s:06.3f}"
