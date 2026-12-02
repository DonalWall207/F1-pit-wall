import numpy as np
import pandas as pd
import pytest

from pitwall.corners import compare_corners, corner_stats, corner_zones, minisector_leaders
from pitwall.data import circuit_key, match_event


def lap(length=3000.0, slow_at=1000.0, apex_speed=100.0, top=300.0, brake_from=200.0, pace=1.0):
    """A lap with one corner at `slow_at`: speed dips to `apex_speed`, braking `brake_from` m before."""
    d = np.arange(0, length + 1, 5.0)
    speed = np.full_like(d, top)
    dip = np.abs(d - slow_at) < 150
    speed[dip] = apex_speed + (top - apex_speed) * np.abs(d[dip] - slow_at) / 150
    brake = ((d >= slow_at - brake_from) & (d <= slow_at)).astype(float)
    secs = np.concatenate([[0], np.cumsum(np.diff(d) / (speed[1:] / 3.6))]) * pace
    return pd.DataFrame({"Distance": d, "Speed": speed, "Brake": brake, "Throttle": 100 - 100 * brake,
                         "nGear": np.where(dip, 3, 8), "Seconds": secs})


CORNERS = pd.DataFrame({"Number": [1, 2], "Letter": ["", "A"], "Distance": [1000.0, 2000.0]})


def test_zones_are_capped_and_ordered():
    z = corner_zones(CORNERS, 3000)
    assert list(z["Corner"]) == ["T1", "T2A"]
    assert z.loc[0, "Start"] == 750 and z.loc[0, "End"] == 1250  # capped at 250 m either side
    assert z.loc[1, "Start"] == 1750 and z.loc[1, "End"] == 2250


def test_zones_meet_halfway_when_corners_are_close():
    z = corner_zones(pd.DataFrame({"Number": [1, 2], "Letter": ["", ""], "Distance": [1000.0, 1100.0]}), 3000)
    assert z.loc[0, "End"] == 1050 and z.loc[1, "Start"] == 1050


def test_corner_stats():
    s = corner_stats(lap(apex_speed=90, brake_from=180), corner_zones(CORNERS, 3000)).set_index("Corner")
    assert s.loc["T1", "MinSpeed"] == pytest.approx(90)
    assert s.loc["T1", "BrakePoint"] == pytest.approx(180)
    assert s.loc["T1", "Gear"] == 3
    assert np.isnan(s.loc["T2A", "BrakePoint"])  # flat out through T2A
    assert s.loc["T2A", "MinSpeed"] == pytest.approx(300)


def test_compare_corners_time_lost():
    zones = corner_zones(CORNERS, 3000)
    cmp = compare_corners({"fast": lap(apex_speed=120), "slow": lap(apex_speed=80)}, zones)
    t1 = cmp[cmp["Corner"] == "T1"].set_index("Lap")
    assert t1.loc["fast", "TimeLost"] == 0 and t1.loc["slow", "TimeLost"] > 0.1
    t2 = cmp[cmp["Corner"] == "T2A"].set_index("Lap")
    assert t2["TimeLost"].abs().max() < 1e-9  # identical through the straight-line corner


def test_minisector_leaders():
    a, b = lap(apex_speed=120), lap(apex_speed=80)
    edges, leader = minisector_leaders([b, a], n=30)
    corner_sector = np.searchsorted(edges, 1000) - 1
    assert leader[corner_sector] == 1  # lap a (index 1) is quicker through the corner


def test_circuit_matching_across_seasons():
    sched = pd.DataFrame({"Location": ["Miami", "Yas Island", "Monaco", "São Paulo", "Monza"],
                          "Country": ["USA", "UAE", "Monaco", "Brazil", "Italy"]})
    assert match_event(sched, "Miami Gardens")["Location"] == "Miami"
    assert match_event(sched, "Yas Marina")["Location"] == "Yas Island"
    assert match_event(sched, "Monte Carlo")["Location"] == "Monaco"
    assert match_event(sched, "Sao Paulo")["Location"] == "São Paulo"
    assert match_event(sched, "Madrid") is None
    assert circuit_key("Montréal") == "montreal"
