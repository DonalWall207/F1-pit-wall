import os

import pandas as pd

from pitwall import data
from pitwall.fantasy import sources

FEED = {"Data": {"FeedTime": {"UTCTime": "3/8/2026 9:11:40 AM"}, "Value": [
    {"FUllName": "Pierre Gasly", "PositionName": "DRIVER", "Value": 12.0, "IsActive": "1"},
    {"FUllName": "Mercedes", "PositionName": "CONSTRUCTOR", "Value": 29.3, "IsActive": "1"},
    {"FUllName": "Retired Guy", "PositionName": "DRIVER", "Value": 5.0, "IsActive": "0"},
]}}


def test_parse_feed():
    df, stamp = sources.parse_feed(FEED)
    assert list(df["name"]) == ["Pierre Gasly", "Mercedes"]
    assert list(df["type"]) == ["driver", "constructor"]
    assert df["price"].tolist() == [12.0, 29.3] and df["expected_points"].isna().all()
    assert stamp == pd.Timestamp("2026-03-08 09:11:40")


def test_save_and_load_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(sources, "SAVED", tmp_path / "mine.csv")
    assert sources.load_saved() is None
    sources.save(pd.DataFrame({"name": [" Max Verstappen "], "type": ["Driver"], "price": ["29.4"],
                               "expected_points": [50]}))
    back = sources.load_saved()
    assert back.to_dict("records") == [{"name": "Max Verstappen", "type": "driver", "price": 29.4,
                                        "expected_points": 50.0}]


def test_example_csv_is_valid():
    df = sources.load_example()
    assert set(df["type"]) == {"driver", "constructor"} and df["price"].notna().all()


def test_dotenv_ignores_blank_values_and_keeps_real_env(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("F1_USERNAME=\nF1_PASSWORD=secret\nPITWALL_TEST=from_file\n")
    monkeypatch.setattr(data, "ROOT", tmp_path)
    for key in ("F1_USERNAME", "F1_PASSWORD"):  # set then delete, so pytest restores the original afterwards
        monkeypatch.setenv(key, "x")
        monkeypatch.delenv(key)
    monkeypatch.setenv("PITWALL_TEST", "from_env")
    data._load_dotenv()
    assert "F1_USERNAME" not in os.environ          # blank template value ignored
    assert os.environ["F1_PASSWORD"] == "secret"
    assert os.environ["PITWALL_TEST"] == "from_env"  # real environment wins
    assert not data.auto_signin_configured()         # needs both


def feed(points: dict[str, tuple[float, float]]) -> dict:
    """A fake gameweek feed: name -> (season points, round points)."""
    return {"Data": {"Value": [
        {"FUllName": n, "PositionName": "CONSTRUCTOR" if n == "Mercedes" else "DRIVER", "Value": 10,
         "OverallPpints": f"{s:.2f}", "GamedayPoints": f"{r:.2f}", "IsActive": "1"}
        for n, (s, r) in points.items()]}}


def test_latest_gameday_searches_from_hint():
    published = {g: {} for g in range(1, 24)}  # gameweeks 1-23 exist
    calls = []

    def get(g):
        calls.append(g)
        return published.get(g)

    assert sources.latest_gameday(22, get=get) == 23 and len(calls) == 3      # 22, 23, 24
    assert sources.latest_gameday(30, get=get) == 23                          # hint too high: walks down
    assert sources.latest_gameday(1, get=lambda g: None) is None


def test_fantasy_points_from_feeds():
    r21 = feed({"Kimi Antonelli": (813, 30), "Mercedes": (1632, 80)})
    r22 = feed({"Kimi Antonelli": (860, 47), "Mercedes": (1724, 92)})
    upcoming = feed({"Kimi Antonelli": (860, 0), "Mercedes": (1724, 0)})
    assert sources.is_played(r22) and not sources.is_played(upcoming)
    form = sources.fantasy_form([r21, r22])
    assert form["Kimi Antonelli"] == 38.5 and form["Mercedes"] == 86
    avg = sources.season_average(upcoming, 22)
    assert round(avg["Kimi Antonelli"], 2) == round(860 / 22, 2)
