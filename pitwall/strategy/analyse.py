"""Fit tyre models from a past race and print the fastest strategies.

    python -m pitwall.strategy.analyse --year 2026 --event "Monza" --pit-loss 23
"""
from __future__ import annotations

import argparse

from pitwall import data
from pitwall.strategy.model import best_strategies, fit_degradation, undercut_gain


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--event", required=True, help="round number or name, e.g. 14 or 'Monza'")
    ap.add_argument("--pit-loss", type=float, default=22.0,
                    help="time lost in the pit lane (s); varies a lot by track")
    args = ap.parse_args()

    event = int(args.event) if args.event.isdigit() else args.event
    race = data.load_session(args.year, event, "R")
    laps = race.laps
    models = fit_degradation(laps)
    race_laps = int(laps["LapNumber"].max())

    print(f"\n{race.event['EventName']} {args.year} · {race_laps} laps · pit loss {args.pit_loss}s\n")
    print("Tyre models (corrected):")
    for m in models.values():
        print(f"  {m.compound:<7} base {m.base:7.3f}s   deg {m.deg:.3f}s/lap   ({m.n_laps} laps)")

    if len(models) < 2:
        print("\nNot enough compounds with clean data to compare strategies.")
        return

    print("\nFastest strategies:")
    plans = best_strategies(models, race_laps, args.pit_loss)
    best = plans[0].total_time
    for s in plans:
        print(f"  +{s.total_time - best:5.1f}s  {s.describe()}")

    if "MEDIUM" in models and "HARD" in models:
        g = undercut_gain(models["MEDIUM"], 20, models["HARD"], laps_until_rival_stops=2)
        print(f"\nExample: on 20-lap-old mediums, pitting for hards 2 laps before your rival gains {g:+.2f}s")


if __name__ == "__main__":
    main()
