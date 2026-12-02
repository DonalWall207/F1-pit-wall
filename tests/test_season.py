import pandas as pd
import pytest

from pitwall import season


@pytest.fixture
def race():
    # Two rounds, three drivers. AAA and BBB are teammates.
    rows = [
        (1, "AAA", "Red", 1, "1", 25, 2, 1), (1, "BBB", "Red", 2, "2", 18, 1, 2), (1, "CCC", "Blue", 3, "R", 0, 3, 3),
        (2, "BBB", "Red", 1, "1", 25, 3, 2), (2, "CCC", "Blue", 2, "2", 18, 1, 1), (2, "AAA", "Red", 3, "3", 15, 2, 3),
    ]
    return pd.DataFrame(rows, columns=["round", "driverCode", "constructorName", "position", "positionText",
                                       "points", "grid", "fastestLapRank"])


@pytest.fixture
def quali():
    rows = [(1, "BBB", "Red", 1), (1, "AAA", "Red", 2), (1, "CCC", "Blue", 3),
            (2, "CCC", "Blue", 1), (2, "AAA", "Red", 2), (2, "BBB", "Red", 3)]
    return pd.DataFrame(rows, columns=["round", "driverCode", "constructorName", "position"])


@pytest.fixture
def sprint():
    return pd.DataFrame({"round": [2, 2], "driverCode": ["CCC", "AAA"],
                         "constructorName": ["Blue", "Red"], "points": [8, 7]})


def test_points_progression_is_cumulative_with_sprints(race, sprint):
    p = season.points_progression(race, sprint)
    assert p.loc[1].to_dict() == {"AAA": 25, "BBB": 18, "CCC": 0}
    assert p.loc[2].to_dict() == {"AAA": 47, "BBB": 43, "CCC": 26}


def test_constructor_progression(race):
    p = season.points_progression(race, by="constructorName")
    assert p.loc[2, "Red"] == 25 + 18 + 25 + 15


def test_driver_summary(race, quali, sprint):
    s = season.driver_summary(race, quali, sprint)
    assert list(s.index) == ["AAA", "BBB", "CCC"]  # sorted by points
    assert s.loc["AAA", "Wins"] == 1 and s.loc["AAA", "Podiums"] == 2
    assert s.loc["CCC", "DNFs"] == 1 and s.loc["CCC", "AvgFinish"] == 2  # the DNF is left out of the average
    assert s.loc["BBB", "Poles"] == 1 and s.loc["CCC", "Poles"] == 1 and s.loc["AAA", "Poles"] == 0
    assert s.loc["CCC", "FastestLaps"] == 1


def test_head_to_head(race, quali):
    h = season.head_to_head(race, quali, "AAA", "BBB")
    assert h.loc["Race"].tolist() == [1, 1]
    assert h.loc["Qualifying"].tolist() == [1, 1]


def test_teammate_battles(quali):
    tb = season.teammate_battles(quali)
    assert len(tb) == 1 and tb.iloc[0]["Team"] == "Red"
    assert tb.iloc[0]["WinsA"] + tb.iloc[0]["WinsB"] == 2


def test_recent_form(race):
    form = season.recent_form(race, last=1)
    assert form["BBB"] == 25 and form["AAA"] == 15


def test_finish_grid_blanks_retirements(race):
    g = season.finish_grid(race)
    assert pd.isna(g.loc["CCC", 1]) and g.loc["CCC", 2] == 2
