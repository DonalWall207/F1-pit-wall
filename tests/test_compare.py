import numpy as np
import pandas as pd
import pytest

from pitwall.compare import format_laptime, time_delta


def lap(speed_ms: float, length=5000.0, hz=4):
    t = np.arange(0, length / speed_ms, 1 / hz)
    return pd.DataFrame({"Seconds": t, "Distance": t * speed_ms})


def test_delta_constant_speed():
    ref, slow = lap(50.0), lap(40.0)  # 100 s vs 125 s over 5 km
    d = time_delta(ref, slow)
    assert d["Delta"].iloc[0] == pytest.approx(0, abs=1e-9)
    # at distance x the gap is x/40 - x/50
    x = d["Distance"].iloc[-1]
    assert d["Delta"].iloc[-1] == pytest.approx(x / 40 - x / 50, rel=1e-3)
    assert (d["Delta"].diff().dropna() >= 0).all()


def test_delta_is_antisymmetric():
    a, b = lap(50.0), lap(45.0)
    assert np.allclose(time_delta(a, b)["Delta"], -time_delta(b, a)["Delta"])


def test_format_laptime():
    assert format_laptime(83.456) == "1:23.456"
    assert format_laptime(59.9) == "0:59.900"
