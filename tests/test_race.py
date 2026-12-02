import numpy as np
import pandas as pd

from pitwall import race
from pitwall.compare import minisector_dominance


def make_laps():
    rows = []
    for drv, pace, stop in (("AAA", 90.0, 3), ("BBB", 91.0, 4)):
        t = 0.0
        for lap in range(1, 7):
            t += pace + (20 if lap == stop else 0)
            rows.append(dict(Driver=drv, LapNumber=lap, Stint=1 if lap <= stop else 2,
                             Compound="MEDIUM" if lap <= stop else "HARD",
                             Time=pd.Timedelta(seconds=t), LapTime=pd.Timedelta(seconds=pace + (20 if lap == stop else 0)),
                             PitInTime=pd.Timedelta(seconds=t) if lap == stop else pd.NaT, PitOutTime=pd.NaT))
    return pd.DataFrame(rows)


def test_stints():
    s = race.stints(make_laps())
    a = s[s["Driver"] == "AAA"]
    assert a["Compound"].tolist() == ["MEDIUM", "HARD"]
    assert a["Laps"].tolist() == [3, 3] and a["Start"].tolist() == [1, 4]


def test_gap_to_leader():
    g = race.gap_to_leader(make_laps())
    assert (g.groupby("LapNumber")["Gap"].min() == 0).all()  # someone leads every lap
    assert g[(g["Driver"] == "AAA") & (g["LapNumber"] == 3)]["Gap"].iloc[0] == 17.0  # AAA pits, BBB leads
    assert g[(g["Driver"] == "BBB") & (g["LapNumber"] == 2)]["Gap"].iloc[0] == 2.0


def test_race_pace_drops_pit_laps():
    p = race.race_pace(make_laps())
    assert p["LapTime"].max() < 100 and len(p) == 10


def test_places_gained_pit_lane_start():
    res = pd.DataFrame({"Abbreviation": ["AAA", "BBB", "CCC"], "GridPosition": [3, 1, 0],
                        "Position": [1, 2, 3]})
    g = race.places_gained(res).set_index("Driver")
    assert g.loc["AAA", "Gained"] == 2 and g.loc["BBB", "Gained"] == -1
    assert g.loc["CCC", "Grid"] == 3  # pit lane start counts as last


def test_minisector_dominance():
    d = np.linspace(0, 1000, 201)
    a = pd.DataFrame({"Distance": d, "Seconds": d / 50, "X": d, "Y": 0.0})
    # b is quicker over the first half, slower over the second
    tb = np.where(d < 500, d / 60, 500 / 60 + (d - 500) / 40)
    b = pd.DataFrame({"Distance": d, "Seconds": tb})
    track, gains = minisector_dominance(a, b, n=10)
    assert (gains[:5] > 0).all() and (gains[5:] < 0).all()
    assert set(track[track["Distance"] < 450]["Faster"]) == {1}
    assert set(track[track["Distance"] > 550]["Faster"]) == {0}
