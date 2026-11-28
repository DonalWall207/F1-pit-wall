"""Build the debrief pages for a race and regenerate the site index.

    python -m pitwall.debrief.build --latest            # most recent finished race
    python -m pitwall.debrief.build --year 2026 --round 5
"""
from __future__ import annotations

import argparse
import html
import json
from datetime import date
from pathlib import Path

import matplotlib.pyplot as plt

from pitwall import data
from pitwall.debrief.charts import RACE_CHARTS, quali_overlay_chart

SITE = Path(__file__).resolve().parents[2] / "site"
MANIFEST = SITE / "races.json"

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><link rel="stylesheet" href="{root}style.css"></head>
<body><header><a href="{root}index.html">pit-wall</a></header><main>
{body}
</main><footer>Data: FastF1 / Jolpica-F1. Unofficial, not affiliated with Formula 1.</footer></body></html>
"""


def build_race(year: int, rnd: int) -> dict:
    race = data.load_session(year, rnd, "R")
    name = race.event["EventName"]
    slug = f"{year}-{rnd:02d}"
    out = SITE / "races" / slug
    out.mkdir(parents=True, exist_ok=True)

    figs = {key: fn(race) for key, fn in RACE_CHARTS.items()}
    try:
        quali = data.load_session(year, rnd, "Q", telemetry=True)
        figs["quali"] = quali_overlay_chart(quali)
    except Exception as exc:  # quali data can be missing; don't fail the whole build
        print(f"Skipping quali overlay: {exc}")

    for key, fig in figs.items():
        fig.savefig(out / f"{key}.png", dpi=110)
        plt.close(fig)

    winner = race.results.sort_values("Position").iloc[0]
    imgs = "\n".join(f'<figure><img src="{k}.png" alt="{k} chart" loading="lazy"></figure>' for k in figs)
    body = (f"<h1>{html.escape(name)} {year}</h1>"
            f"<p class='sub'>Round {rnd} · Winner: {html.escape(str(winner['FullName']))} "
            f"({html.escape(str(winner['TeamName']))})</p>{imgs}")
    (out / "index.html").write_text(PAGE.format(title=f"{name} {year} debrief", root="../../", body=body))

    return {"slug": slug, "year": year, "round": rnd, "name": name,
            "winner": str(winner["Abbreviation"]), "built": date.today().isoformat()}


def update_index(entry: dict | None = None) -> None:
    races = json.loads(MANIFEST.read_text()) if MANIFEST.exists() else []
    if entry:
        races = [r for r in races if r["slug"] != entry["slug"]] + [entry]
    races.sort(key=lambda r: (r["year"], r["round"]), reverse=True)
    MANIFEST.write_text(json.dumps(races, indent=2))
    rows = "\n".join(
        f"<li><a href='races/{r['slug']}/index.html'>{html.escape(r['name'])} {r['year']}</a>"
        f" <span>R{r['round']} · won by {html.escape(r['winner'])}</span></li>" for r in races
    ) or "<li>No races built yet.</li>"
    body = "<h1>Race debriefs</h1><ul class='races'>" + rows + "</ul>"
    (SITE / "index.html").write_text(PAGE.format(title="pit-wall", root="", body=body))


def is_built(year: int, rnd: int) -> bool:
    return (SITE / "races" / f"{year}-{rnd:02d}" / "index.html").exists()


def rounds_to_build(year: int, completed: list[int], limit: int | None = None) -> list[int]:
    """Finished rounds that have no page yet, newest first (so the latest race always wins)."""
    todo = [r for r in sorted(completed, reverse=True) if not is_built(year, r)]
    return todo[:limit] if limit else todo


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--year", type=int, default=date.today().year)
    ap.add_argument("--round", type=int)
    ap.add_argument("--latest", action="store_true", help="build the most recent finished race")
    ap.add_argument("--missing", action="store_true",
                    help="build every finished race of the season that has no page yet")
    ap.add_argument("--max", type=int, default=6,
                    help="with --missing: cap races per run to stay inside API rate limits")
    args = ap.parse_args()

    if args.round is not None:
        rounds = [args.round]
    else:
        completed = data.completed_rounds(args.year)
        if not completed:
            print(f"No finished races in {args.year} yet.")
            return 0
        rounds = (rounds_to_build(args.year, completed, args.max) if args.missing
                  else rounds_to_build(args.year, completed[-1:]))
        if not rounds:
            print("Everything already built, nothing to do.")
            return 0

    failed = []
    for rnd in rounds:
        try:
            entry = build_race(args.year, rnd)
        except Exception as exc:  # one bad race (data not published yet etc.) shouldn't stop the rest
            print(f"::warning::Could not build {args.year} round {rnd}: {exc}")
            failed.append(rnd)
            continue
        update_index(entry)
        print(f"Built {entry['name']} {args.year} -> site/races/{entry['slug']}/")
    update_index()
    return 1 if failed and len(failed) == len(rounds) else 0


if __name__ == "__main__":
    raise SystemExit(main())
