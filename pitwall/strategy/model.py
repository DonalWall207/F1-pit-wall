"""Tyre degradation model and pit strategy search.

Model: for each compound, fuel- and car-corrected lap time is linear in tyre age:
    lap_time(age) = base + deg * age
That's deliberately simple. It's a solid v1 and easy to improve later
(quadratic "cliff", track evolution, per-team models).
"""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations_with_replacement, product

import numpy as np
import pandas as pd

from pitwall.data import lap_seconds

# Lap time lost per lap of fuel still on board. Roughly 0.03-0.04 s/lap is a
# common rule of thumb; tune it per track if you have better numbers.
FUEL_EFFECT = 0.035


@dataclass(frozen=True)
class TyreModel:
    compound: str
    base: float      # corrected lap time on a brand-new tyre (s)
    deg: float       # seconds lost per lap of tyre age
    n_laps: int      # laps used for the fit

    def lap(self, age: int | np.ndarray) -> float | np.ndarray:
        return self.base + self.deg * age

    def stint_time(self, n: int, start_age: int = 1) -> float:
        """Total time for n laps starting at tyre age `start_age`."""
        ages = np.arange(start_age, start_age + n)
        return float(self.lap(ages).sum())


def clean_laps(laps: pd.DataFrame) -> pd.DataFrame:
    """Keep representative green-flag laps: no pit in/out, no SC/VSC, no outliers."""
    df = laps.copy()
    df["Sec"] = lap_seconds(df)
    df = df[df["Sec"].notna() & df["PitInTime"].isna() & df["PitOutTime"].isna()]
    if "TrackStatus" in df:
        df = df[df["TrackStatus"].astype(str) == "1"]
    if "IsAccurate" in df:
        df = df[df["IsAccurate"].fillna(True).astype(bool)]
    df = df[df["Compound"].isin(["SOFT", "MEDIUM", "HARD"])]
    df = df[df["Sec"] < df.groupby("Driver")["Sec"].transform("min") * 1.07]
    return df


def fit_degradation(laps: pd.DataFrame, fuel_effect: float = FUEL_EFFECT,
                    min_laps: int = 15) -> dict[str, TyreModel]:
    df = clean_laps(laps)
    if df.empty:
        return {}
    total = int(laps["LapNumber"].max())
    # 1) Fuel correction: early laps are slower because the car is heavier.
    df["Corr"] = df["Sec"] - fuel_effect * (total - df["LapNumber"])
    # 2) Car correction: remove each driver's average pace so we compare tyres, not cars.
    df["Corr"] = df["Corr"] - df.groupby("Driver")["Corr"].transform("mean") + df["Corr"].mean()

    models = {}
    for compound, g in df.groupby("Compound"):
        if len(g) < min_laps:
            continue
        deg, base = np.polyfit(g["TyreLife"].astype(float), g["Corr"], 1)
        models[compound] = TyreModel(compound, float(base), float(max(deg, 0.0)), len(g))
    return models


@dataclass(frozen=True)
class Strategy:
    compounds: tuple[str, ...]
    stop_laps: tuple[int, ...]
    total_time: float

    def describe(self) -> str:
        stints, prev = [], 0
        for c, s in zip(self.compounds, self.stop_laps + (None,)):
            end = s if s is not None else "end"
            stints.append(f"{c[0]} (L{prev + 1}-{end})")
            prev = s or prev
        return " -> ".join(stints)


def best_strategies(models: dict[str, TyreModel], race_laps: int, pit_loss: float,
                    max_stops: int = 2, min_stint: int = 8, top: int = 5) -> list[Strategy]:
    """Brute-force every 1- and 2-stop plan; must use at least two different compounds."""
    results: list[Strategy] = []
    names = list(models)
    for stops in range(1, max_stops + 1):
        for combo in product(names, repeat=stops + 1):
            if len(set(combo)) < 2:
                continue  # dry-race rule: two different compounds
            for cuts in _stop_laps(race_laps, stops, min_stint):
                bounds = (0,) + cuts + (race_laps,)
                t = sum(models[c].stint_time(bounds[i + 1] - bounds[i]) for i, c in enumerate(combo))
                results.append(Strategy(combo, cuts, t + stops * pit_loss))
    results.sort(key=lambda s: s.total_time)
    # keep the best plan per compound order so the list isn't one strategy shifted by a lap
    seen, out = set(), []
    for s in results:
        if s.compounds not in seen:
            seen.add(s.compounds)
            out.append(s)
        if len(out) == top:
            break
    return out


def _stop_laps(race_laps: int, stops: int, min_stint: int):
    for cuts in combinations_with_replacement(range(min_stint, race_laps - min_stint + 1), stops):
        bounds = (0,) + cuts + (race_laps,)
        if all(bounds[i + 1] - bounds[i] >= min_stint for i in range(len(bounds) - 1)):
            yield cuts


def undercut_gain(current: TyreModel, current_age: int, fresh: TyreModel,
                  laps_until_rival_stops: int = 1, out_lap_penalty: float = 1.5) -> float:
    """Seconds gained by pitting now vs a rival on the same tyres who stops k laps later.

    Positive and larger than the gap to the car ahead -> the undercut should work.
    `out_lap_penalty` covers tyre warm-up on the first lap of a new set.
    """
    k = laps_until_rival_stops
    rival = current.stint_time(k, start_age=current_age + 1)
    us = fresh.stint_time(k, start_age=1) + out_lap_penalty
    return rival - us
