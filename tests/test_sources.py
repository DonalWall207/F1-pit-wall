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
