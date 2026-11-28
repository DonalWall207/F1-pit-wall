import pandas as pd

from pitwall.data import _latest_from_schedule
from pitwall.debrief.charts import RACE_CHARTS, finishing_order


def test_all_race_charts_render(fake_session, tmp_path):
    for name, fn in RACE_CHARTS.items():
        fig = fn(fake_session)
        fig.savefig(tmp_path / f"{name}.png")
        assert (tmp_path / f"{name}.png").stat().st_size > 1000


def test_finishing_order(fake_session):
    order = finishing_order(fake_session)
    assert len(order) == 10 and order[0] == "D00"


def test_latest_round():
    sched = pd.DataFrame({"RoundNumber": [1, 2, 3],
                          "Session5DateUtc": pd.to_datetime(["2026-03-08 04:00", "2026-03-15 07:00", "2026-03-22 15:00"])})
    assert _latest_from_schedule(sched, pd.Timestamp("2026-03-20")) == 2
    assert _latest_from_schedule(sched, pd.Timestamp("2026-03-22 16:00")) == 2  # race not settled yet
    assert _latest_from_schedule(sched, pd.Timestamp("2026-03-22 19:00")) == 3
    assert _latest_from_schedule(sched, pd.Timestamp("2026-01-01")) is None


def test_completed_rounds():
    from pitwall.data import _completed_from_schedule
    sched = pd.DataFrame({"RoundNumber": [1, 2, 3],
                          "Session5DateUtc": pd.to_datetime(["2026-03-08 04:00", "2026-03-15 07:00", "2026-03-22 15:00"])})
    assert _completed_from_schedule(sched, pd.Timestamp("2026-03-20")) == [1, 2]
    assert _completed_from_schedule(sched, pd.Timestamp("2026-01-01")) == []
