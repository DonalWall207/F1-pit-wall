# F1-pit-wall

A local Formula 1 app with two tools:

- **Fantasy optimiser**: picks the highest-scoring F1 Fantasy team under the budget cap, including which driver gets the boost. It is solved exactly as an integer linear programme.
- **Driver comparison**: pick any session and two drivers to compare fastest-lap telemetry (speed, throttle, brake, gear), the time gap around the lap, and lap times through the session.

It runs on your own PC with [Streamlit](https://streamlit.io) and [FastF1](https://github.com/theOehrly/Fast-F1), both open source. There is no server, no scheduled job and no GitHub Actions.

## Setup

```bash
git clone https://github.com/DonalWall207/F1-pit-wall.git
cd F1-pit-wall
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
streamlit run app.py
```

The app opens in your browser. FastF1 3.9+ asks you to sign in to a free Formula 1 account the first time it downloads data, and it saves the login. Downloaded sessions are cached in `cache/`, so they load instantly the next time.

## Fantasy optimiser

Edit the table in the app, or upload a CSV with the columns `name,type,price,expected_points` (`type` is `driver` or `constructor`). `data/fantasy.csv` uses **made-up numbers**, so replace them with real prices and your own points estimates. Budget, team size and boost multiplier are inputs, so you can change them if the rules change.

It also works from the command line:

```bash
python -m pitwall.fantasy.optimiser data/fantasy.csv --budget 100 --must-have "Lando Norris" --exclude "Red Bull"
```

## Tests

```bash
pytest
```

The tests run offline.

## Layout

```
app.py                     Streamlit app (both pages)
pitwall/data.py            FastF1 loading and cache
pitwall/compare.py         telemetry, time delta, lap times
pitwall/fantasy/optimiser.py
data/fantasy.csv           example prices
```
