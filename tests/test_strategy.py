from conftest import TRUE_DEG
from pitwall.strategy.model import TyreModel, best_strategies, fit_degradation, undercut_gain


def test_fit_recovers_degradation(race_laps):
    models = fit_degradation(race_laps)
    assert set(models) == {"SOFT", "MEDIUM", "HARD"}
    for comp, m in models.items():
        assert abs(m.deg - TRUE_DEG[comp]) < 0.03, (comp, m.deg)
    assert models["SOFT"].deg > models["MEDIUM"].deg > models["HARD"].deg


def test_best_strategy_uses_two_compounds():
    models = {"SOFT": TyreModel("SOFT", 80.0, 0.12, 50), "HARD": TyreModel("HARD", 81.0, 0.04, 50)}
    plans = best_strategies(models, race_laps=50, pit_loss=22)
    assert plans and all(len(set(p.compounds)) >= 2 for p in plans)
    assert plans == sorted(plans, key=lambda p: p.total_time)


def test_high_pit_loss_favours_one_stop():
    models = {"SOFT": TyreModel("SOFT", 80.0, 0.12, 50), "HARD": TyreModel("HARD", 81.0, 0.04, 50)}
    assert len(best_strategies(models, 50, pit_loss=40)[0].stop_laps) == 1


def test_undercut_gain_on_old_tyres():
    old, new = TyreModel("MEDIUM", 80.5, 0.10, 50), TyreModel("HARD", 81.0, 0.04, 50)
    assert undercut_gain(old, 30, new, laps_until_rival_stops=2) > 0   # worn tyres: undercut works
    assert undercut_gain(old, 2, new, laps_until_rival_stops=1) < 0    # fresh tyres: it doesn't
