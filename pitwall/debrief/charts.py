"""Race debrief charts. Each function takes a loaded session and returns a Figure.

Chart code works on plain pandas operations on `session.laps`, so it can be
tested with synthetic data (see tests/test_charts.py).
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from pitwall.data import lap_seconds

FALLBACK_COMPOUNDS = {
    "SOFT": "#da291c", "MEDIUM": "#ffd12e", "HARD": "#f0f0ec",
    "INTERMEDIATE": "#43b02a", "WET": "#0067ad",
}

plt.style.use("dark_background")


def _driver_color(abbr: str, session) -> str | None:
    try:
        import fastf1.plotting
        return fastf1.plotting.get_driver_color(abbr, session)
    except Exception:
        return None  # let matplotlib pick


def _compound_color(compound: str, session) -> str:
    try:
        import fastf1.plotting
        return fastf1.plotting.get_compound_color(compound, session)
    except Exception:
        return FALLBACK_COMPOUNDS.get(str(compound).upper(), "#888888")


def finishing_order(session) -> list[str]:
    """Driver abbreviations in finishing order (falls back to last-lap position)."""
    res = getattr(session, "results", None)
    if res is not None and len(res) and "Abbreviation" in res:
        return list(res.sort_values("Position")["Abbreviation"])
    laps = session.laps
    last = laps.sort_values("LapNumber").groupby("Driver").tail(1)
    return list(last.sort_values("Position")["Driver"])


def position_chart(session):
    laps = session.laps
    fig, ax = plt.subplots(figsize=(11, 6))
    for drv in finishing_order(session):
        d = laps[laps["Driver"] == drv].sort_values("LapNumber")
        if d.empty:
            continue
        ax.plot(d["LapNumber"], d["Position"], label=drv, color=_driver_color(drv, session), lw=1.6)
    ax.invert_yaxis()
    ax.set_yticks(range(1, 21))
    ax.set_xlabel("Lap")
    ax.set_ylabel("Position")
    ax.set_title("Position changes")
    ax.legend(bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=8)
    fig.tight_layout()
    return fig


def tyre_strategy_chart(session):
    laps = session.laps
    order = finishing_order(session)
    stints = (laps.groupby(["Driver", "Stint", "Compound"], as_index=False)
                  .agg(Laps=("LapNumber", "count"), Start=("LapNumber", "min")))
    fig, ax = plt.subplots(figsize=(10, 7))
    for i, drv in enumerate(order):
        for _, s in stints[stints["Driver"] == drv].sort_values("Stint").iterrows():
            ax.barh(i, s["Laps"], left=s["Start"] - 1, color=_compound_color(s["Compound"], session),
                    edgecolor="black")
    ax.set_yticks(range(len(order)), order)
    ax.invert_yaxis()
    ax.set_xlabel("Lap")
    ax.set_title("Tyre strategy")
    handles = [plt.Rectangle((0, 0), 1, 1, color=FALLBACK_COMPOUNDS[c]) for c in FALLBACK_COMPOUNDS]
    ax.legend(handles, FALLBACK_COMPOUNDS.keys(), bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=8)
    fig.tight_layout()
    return fig


def race_pace_chart(session, top_n: int = 10):
    """Box plot of green-flag lap times for the top finishers (pit laps removed)."""
    laps = session.laps.copy()
    laps["Sec"] = lap_seconds(laps)
    clean = laps[laps["PitInTime"].isna() & laps["PitOutTime"].isna() & laps["Sec"].notna()]
    if "TrackStatus" in clean:
        clean = clean[clean["TrackStatus"].astype(str) == "1"]
    # drop outliers: anything 7% slower than the driver's fastest lap
    clean = clean[clean["Sec"] < clean.groupby("Driver")["Sec"].transform("min") * 1.07]
    drivers = [d for d in finishing_order(session)[:top_n] if d in set(clean["Driver"])]
    drivers.sort(key=lambda d: clean.loc[clean["Driver"] == d, "Sec"].median())
    data = [clean.loc[clean["Driver"] == d, "Sec"] for d in drivers]
    fig, ax = plt.subplots(figsize=(11, 6))
    bp = ax.boxplot(data, patch_artist=True, showfliers=False)
    ax.set_xticks(range(1, len(drivers) + 1), drivers)
    for patch, d in zip(bp["boxes"], drivers):
        patch.set_facecolor(_driver_color(d, session) or "#666666")
    ax.set_ylabel("Lap time (s)")
    ax.set_title(f"Race pace, top {top_n} finishers (green-flag laps)")
    fig.tight_layout()
    return fig


def gap_to_leader_chart(session, top_n: int = 10):
    laps = session.laps.copy()
    laps["T"] = laps["Time"].dt.total_seconds() if pd.api.types.is_timedelta64_dtype(laps["Time"]) else laps["Time"]
    leader_t = laps.groupby("LapNumber")["T"].min()
    laps["Gap"] = laps["T"] - laps["LapNumber"].map(leader_t)
    fig, ax = plt.subplots(figsize=(11, 6))
    for drv in finishing_order(session)[:top_n]:
        d = laps[laps["Driver"] == drv].sort_values("LapNumber")
        ax.plot(d["LapNumber"], d["Gap"], label=drv, color=_driver_color(drv, session), lw=1.6)
    ax.invert_yaxis()
    ax.set_xlabel("Lap")
    ax.set_ylabel("Gap to leader (s)")
    ax.set_title(f"Gap to leader, top {top_n}")
    ax.legend(bbox_to_anchor=(1.01, 1), loc="upper left", fontsize=8)
    fig.tight_layout()
    return fig


def quali_overlay_chart(quali_session):
    """Speed trace of pole vs P2 fastest laps. Needs telemetry=True when loading."""
    order = finishing_order(quali_session)[:2]
    fig, ax = plt.subplots(figsize=(11, 5))
    for drv in order:
        lap = quali_session.laps.pick_drivers(drv).pick_fastest()
        tel = lap.get_car_data().add_distance()
        ax.plot(tel["Distance"], tel["Speed"], label=f"{drv} {lap['LapTime'].total_seconds():.3f}s",
                color=_driver_color(drv, quali_session), lw=1.4)
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Speed (km/h)")
    ax.set_title("Qualifying: pole vs P2")
    ax.legend()
    fig.tight_layout()
    return fig


RACE_CHARTS = {
    "positions": position_chart,
    "tyres": tyre_strategy_chart,
    "pace": race_pace_chart,
    "gaps": gap_to_leader_chart,
}
