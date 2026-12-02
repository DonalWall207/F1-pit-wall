"""F1 Fantasy team optimiser (integer linear programme, solved with SciPy's HiGHS MILP solver).

Pick N drivers + M constructors under a budget to maximise expected points,
with one driver getting a points multiplier (the "boost" chip).

Input columns: name, type (driver|constructor), price, expected_points.
Rules change between seasons, so team size, budget and boost are all parameters.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp


@dataclass
class Team:
    drivers: list[str]
    constructors: list[str]
    boosted: str
    cost: float
    expected_points: float


def optimise(df: pd.DataFrame, budget: float = 100.0, n_drivers: int = 5,
             n_constructors: int = 2, boost: float = 2.0,
             must_have: list[str] | None = None, exclude: list[str] | None = None) -> Team:
    df = df.reset_index(drop=True)
    n = len(df)
    is_drv = (df["type"] == "driver").to_numpy()
    drv_idx = np.flatnonzero(is_drv)
    m = len(drv_idx)
    pts = df["expected_points"].to_numpy(float)
    price = df["price"].to_numpy(float)

    # Variables: x[0..n) = pick item, b[0..m) = boost driver drv_idx[k]
    c = -np.concatenate([pts, (boost - 1) * pts[drv_idx]])  # milp minimises
    rows, lo, hi = [], [], []

    def add(row, low, high):
        rows.append(row); lo.append(low); hi.append(high)

    add(np.concatenate([price, np.zeros(m)]), -np.inf, budget)
    add(np.concatenate([is_drv.astype(float), np.zeros(m)]), n_drivers, n_drivers)
    add(np.concatenate([(~is_drv).astype(float), np.zeros(m)]), n_constructors, n_constructors)
    add(np.concatenate([np.zeros(n), np.ones(m)]), 1, 1)
    for k, i in enumerate(drv_idx):  # can only boost a driver you picked: b_k - x_i <= 0
        row = np.zeros(n + m); row[n + k] = 1; row[i] = -1
        add(row, -np.inf, 0)

    lb, ub = np.zeros(n + m), np.ones(n + m)
    names = df["name"].to_numpy()
    unknown = sorted((set(must_have or []) | set(exclude or [])) - set(names))
    if unknown:
        raise ValueError(f"Unknown name(s), check spelling against the CSV: {', '.join(unknown)}")
    ub[:n][np.isin(names, list(exclude or []))] = 0
    lb[:n][np.isin(names, list(must_have or []))] = 1

    res = milp(c, constraints=LinearConstraint(np.array(rows), lo, hi),
               integrality=np.ones(n + m), bounds=Bounds(lb, ub))
    if not res.success:
        raise ValueError(f"No valid team: {res.message} (budget too low?)")

    x = res.x[:n] > 0.5
    boosted = names[drv_idx[int(np.argmax(res.x[n:]))]]
    return Team(
        drivers=list(names[x & is_drv]),
        constructors=list(names[x & ~is_drv]),
        boosted=str(boosted),
        cost=float(price[x].sum()),
        expected_points=float(-res.fun),
    )
