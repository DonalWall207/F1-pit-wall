# Pit Wall

A Formula 1 stats app that runs on your own computer. You get championship standings, race breakdowns, driver-vs-driver telemetry and an F1 Fantasy team optimiser, all in a dark, F1-style interface with driver photos and team colours.

It's built with [Streamlit](https://streamlit.io), [FastF1](https://github.com/theOehrly/Fast-F1), the [Jolpica API](https://github.com/jolpica/jolpica-f1) and [Plotly](https://plotly.com/python/), which are all free and open source. It doesn't need a server, a database or GitHub Actions.

## What's in it

| Page | What you get |
|---|---|
| **Season** | The championship top 3 as cards, a countdown to the next race and the leader's margin. Tabs cover driver and constructor standings, a points race chart, a form guide heatmap of every finish, teammate qualifying battles, and wins, podiums and poles. |
| **Race hub** | Pick any Grand Prix to see the podium, pole, fastest lap, biggest climber and retirements, plus the full results with places gained. Charts show position changes lap by lap, tyre strategy, gaps to the leader, race pace and movers. |
| **Head to head** | Pick a session and two drivers. You get their fastest laps, sector times and top speed, a track map coloured by who was quicker in each mini-sector, the full telemetry with corner markers (speed, throttle, brake, gear and the time gap around the lap), lap times, and their season record side by side. |
| **Track lab** | Pick a circuit, then up to four laps from any driver, session and season (for example Verstappen at Monza in 2024 against Leclerc in 2026). **Corner focus** zooms the telemetry into one corner and shows apex speed, entry and exit speed, gear, braking point and time lost. **Corner by corner** is a heatmap of time lost in every corner. **Track map** colours each part of the lap by the quickest lap there, and **Full lap** shows the whole lap with gaps. |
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

## Sign in to F1

F1's timing server only sends lap and telemetry data to a signed-in **free F1 account** ([create one at formula1.com](https://account.formula1.com/)). A sign-in lasts about 4 days. The sidebar shows when it expires.

**Recommended: put your login in `.env`** so the app signs in again by itself whenever it needs to. Copy the template and fill in the two lines:

```bash
cp .env.example .env        # Windows PowerShell: Copy-Item .env.example .env
```

```ini
F1_USERNAME=you@example.com
F1_PASSWORD=your-password
```

`.env` is listed in `.gitignore`, so git never commits it. It is plain text, though, so keep it on your own computer only. Values already set as real environment variables take priority.

**Or sign in by hand** each time it expires:

```bash
python -m pitwall.login
```

Without a sign-in, the **Season** page and the **Team optimiser** still work, because they use the open Jolpica API. Any race you have already downloaded also keeps working.

## Run it

```bash
streamlit run app.py
```

Your browser opens at http://localhost:8501. Stop the app with `Ctrl+C` in the terminal.

The first time you open a race it downloads the data, which takes up to a minute. After that it's cached in `cache/` and loads instantly. A race weekend with telemetry takes roughly 30–50 MB. Delete the folder whenever you like.

## Fantasy prices

Open *Prices and points predictions* on the Team optimiser page and choose where prices come from:

| Source | What it is |
|---|---|
| **My saved prices** | Your own table, saved with the *Save as my prices* button to `data/my_fantasy.csv`. It loads automatically next time and is git-ignored, so your picks stay private. |
| **F1 Fantasy game** | Current prices from the game's public gameweek feed. The app finds the newest gameweek by itself. No login needed. |
| **Upload a CSV** | Any file with the columns `name,type,price,expected_points`. `type` is `driver` or `constructor`. |
| **Example** | `data/fantasy.csv`, which has made-up numbers. |

You can edit any cell in the table. Expected points can come from:

- **Fantasy points: recent form** (the default for game prices): each driver's and team's average F1 Fantasy score over the last few rounds, from the game's own scoring.
- **Fantasy points: season average**: season fantasy points divided by rounds played.
- **Real championship points**: average race and sprint points over the last few races. It's a rougher guide.
- **Table values**: your own predictions, typed in or uploaded.

Write driver names as first name and surname so the app can match their photo. Budget, team size and the boost multiplier are settings on the page, so you can follow rule changes.

There's also a command-line version:

```bash
python -m pitwall.fantasy.optimiser data/fantasy.csv --budget 100 --must-have "Lando Norris" --exclude "Red Bull"
```

## Troubleshooting

| Problem | Fix |
|---|---|
| "F1's timing server needs you to be signed in" | Add your login to `.env` (see *Sign in to F1*), or run `python -m pitwall.login`, then reload the page. |
| Season page is empty for a moment | The Jolpica API limits requests (about 4 a second, 500 an hour). The app retries automatically; reload after a minute if it persists. |
| Track lab says the laps differ in length | The circuit layout changed between those seasons. Corners follow the first lap, so compare with care. |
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
  data.py                    FastF1 + Jolpica loading, cache, .env, sign-in status
  login.py                   `python -m pitwall.login`
  corners.py                 corner zones, apex/brake/time per corner, mini-sector leaders
  season.py                  standings, points progression, head-to-heads, form
  race.py                    stints, gaps, race pace, places gained
  compare.py                 telemetry, time delta, mini-sector dominance
  fantasy/optimiser.py       the team optimiser (integer linear programme)
  fantasy/sources.py         saved prices, F1 Fantasy feed, example CSV
  ui/
    theme.py                 CSS, chart template, cards, tables, tiles
    store.py                 cached data access, driver and team lookups
    charts.py                track maps with corner numbers, telemetry stacks
    season_page.py  race_page.py  compare_page.py  track_page.py  fantasy_page.py
.streamlit/config.toml       dark theme and font
.env.example                 template for your F1 login (copy to .env)
data/fantasy.csv             example fantasy prices
```

---

Unofficial fan project, not associated with Formula 1 or its companies. F1, FORMULA 1 and related marks are trademarks of Formula One Licensing B.V. Driver photos are loaded from formula1.com at view time and aren't stored in this repo.
