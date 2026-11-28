from pathlib import Path

import pandas as pd
import pytest

from pitwall.fantasy.optimiser import optimise

CSV = Path(__file__).resolve().parents[1] / "data" / "fantasy.csv"


@pytest.fixture
def pool():
    return pd.read_csv(CSV, comment="#")


def test_team_is_valid(pool):
    t = optimise(pool, budget=100)
    assert len(t.drivers) == 5 and len(t.constructors) == 2
    assert t.cost <= 100
    assert t.boosted in t.drivers


def test_more_budget_never_worse(pool):
    assert optimise(pool, budget=120).expected_points >= optimise(pool, budget=100).expected_points


def test_exclude_and_must_have(pool):
    t = optimise(pool, budget=100, must_have=["Fernando Alonso"], exclude=["Red Bull"])
    assert "Fernando Alonso" in t.drivers and "Red Bull" not in t.constructors


def test_unknown_name_is_an_error(pool):
    with pytest.raises(ValueError, match="Unknown"):
        optimise(pool, budget=100, must_have=["Not A Driver"])


def test_impossible_budget(pool):
    with pytest.raises(ValueError):
        optimise(pool, budget=10)
