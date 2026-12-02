# Pit Wall

A Formula 1 stats app that runs on your own computer. You get championship standings, race breakdowns, driver-vs-driver telemetry and an F1 Fantasy team optimiser, all in a dark, F1-style interface with driver photos and team colours.

It's built with [Streamlit](https://streamlit.io), [FastF1](https://github.com/theOehrly/Fast-F1), the [Jolpica API](https://github.com/jolpica/jolpica-f1) and [Plotly](https://plotly.com/python/), which are all free and open source. It doesn't need a server, a database or GitHub Actions.

## What's in it

| Page | What you get |
|---|---|
| **Season** | The championship top 3 as cards, a countdown to the next race and the leader's margin. Tabs cover driver and constructor standings, a points race chart, a form guide heatmap of every finish, teammate qualifying battles, and wins, podiums and poles. |
| **Race hub** | Pick any Grand Prix to see the podium, pole, fastest lap, biggest climber and retirements, plus the full results with places gained. Charts show position changes lap by lap, tyre strategy, gaps to the leader, race pace and movers. |
| **Head to head** | Pick a session and two drivers. You get their fastest laps, sector times and top speed, a track map coloured by who was quicker in each mini-sector, the full telemetry (speed, throttle, brake, gear and the time gap around the lap), lap times, and their season record side by side. |
| **Team optimiser** | Finds the F1 Fantasy team with the most expected points under your budget, including which driver to boost. It shows the team as cards, along with a value map and a points-per-$M chart. Points can come from your own predictions or from real season form. |

Every page has a season picker in the sidebar (2018 onwards).

## Install

You need **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/); on Windows, tick *Add Python to PATH*) and **Git**.

```bash
git clone https://github.com/DonalWall207/F1-pit-wall.git
cd F1-pit-wall
python -m venv .venv
```

Activate the virtual environment:

- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- Windows (cmd): `.venv\Scripts\activate.bat`
- macOS / Linux: `source .venv/bin/activate`

Then install the packages:

```bash
pip install -r requirements.txt
```

## Sign in to F1 (once every few days)

F1's timing server only sends lap and telemetry data to a signed-in **free F1 account** ([create one at formula1.com](https://account.formula1.com/)). FastF1 handles the sign-in:

```bash
python -m pitwall.login
```

Enter your email and password when asked. The sign-in is saved on your computer and **lasts about 4 days**. The sidebar shows when it expires. When it does, run the command again.

**Optional: renew the sign-in automatically.** Set two environment variables, and FastF1 signs in again by itself whenever it needs to:

- Windows: `setx F1_USERNAME "you@example.com"` and `setx F1_PASSWORD "your-password"`, then open a new terminal
- macOS / Linux: add `export F1_USERNAME=...` and `export F1_PASSWORD=...` to `~/.zshrc` or `~/.bashrc`

This stores your password in plain text in your user environment, so only do it on your own computer.

Without a sign-in, the **Season** page and the **Team optimiser** still work, because they use the open Jolpica API. Any race you have already downloaded also keeps working.

## Run it

```bash
streamlit run app.py
```

Your browser opens at http://localhost:8501. Stop the app with `Ctrl+C` in the terminal.

The first time you open a race it downloads the data, which takes up to a minute. After that it's cached in `cache/` and loads instantly. A race weekend with telemetry takes roughly 30–50 MB. Delete the folder whenever you like.

## Fantasy prices

`data/fantasy.csv` uses **made-up numbers**. Open *Prices and points predictions* on the Team optimiser page to edit them in the table, or upload your own CSV:

```csv
name,type,price,expected_points
Max Verstappen,driver,29.4,58
Red Bull,constructor,33.9,81
```

`type` is `driver` or `constructor`. Write driver names as first name and surname so the app can match their photo. Budget, team size and the boost multiplier are settings on the page, so you can follow rule changes.

Choose **Real season form** to fill in the expected points with each driver's and team's average real championship points over the last few races. It's a rough guide, since fantasy scoring is different.

There's also a command-line version:

```bash
python -m pitwall.fantasy.optimiser data/fantasy.csv --budget 100 --must-have "Lando Norris" --exclude "Red Bull"
```

## Troubleshooting

| Problem | Fix |
|---|---|
| "F1's timing server needs you to be signed in" | Run `python -m pitwall.login`, then reload the page. |
| `streamlit` is not recognised | Activate the virtual environment, or run `python -m streamlit run app.py`. |
| Port 8501 is in use | `streamlit run app.py --server.port 8502` |
| A race shows old or partial data | Data can take a few hours to settle after a race. Delete that race's folder in `cache/` and reload. |
| Driver photos don't show | They load from formula1.com in your browser, so you need an internet connection. Drivers with no photo on record show their initials. |

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The tests use synthetic data, so they run offline.

## Project layout

```
app.py                       entry point: sidebar, season picker, page navigation
pitwall/
  data.py                    FastF1 + Jolpica loading, cache, sign-in status
  login.py                   `python -m pitwall.login`
  season.py                  standings, points progression, head-to-heads, form
  race.py                    stints, gaps, race pace, places gained
  compare.py                 telemetry, time delta, mini-sector dominance
  fantasy/optimiser.py       the team optimiser (integer linear programme)
  ui/
    theme.py                 CSS, chart template, cards, tables, tiles
    store.py                 cached data access, driver and team lookups
    season_page.py  race_page.py  compare_page.py  fantasy_page.py
.streamlit/config.toml       dark theme and font
data/fantasy.csv             example fantasy prices
```

---

Unofficial fan project, not associated with Formula 1 or its companies. F1, FORMULA 1 and related marks are trademarks of Formula One Licensing B.V. Driver photos are loaded from formula1.com at view time and aren't stored in this repo.
