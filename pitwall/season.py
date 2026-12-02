"""Season statistics from Jolpica results (see pitwall.data.season_results).

Every function takes plain DataFrames with Jolpica's columns, so it can be
tested offline: round, driverCode, constructorName, position, positionText,
points, grid, fastestLapRank.
"""
from __future__ import annotations

import pandas as pd

# positionText for a driver who wasn't classified: Retired, Disqualified, Excluded, Withdrawn, Failed to qualify, Not classified
NOT_CLASSIFIED = {"R", "D", "E", "W", "F", "N"}


def points_progression(race: pd.DataFrame, sprint: pd.DataFrame | None = None,
                       by: str = "driverCode") -> pd.DataFrame:
    """Cumulative points after each round (rows) per driver or team (columns), sprints included."""
    frames = [race[["round", by, "points"]]]
    if sprint is not None and len(sprint):
        frames.append(sprint[["round", by, "points"]])
    df = pd.concat(frames)
    table = df.pivot_table(index="round", columns=by, values="points", aggfunc="sum", fill_value=0)
    return table.sort_index().cumsum()


def driver_summary(race: pd.DataFrame, quali: pd.DataFrame | None = None,
                   sprint: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per driver code: starts, wins, podiums, poles, points, DNFs, average finish and more."""
    r = race.copy()
    r["dnf"] = r["positionText"].astype(str).isin(NOT_CLASSIFIED)
    r["gained"] = (r["grid"] - r["position"]).where(r["grid"] > 0)
    r["fastest"] = r.get("fastestLapRank", pd.Series(dtype=float)) == 1
    g = r.groupby("driverCode")
    out = pd.DataFrame({
        "Starts": g.size(),
        "Wins": g["position"].apply(lambda p: int((p == 1).sum())),
        "Podiums": g["position"].apply(lambda p: int((p <= 3).sum())),
        "Points": g["points"].sum(),
        "DNFs": g["dnf"].sum().astype(int),
        "AvgFinish": r[~r["dnf"]].groupby("driverCode")["position"].mean(),
        "BestFinish": g["position"].min(),
        "AvgGained": g["gained"].mean(),
        "FastestLaps": g["fastest"].sum().astype(int),
    })
    if sprint is not None and len(sprint):
        out["Points"] = out["Points"].add(sprint.groupby("driverCode")["points"].sum(), fill_value=0)
    if quali is not None and len(quali):
        q = quali.groupby("driverCode")["position"]
        out["Poles"] = q.apply(lambda p: int((p == 1).sum()))
        out["AvgQuali"] = q.mean()
    out["Poles"] = out.get("Poles", pd.Series(0, index=out.index)).fillna(0).astype(int)
    return out.sort_values("Points", ascending=False)


def _duel(df: pd.DataFrame, a: str, b: str) -> tuple[int, int]:
    p = (df[df["driverCode"].isin([a, b])]
         .pivot_table(index="round", columns="driverCode", values="position").dropna())
    if a not in p or b not in p:
        return 0, 0
    return int((p[a] < p[b]).sum()), int((p[b] < p[a]).sum())


def head_to_head(race: pd.DataFrame, quali: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    """Who finished ahead, round by round, in qualifying and the race. Rows: metric; columns: a, b."""
    rows = {"Qualifying": _duel(quali, a, b), "Race": _duel(race, a, b)}
    return pd.DataFrame(rows, index=[a, b]).T


def teammate_battles(quali: pd.DataFrame) -> pd.DataFrame:
    """Qualifying head-to-head for each pair of teammates who raced together at least once."""
    rows = []
    for team, df in quali.groupby("constructorName"):
        drivers = df["driverCode"].value_counts()
        if len(drivers) < 2:
            continue
        a, b = drivers.index[:2]  # the two regulars
        wa, wb = _duel(df, a, b)
        if wa + wb:
            rows.append({"Team": team, "A": a, "B": b, "WinsA": wa, "WinsB": wb})
    return pd.DataFrame(rows, columns=["Team", "A", "B", "WinsA", "WinsB"])


def finish_grid(race: pd.DataFrame) -> pd.DataFrame:
    """Finishing position per driver (rows) and round (columns); NaN where not classified."""
    r = race.copy()
    r.loc[r["positionText"].astype(str).isin(NOT_CLASSIFIED), "position"] = float("nan")
    return r.pivot_table(index="driverCode", columns="round", values="position")


def recent_form(race: pd.DataFrame, sprint: pd.DataFrame | None = None,
                by: str = "driverCode", last: int = 5) -> pd.Series:
    """Average points per race weekend over the last `last` rounds (sprint points included)."""
    rounds = sorted(race["round"].unique())[-last:]
    pts = points_progression(race[race["round"].isin(rounds)],
                             None if sprint is None else sprint[sprint["round"].isin(rounds)], by)
    return pts.iloc[-1] / len(rounds) if len(pts) else pd.Series(dtype=float)
