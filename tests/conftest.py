"""Synthetic race data so tests run offline, with no F1 API calls."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

TRUE_DEG = {"SOFT": 0.12, "MEDIUM": 0.07, "HARD": 0.04}
TRUE_BASE = {"SOFT": 80.0, "MEDIUM": 80.5, "HARD": 81.0}
FUEL = 0.035


def make_race(n_drivers=10, laps=50, seed=0):
    rng = np.random.default_rng(seed)
    plans = [("MEDIUM", 20, "HARD"), ("SOFT", 15, "HARD"), ("HARD", 28, "MEDIUM")]
    rows = []
    for d in range(n_drivers):
        drv = f"D{d:02d}"
        car = d * 0.15  # car pace offset
        c1, stop, c2 = plans[d % len(plans)]
        t = 0.0
        for lap in range(1, laps + 1):
            stint, comp, age = (1, c1, lap) if lap <= stop else (2, c2, lap - stop)
            sec = (TRUE_BASE[comp] + TRUE_DEG[comp] * age + FUEL * (laps - lap) + car
                   + rng.normal(0, 0.15))
            pit_in = pd.Timedelta(seconds=t + sec) if lap == stop else pd.NaT
            pit_out = pd.Timedelta(seconds=t) if lap == stop + 1 else pd.NaT
            if lap == stop:
                sec += 10
            if lap == stop + 1:
                sec += 12
            t += sec
            rows.append(dict(Driver=drv, LapNumber=lap, LapTime=pd.Timedelta(seconds=sec),
                             Time=pd.Timedelta(seconds=t), Stint=stint, Compound=comp,
                             TyreLife=float(age), PitInTime=pit_in, PitOutTime=pit_out,
                             TrackStatus="1", IsAccurate=True))
    df = pd.DataFrame(rows)
    df["Position"] = df.groupby("LapNumber")["Time"].rank(method="first").astype(int)
    return df


@pytest.fixture
def race_laps():
    return make_race()


@pytest.fixture
def fake_session(race_laps):
    last = race_laps[race_laps["LapNumber"] == race_laps["LapNumber"].max()]
    results = pd.DataFrame({"Abbreviation": last["Driver"], "Position": last["Position"].astype(float)})
    return SimpleNamespace(laps=race_laps, results=results, event={"EventName": "Test GP"})
