# F1-pit-wall

Automated Formula 1 race analysis: post-race debriefs, a tyre strategy model and an F1 Fantasy team optimiser. Built with Python, FastF1 and GitHub Actions.

**Live site:** `https://donalwall207.github.io/F1-pit-wall/` *(once Pages is enabled)*

<!-- Add screenshots here once the first real race is built, e.g. ![Tyre strategy](site/races/2026-24/tyres.png) -->

## What it does

| Module | What you get |
|---|---|
| **Debrief** (`pitwall/debrief`) | After every Grand Prix, a GitHub Action pulls the timing data and publishes charts to GitHub Pages: position changes, tyre strategy, race pace, gap to leader, and a pole-vs-P2 qualifying speed trace. |
| **Strategy** (`pitwall/strategy`) | Fits a tyre degradation model per compound (fuel- and car-corrected), searches every 1- and 2-stop plan for the fastest, and estimates whether an undercut works. |
| **Fantasy** (`pitwall/fantasy`) | Picks the highest-scoring F1 Fantasy team under the budget cap, including which driver gets the boost. Solved exactly as an integer linear programme. |

## Quick start

```bash
git clone https://github.com/DonalWall207/F1-pit-wall.git
cd F1-pit-wall
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-dev.txt
pytest                                               # runs offline on synthetic data
```

### Build a race debrief
```bash
python -m pitwall.debrief.build --year 2026 --round 5   # or --latest
# open site/index.html
```

### Strategy analysis
```bash
python -m pitwall.strategy.analyse --year 2026 --event "Monza" --pit-loss 23
```
Prints the fitted tyre models, the fastest strategies and an undercut example.

### Fantasy optimiser
```bash
python -m pitwall.fantasy.optimiser data/fantasy.csv --budget 100
python -m pitwall.fantasy.optimiser my_prices.csv --must-have "Lando Norris" --exclude "Team X"
```
`data/fantasy.csv` uses **made-up numbers**. Put real prices from the F1 Fantasy game into your own CSV (`name,type,price,expected_points`). Team size, budget and boost are flags, so you can adjust them if the rules change.

## How the strategy model works

1. Keep only clean green-flag laps (no pit in/out laps, no SC/VSC, no laps more than 7% off the driver's best).
2. **Fuel correction:** subtract `0.035 s × laps of fuel remaining` so early heavy laps don't look like tyre wear.
3. **Car correction:** remove each driver's average pace so we compare tyres, not cars.
4. Fit `lap_time = base + deg × tyre_age` per compound.
5. Brute-force every stop lap and compound order (at least two compounds used) and add the pit loss for each stop.

Known limits to improve next: linear wear (no tyre cliff), a single fuel constant, no traffic or safety car probability. Since 2026's new regulations changed the cars, fit on 2026 races rather than older seasons.

## Automation

F1's timing server blocks cloud IPs (GitHub Actions gets HTTP 403), so the work is split:

- **Your PC** downloads the data and builds the pages: `python scripts/update_site.py` builds up to 6 missing races, commits and pushes. Use `--max 30` to backfill a season. Log: `logs/update_site.log`.
- **GitHub** (`.github/workflows/debrief.yml`) runs the tests and publishes `site/` to GitHub Pages on every push to `main`.

**One-time setup:**
1. Repo **Settings → Pages → Source: GitHub Actions**.
2. FastF1 (3.9+) needs a Formula 1 account. Run any build once in a terminal and sign in when asked; the login is saved.
3. Schedule the update weekly (Mondays 09:00) with Windows Task Scheduler. In PowerShell, from the repo folder:
   ```powershell
   $py = (Get-Command python).Source
   schtasks /Create /TN "F1 pit-wall update" /SC WEEKLY /D MON /ST 09:00 /F /TR "cmd /c cd /d `"$PWD`" && `"$py`" scripts\update_site.py"
   ```
   Run it now with `schtasks /Run /TN "F1 pit-wall update"`. If the PC was off, the next run catches up, since it builds every missing race.

## Project layout
```
pitwall/
  data.py              shared FastF1 loading + caching
  debrief/charts.py    chart functions
  debrief/build.py     builds race pages + site index
  strategy/model.py    tyre models, strategy search, undercut calc
  strategy/analyse.py  CLI
  fantasy/optimiser.py team optimiser (SciPy MILP)
scripts/update_site.py build missing races locally, commit, push
site/                  generated GitHub Pages site
tests/                 offline tests with synthetic race data
```

## Roadmap
- [ ] Interactive charts (Plotly) on the site
- [ ] Strategy page per race: predicted best plan vs what teams actually did
- [ ] Expected fantasy points estimated from recent form instead of manual input
- [ ] Tyre cliff (quadratic) model and per-track pit loss table

## Data and disclaimer
Data comes from [FastF1](https://github.com/theOehrly/Fast-F1) and the [Jolpica-F1](https://github.com/jolpica/jolpica-f1) API. This is an unofficial project, not associated with Formula 1 or the FIA.

MIT licensed.
