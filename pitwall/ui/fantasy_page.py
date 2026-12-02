"""Fantasy optimiser: pick the best team under budget and show it as cards, with a value chart."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pitwall import season
from pitwall.fantasy.optimiser import optimise
from pitwall.ui import store
from pitwall.ui.theme import card_grid, chart, driver_card, header, team_card, tiles

DEFAULT_CSV = Path(__file__).resolve().parents[2] / "data" / "fantasy.csv"
GREY = "#8A8A96"


def form_points(pool: pd.DataFrame, year: int, last: int) -> pd.Series:
    """Real average points per weekend over the last `last` rounds, matched to the pool's names."""
    race, sprint = store.results(year, "race"), store.results(year, "sprint")
    if race.empty:
        return pd.Series(index=pool.index, dtype=float)
    by_driver = season.recent_form(race, sprint, "driverCode", last)
    by_team = season.recent_form(race, sprint, "constructorName", last)
    team_pts = {store.team_key(t): v for t, v in by_team.items()}
    out = {}
    for i, r in pool.iterrows():
        if r["type"] == "driver":
            p = store.person_by_name(year, r["name"])
            if p and p["code"] in by_driver:
                out[i] = by_driver[p["code"]]
        else:
            k = store.team_key(r["name"])
            if k in team_pts:
                out[i] = team_pts[k]
    return pd.Series(out, dtype=float).reindex(pool.index)


def person_for(year: int, name: str) -> dict:
    p = store.person_by_name(year, name)
    if p:
        return p
    parts = str(name).split()
    return {"first": " ".join(parts[:-1]), "last": parts[-1] if parts else name, "team": "",
            "colour": GREY, "headshot": "", "number": ""}


def page() -> None:
    year = st.session_state.get("year")
    header("Fantasy optimiser", "Build the best team",
           "The highest expected score under the budget, with the best driver to boost")

    with st.expander("Prices and points predictions", expanded=False, icon=":material/table_edit:"):
        upload = st.file_uploader("Load your own CSV (name, type, price, expected_points)", type="csv")
        pool = pd.read_csv(upload if upload else DEFAULT_CSV, comment="#")
        src = st.radio("Expected points from", ["My table", "Real season form"], horizontal=True,
                       help="Real season form uses each driver's and team's average real championship points "
                            "per weekend (sprints included). It is a rough guide, since fantasy scoring is different.")
        if src == "Real season form":
            last = st.slider("Average over the last N races", 1, 10, 5)
            form = form_points(pool, year, last)
            missing = pool.loc[form.isna(), "name"].tolist()
            pool["expected_points"] = form.fillna(pool["expected_points"]).round(1)
            if missing:
                st.caption(f"No season data for {', '.join(missing)}: kept the table value.")
        pool = st.data_editor(pool, num_rows="dynamic", width="stretch", hide_index=True, key=f"pool_{src}",
                              column_config={
                                  "type": st.column_config.SelectboxColumn(options=["driver", "constructor"], required=True),
                                  "price": st.column_config.NumberColumn("price ($M)", format="%.1f"),
                                  "expected_points": st.column_config.NumberColumn("expected points", format="%.1f")})
        st.caption("The default table uses made-up numbers. Replace them with real prices from the game.")

    c1, c2, c3, c4 = st.columns(4)
    budget = c1.number_input("Budget ($M)", value=100.0, step=0.5)
    n_drv = c2.number_input("Drivers", value=5, min_value=1, step=1)
    n_con = c3.number_input("Constructors", value=2, min_value=0, step=1)
    boost = c4.number_input("Boost multiplier", value=2.0, min_value=1.0, step=0.5)
    names = sorted(pool["name"].dropna())
    m1, m2 = st.columns(2)
    must = m1.multiselect("Must have", names)
    exclude = m2.multiselect("Exclude", [n for n in names if n not in must])

    clean = pool.dropna(subset=["name", "type", "price", "expected_points"])
    try:
        team = optimise(clean, budget, int(n_drv), int(n_con), boost, must, exclude)
    except ValueError as exc:
        st.error(str(exc))
        return

    boosted_row = clean[clean["name"] == team.boosted].iloc[0]
    tiles([
        ("Expected points", f"{team.expected_points:.1f}", f"boost included"),
        ("Team cost", f"${team.cost:.1f}M", f"of ${budget:g}M"),
        ("Left in the bank", f"${budget - team.cost:.1f}M", ""),
        ("Boost", f"{boost:g}x {person_for(year, team.boosted)['last']}",
         f"+{(boost - 1) * boosted_row['expected_points']:.1f} pts", person_for(year, team.boosted)["colour"]),
    ])

    st.subheader("Drivers")
    picked = clean[clean["name"].isin(team.drivers)].sort_values("price", ascending=False)
    card_grid([driver_card(person_for(year, r["name"]), stat=f"${r['price']:.1f}M",
                           stat_label=f"{r['expected_points']:g} pts expected",
                           badge=f"{boost:g}X BOOST" if r["name"] == team.boosted else "")
               for _, r in picked.iterrows()])
    if team.constructors:
        st.subheader("Constructors")
        cons = clean[clean["name"].isin(team.constructors)].sort_values("price", ascending=False)
        card_grid([team_card(r["name"], store.team_colour(year, r["name"]), stat=f"${r['price']:.1f}M",
                             stat_label=f"{r['expected_points']:g} pts expected") for _, r in cons.iterrows()])

    st.subheader("Value map")
    chosen = set(team.drivers + team.constructors)
    fig = go.Figure()
    for kind, symbol in (("driver", "circle"), ("constructor", "diamond")):
        d = clean[clean["type"] == kind]
        colours = [person_for(year, n)["colour"] if kind == "driver" else store.team_colour(year, n) for n in d["name"]]
        sel = d["name"].isin(chosen)
        fig.add_trace(go.Scatter(
            x=d["price"], y=d["expected_points"], mode="markers+text", name=kind.title() + "s",
            text=[(str(n).split()[-1] if kind == "driver" else n) if s else "" for n, s in zip(d["name"], sel)],
            hovertext=list(d["name"]), textposition="top center", textfont=dict(size=12, color="#fff"),
            marker=dict(symbol=symbol, size=[20 if s else 11 for s in sel], color=colours,
                        opacity=[1 if s else .45 for s in sel],
                        line=dict(color=["#fff" if s else "rgba(0,0,0,0)" for s in sel], width=2)),
            customdata=(d["expected_points"] / d["price"]).round(2),
            hovertemplate="%{hovertext}: $%{x}M, %{y} pts (%{customdata} pts per $M)<extra></extra>"))
    fig.update_layout(xaxis_title="Price ($M)", yaxis_title="Expected points",
                      legend=dict(orientation="h", y=1.06))
    chart(fig, 520)
    st.caption("Your team is large and labelled; hover any dot for its name. Up and to the left is better value.")

    val = clean.assign(value=clean["expected_points"] / clean["price"]).sort_values("value", ascending=False).head(10)
    fig = go.Figure(go.Bar(x=val["value"], y=val["name"], orientation="h",
                           marker_color=[person_for(year, n)["colour"] if t == "driver" else store.team_colour(year, n)
                                         for n, t in zip(val["name"], val["type"])],
                           text=val["value"].round(2), textposition="outside"))
    fig.update_layout(title="Best points per $M", yaxis=dict(autorange="reversed"), xaxis_title="Points per $M")
    chart(fig, 420)
