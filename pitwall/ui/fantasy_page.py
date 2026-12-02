"""Fantasy optimiser: pick the best team under budget and show it as cards, with a value chart."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pitwall import season
from pitwall.fantasy import sources
from pitwall.fantasy.optimiser import optimise
from pitwall.ui import store
from pitwall.ui.theme import card_grid, chart, driver_card, header, team_card, tiles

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


@st.cache_data(ttl=6 * 3600, show_spinner="Fetching prices from the F1 Fantasy game...")
def feed_prices(hint: int) -> tuple[pd.DataFrame, pd.Timestamp | None, int]:
    return sources.fetch_feed(hint)


@st.cache_data(ttl=3600, show_spinner="Fetching fantasy points...")
def feed_payload(gameday: int) -> dict | None:
    return sources.get_feed(gameday)


def gameday_hint() -> int:
    """Completed rounds this year + 1: where the newest fantasy gameweek usually is."""
    try:
        return len(store.completed_events(pd.Timestamp.now().year)) + 1
    except Exception:
        return 1


def match_by_name(pool: pd.DataFrame, values: pd.Series, year: int) -> pd.Series:
    """Line up per-name values (from the fantasy feed) with the pool's rows, tolerating name differences."""
    exact = {str(k).lower(): v for k, v in values.items()}
    teams = {store.team_key(k): v for k, v in values.items()}
    surnames: dict[str, list] = {}
    for k, v in values.items():
        surnames.setdefault(str(k).split()[-1].lower(), []).append(v)
    out = {}
    for i, r in pool.iterrows():
        name = str(r["name"])
        if name.lower() in exact:
            out[i] = exact[name.lower()]
        elif r["type"] == "constructor" and store.team_key(name) in teams:
            out[i] = teams[store.team_key(name)]
        elif r["type"] == "driver" and len(surnames.get(name.split()[-1].lower(), [])) == 1:
            out[i] = surnames[name.split()[-1].lower()][0]
    return pd.Series(out, dtype=float).reindex(pool.index)


POINTS = {
    "fantasy_form": "Fantasy points: recent form",
    "fantasy_season": "Fantasy points: season average",
    "real_form": "Real championship points",
    "table": "Table values",
}


def fantasy_points(pool: pd.DataFrame, year: int, mode: str) -> tuple[pd.Series, str]:
    """Expected points per row from the F1 Fantasy feeds, and a note on what was used."""
    latest = feed_prices(gameday_hint())[2]
    latest_payload = feed_payload(latest)
    played = latest if sources.is_played(latest_payload) else latest - 1
    if played < 1:
        return pd.Series(index=pool.index, dtype=float), "No fantasy rounds scored yet."
    if mode == "fantasy_season":
        vals = sources.season_average(latest_payload, played)
        return match_by_name(pool, vals, year), f"Average fantasy points per round over {played} rounds."
    last = st.slider("Average over the last N rounds", 1, min(10, played), min(5, played), key="fantasy_n")
    feeds = [feed_payload(g) for g in range(played - last + 1, played + 1)]
    vals = sources.fantasy_form(feeds)
    return match_by_name(pool, vals, year), f"Average fantasy points over rounds {played - last + 1}–{played}."


SOURCES = {
    "saved": "My saved prices",
    "feed": "F1 Fantasy game",
    "upload": "Upload a CSV",
    "example": "Example (made-up numbers)",
}


def prices_panel(year: int) -> pd.DataFrame | None:
    """Pick where prices come from, optionally fill points from real form, edit, and save."""
    saved = sources.load_saved()
    options = (["saved"] if saved is not None else []) + ["feed", "upload", "example"]
    with st.expander("Prices and points predictions", expanded=saved is None, icon=":material/table_edit:"):
        src = st.segmented_control("Prices from", options, default=options[0], format_func=SOURCES.get,
                                   key="price_source") or options[0]
        note = ""
        if src == "saved":
            pool = saved
            note = f"Your table from {sources.SAVED.relative_to(sources.ROOT).as_posix()}."
        elif src == "feed":
            try:
                pool, stamp, gameweek = feed_prices(gameday_hint())
            except Exception as exc:
                st.error(f"Couldn't reach the F1 Fantasy feed ({exc}). Try another source.")
                return None
            age = (pd.Timestamp.utcnow().tz_localize(None) - stamp).days if stamp is not None else None
            note = (f"Prices from the F1 Fantasy game, gameweek {gameweek}"
                    + (f", updated {stamp:%d %b %Y %H:%M} UTC." if stamp is not None else "."))
            if age is not None and age > 14:
                st.warning(f"The game's feed hasn't updated for {age} days, so prices may be out of date. "
                           "Check them against the game, edit any that changed, then save.",
                           icon=":material/schedule:")
        elif src == "upload":
            up = st.file_uploader("CSV with columns name, type, price, expected_points", type="csv")
            if up is None:
                st.info("Choose a CSV file to load.")
                return None
            pool = sources.clean(pd.read_csv(up, comment="#"))
        else:
            pool = sources.load_example()
            note = "Made-up example numbers."

        blank = pool["expected_points"].isna().all()
        modes = [m for m in POINTS if not (blank and m == "table")]  # nothing to use if the table has no points
        mode = st.radio("Expected points from", modes, format_func=POINTS.get, horizontal=True,
                        index=modes.index("table") if "table" in modes else 0, key=f"pts_{src}",
                        help="Fantasy points come from the game's own scoring. Real championship points use the "
                             "drivers' and teams' race and sprint points, which is a rougher guide.")
        if mode != "table":
            try:
                if mode == "real_form":
                    last = st.slider("Average over the last N races", 1, 10, 5)
                    form, how = form_points(pool, year, last), f"Average championship points over the last {last} races."
                else:
                    form, how = fantasy_points(pool, year, mode)
            except Exception as exc:
                st.error(f"Couldn't get points ({exc}). Using the table values.")
                form, how = pd.Series(index=pool.index, dtype=float), ""
            missing = pool.loc[form.isna(), "name"].tolist()
            pool["expected_points"] = form.fillna(pool["expected_points"]).round(1)
            note += " " + how + (f" No data for {', '.join(missing)}, so kept the table value." if missing else "")
        pool["expected_points"] = pool["expected_points"].fillna(0.0)

        pool = st.data_editor(pool, num_rows="dynamic", width="stretch", hide_index=True, key=f"pool_{src}_{mode}",
                              column_config={
                                  "type": st.column_config.SelectboxColumn(options=["driver", "constructor"], required=True),
                                  "price": st.column_config.NumberColumn("price ($M)", format="%.1f"),
                                  "expected_points": st.column_config.NumberColumn("expected points", format="%.1f")})
        c1, c2 = st.columns([1, 3])
        if c1.button("Save as my prices", icon=":material/save:", width="stretch"):
            path = sources.save(pool)
            st.toast(f"Saved to {path.relative_to(sources.ROOT).as_posix()}", icon=":material/check:")
        c2.caption(note + " Edit any cell, then save to keep your table for next time.")
    return sources.clean(pool)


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

    pool = prices_panel(year)
    if pool is None or pool.empty:
        return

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
        ("Expected points", f"{team.expected_points:.1f}", "boost included"),
        ("Team cost", f"${team.cost:.1f}M", f"of ${budget:g}M"),
        ("Left in the bank", f"${max(budget - team.cost, 0.0):.1f}M", ""),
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
