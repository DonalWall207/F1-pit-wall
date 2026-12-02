import pandas as pd
import pytest

from pitwall.fantasy.optimiser import optimise

DRIVERS = [("Max Verstappen", 29.4, 58), ("Lando Norris", 26.3, 33), ("Kimi Antonelli", 27.7, 31),
           ("Lewis Hamilton", 25.4, 32), ("Oscar Piastri", 22.8, 27), ("Isack Hadjar", 16.7, 18),
           ("Liam Lawson", 12.3, 16), ("Pierre Gasly", 9.0, 11), ("Carlos Sainz", 8.4, 11),
           ("Gabriel Bortoleto", 7.0, 11), ("Fernando Alonso", 4.2, 2), ("Alexander Albon", 3.8, 4)]
TEAMS = [("Red Bull", 33.9, 81), ("McLaren", 33.6, 69), ("Mercedes", 34.0, 67), ("Ferrari", 29.4, 62),
         ("Audi", 12.8, 29), ("Williams", 13.8, 16), ("Aston Martin", 3.3, -1)]


@pytest.fixture
def pool():
    rows = [(n, "driver", p, e) for n, p, e in DRIVERS] + [(n, "constructor", p, e) for n, p, e in TEAMS]
    return pd.DataFrame(rows, columns=["name", "type", "price", "expected_points"])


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
