"""F1 pit-wall: fantasy optimiser and driver comparison.

    streamlit run app.py
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from pitwall import data
from pitwall.compare import fastest_lap_telemetry, format_laptime, lap_times, time_delta
from pitwall.fantasy.optimiser import optimise

ROOT = Path(__file__).resolve().parent
FALLBACK_COLOURS = ["#e10600", "#00a3e0"]


# ---------------------------------------------------------------- fantasy

def fantasy_page() -> None:
    st.title("Fantasy optimiser")
    st.caption("Edit prices and expected points, then solve. The default table uses made-up numbers.")

    upload = st.file_uploader("Load a CSV (name, type, price, expected_points)", type="csv")
    pool = pd.read_csv(upload if upload else ROOT / "data" / "fantasy.csv", comment="#")
    pool = st.data_editor(pool, num_rows="dynamic", width="stretch", hide_index=True,
                          column_config={"type": st.column_config.SelectboxColumn(
                              options=["driver", "constructor"], required=True)})

    c1, c2, c3, c4 = st.columns(4)
    budget = c1.number_input("Budget", value=100.0, step=0.5)
    n_drv = c2.number_input("Drivers", value=5, min_value=1, step=1)
    n_con = c3.number_input("Constructors", value=2, min_value=0, step=1)
    boost = c4.number_input("Boost multiplier", value=2.0, min_value=1.0, step=0.5)
    names = sorted(pool["name"].dropna())
    must = st.multiselect("Must have", names)
    exclude = st.multiselect("Exclude", [n for n in names if n not in must])

    if st.button("Find best team", type="primary"):
        try:
            team = optimise(pool.dropna(), budget, int(n_drv), int(n_con), boost, must, exclude)
        except ValueError as exc:
            st.error(str(exc))
            return
        m1, m2 = st.columns(2)
        m1.metric("Expected points", f"{team.expected_points:.1f}")
        m2.metric("Cost", f"{team.cost:.1f} / {budget:g}")
        picked = pool[pool["name"].isin(team.drivers + team.constructors)].copy()
        picked["boost"] = picked["name"].eq(team.boosted).map({True: f"x{boost:g}", False: ""})
        st.dataframe(picked.sort_values(["type", "price"], ascending=[False, False]),
                     hide_index=True, width="stretch")


# ---------------------------------------------------------------- compare

@st.cache_data(show_spinner=False)
def past_events(year: int) -> pd.DataFrame:
    sched = data.schedule(year)
    return sched[pd.to_datetime(sched["EventDate"]) <= pd.Timestamp.now()]


@st.cache_resource(show_spinner="Downloading session (first time can take a minute)...")
def get_session(year: int, rnd: int, kind: str):
    return data.load_session(year, rnd, kind, telemetry=True)


def driver_colour(abbr: str, session, i: int) -> str:
    try:
        import fastf1.plotting
        return fastf1.plotting.get_driver_color(abbr, session)
    except Exception:
        return FALLBACK_COLOURS[i % 2]


def compare_page() -> None:
    st.title("Driver comparison")
    c1, c2, c3 = st.columns([1, 2, 2])
    year = c1.number_input("Season", value=pd.Timestamp.now().year, min_value=2018, step=1)
    events = past_events(int(year))
    if events.empty:
        st.info("No completed events for this season yet.")
        return
    event = c2.selectbox("Event", events.index, index=len(events) - 1,
                         format_func=lambda i: f"R{events.loc[i, 'RoundNumber']} {events.loc[i, 'EventName']}")
    row = events.loc[event]
    kinds = [row[f"Session{n}"] for n in range(1, 6) if isinstance(row.get(f"Session{n}"), str) and row[f"Session{n}"]]
    kind = c3.selectbox("Session", kinds, index=kinds.index("Qualifying") if "Qualifying" in kinds else len(kinds) - 1)

    try:
        session = get_session(int(year), int(row["RoundNumber"]), kind)
    except Exception as exc:
        st.error(f"Could not load the session: {exc}")
        return

    res = session.results.sort_values("Position")
    drivers = [d for d in res["Abbreviation"] if isinstance(d, str)]
    if len(drivers) < 2:
        st.warning("Not enough drivers in this session.")
        return
    d1c, d2c = st.columns(2)
    a = d1c.selectbox("Driver A", drivers, index=0)
    b = d2c.selectbox("Driver B", [d for d in drivers if d != a], index=0)

    try:
        lap_a, tel_a = fastest_lap_telemetry(session, a)
        lap_b, tel_b = fastest_lap_telemetry(session, b)
    except Exception as exc:
        st.error(str(exc))
        return
    col_a, col_b = driver_colour(a, session, 0), driver_colour(b, session, 1)
    if col_a.lower() == col_b.lower():  # teammates share a colour
        col_b = "#ffffff"

    ta, tb = lap_a["LapTime"].total_seconds(), lap_b["LapTime"].total_seconds()
    m1, m2, m3 = st.columns(3)
    m1.metric(f"{a} fastest", format_laptime(ta), lap_a.get("Compound", ""), delta_color="off")
    m2.metric(f"{b} fastest", format_laptime(tb), lap_b.get("Compound", ""), delta_color="off")
    m3.metric("Gap", f"{tb - ta:+.3f} s", f"{b} vs {a}", delta_color="off")

    delta = time_delta(tel_a, tel_b)
    channels = [("Delta", "Gap (s)"), ("Speed", "Speed (km/h)"), ("Throttle", "Throttle %"),
                ("Brake", "Brake"), ("nGear", "Gear")]
    fig = make_subplots(rows=len(channels), cols=1, shared_xaxes=True, vertical_spacing=0.02,
                        row_heights=[0.15, 0.35, 0.18, 0.12, 0.2])
    fig.add_trace(go.Scatter(x=delta["Distance"], y=delta["Delta"], name=f"{b} gap to {a}",
                             line=dict(color=col_b), fill="tozeroy"), row=1, col=1)
    for r, (ch, _) in enumerate(channels[1:], start=2):
        for drv, tel, colour in ((a, tel_a, col_a), (b, tel_b, col_b)):
            if ch in tel:
                fig.add_trace(go.Scatter(x=tel["Distance"], y=tel[ch], name=drv, legendgroup=drv,
                                         showlegend=r == 2, line=dict(color=colour, width=1.5)), row=r, col=1)
    for r, (_, label) in enumerate(channels, start=1):
        fig.update_yaxes(title_text=label, row=r, col=1)
    fig.update_xaxes(title_text="Distance (m)", row=len(channels), col=1)
    fig.update_layout(height=900, template="plotly_dark", hovermode="x unified",
                      margin=dict(l=10, r=10, t=30, b=10))
    st.plotly_chart(fig, width="stretch")
    st.caption(f"Gap above zero means {b} is behind {a} at that point of the lap.")

    lt = lap_times(session, [a, b])
    if lt["LapNumber"].nunique() > 3:
        st.subheader("Lap times")
        fig2 = go.Figure()
        for drv, colour in ((a, col_a), (b, col_b)):
            d = lt[lt["Driver"] == drv]
            fig2.add_trace(go.Scatter(x=d["LapNumber"], y=d["LapTime"], mode="lines+markers", name=drv,
                                      line=dict(color=colour), text=d["Compound"],
                                      hovertemplate="Lap %{x}: %{y:.3f}s (%{text})"))
        fig2.update_layout(template="plotly_dark", xaxis_title="Lap", yaxis_title="Lap time (s)",
                           height=420, margin=dict(l=10, r=10, t=30, b=10))
        st.plotly_chart(fig2, width="stretch")
        st.caption("Pit laps and slow laps (safety car, traffic) are left out.")


st.set_page_config(page_title="F1 pit-wall", page_icon="🏎️", layout="wide")
st.navigation([st.Page(fantasy_page, title="Fantasy optimiser", url_path="fantasy"),
               st.Page(compare_page, title="Driver comparison", url_path="compare")]).run()
