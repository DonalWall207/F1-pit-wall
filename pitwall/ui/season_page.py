"""Season overview: championship podium, next race, standings, title fight, form guide, teammate battles."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pitwall import season
from pitwall.ui import store
from pitwall.ui.theme import (card_grid, chart, driver_card, esc, header, meter, podium, safe_colour,
                              table, team_card, tiles, who_cell)


def short_race(name: str) -> str:
    return str(name).replace(" Grand Prix", "").replace("Grand Prix", "").strip()


def next_race_html(ev) -> str:
    if ev is None:
        return ('<div class="pw-next"><div class="k">Season</div><div class="n">Chequered flag</div>'
                '<div class="l">That\'s all the races for this year.</div></div>')
    start = pd.Timestamp(ev["Session5DateUtc"])
    left = start - pd.Timestamp.now(tz="UTC").tz_localize(None)
    d, rem = divmod(max(int(left.total_seconds()), 0), 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    sprint = " · Sprint weekend" if "sprint" in str(ev.get("EventFormat", "")).lower() else ""
    return (f'<div class="pw-next"><div class="k">Next race · Round {int(ev["RoundNumber"])}{sprint}</div>'
            f'<div class="n">{esc(ev["EventName"])}</div>'
            f'<div class="l">{esc(ev["Location"])}, {esc(ev["Country"])} · {start:%a %d %b, %H:%M} UTC</div>'
            f'<div class="cd"><div><b>{d}</b><span>days</span></div><div><b>{h}</b><span>hrs</span></div>'
            f'<div><b>{m}</b><span>mins</span></div></div></div>')


def page() -> None:
    year = st.session_state.get("year")
    race = store.results(year, "race")
    if race.empty:
        header(f"{year} season", "Championship")
        st.info("No race results for this season yet. Pick another season in the sidebar.")
        return
    sprint = store.results(year, "sprint")
    quali = store.results(year, "qualifying")
    ds = store.driver_standings(year)
    cs = store.constructor_standings(year)
    n_done = race["round"].nunique()
    n_total = len(store.schedule(year))
    header(f"{year} World Championship", "Season overview",
           f"After round {race['round'].max()} of {n_total} · {short_race(race.sort_values('round')['raceName'].iloc[-1])} GP")

    # ---- leaders + next race
    left, right = st.columns([2.3, 1], gap="medium")
    with left:
        cards = [driver_card(store.person(year, r.driverCode), pos=f"P{int(r.position)}",
                             stat=f"{r.points:g}", stat_label="Points")
                 for r in ds.head(3).itertuples()]
        podium(cards)
    with right:
        st.html(next_race_html(store.next_event(year)) if year >= pd.Timestamp.now().year
                else next_race_html(None))

    summary = season.driver_summary(race, quali, sprint)
    winners = race[race["position"] == 1]["driverCode"]
    lead = ds["points"].iloc[0] - ds["points"].iloc[1] if len(ds) > 1 else 0
    most_wins = summary.sort_values("Wins", ascending=False).iloc[0]
    most_poles = summary.sort_values("Poles", ascending=False).iloc[0]
    tiles([
        ("Rounds", f"{n_done} / {n_total}", f"{len(sprint['round'].unique()) if len(sprint) else 0} sprints"),
        ("Leader's margin", f"+{lead:g} pts", f"{ds['driverCode'].iloc[0]} over {ds['driverCode'].iloc[1]}"),
        ("Race winners", str(winners.nunique()), ", ".join(winners.value_counts().index[:5])),
        ("Most wins", f"{most_wins.name} · {int(most_wins.Wins)}", f"{int(most_wins.Podiums)} podiums",
         store.person(year, most_wins.name)["colour"]),
        ("Most poles", f"{most_poles.name} · {int(most_poles.Poles)}", "qualifying P1",
         store.person(year, most_poles.name)["colour"]),
    ])

    tabs = st.tabs(["Drivers", "Constructors", "Title fight", "Form guide", "Teammates", "Wins & podiums"])

    with tabs[0]:
        top = ds["points"].max() or 1
        rows = []
        for r in ds.itertuples():
            p = store.person(year, r.driverCode)
            s = summary.loc[r.driverCode] if r.driverCode in summary.index else None
            rows.append([esc(r.positionText), who_cell(p),
                         f'<span class="dim">{int(r.wins)}</span>',
                         f'<span class="dim">{"" if s is None else int(s.Podiums)}</span>',
                         f'<span class="dim">{"" if s is None else int(s.Poles)}</span>',
                         meter(r.points, top, p["colour"]), f'<div class="pts">{r.points:g}</div>'])
        table(["Pos", "Driver", "Wins", "Podiums", "Poles", "", "Pts"], rows)

    with tabs[1]:
        if cs.empty:
            st.info("No constructor standings for this season.")
        else:
            top3 = [team_card(store.team_display(year, r.constructorName),
                              store.team_colour(year, r.constructorName), pos=f"P{int(r.position)}",
                              stat=f"{r.points:g}", stat_label="Points")
                    for r in cs.head(3).itertuples()]
            card_grid(top3)
            top = cs["points"].max() or 1
            rows = []
            for r in cs.itertuples():
                c = store.team_colour(year, r.constructorName)
                rows.append([esc(r.positionText),
                             f'<div class="who" style="--team:{safe_colour(c)}"><div class="bar"></div>'
                             f'<div class="nm"><b>{esc(store.team_display(year, r.constructorName))}</b></div></div>',
                             f'<span class="dim">{int(r.wins)}</span>', meter(r.points, top, c),
                             f'<div class="pts">{r.points:g}</div>'])
            table(["Pos", "Team", "Wins", "", "Pts"], rows)

    with tabs[2]:
        who = st.segmented_control("Championship", ["Drivers", "Constructors"], default="Drivers",
                                   key="title_fight", label_visibility="collapsed")
        names = race.drop_duplicates("round").set_index("round")["raceName"].map(short_race)
        fig = go.Figure()
        if who == "Constructors":
            prog = season.points_progression(race, sprint, by="constructorName")
            for team in prog.iloc[-1].sort_values(ascending=False).index:
                fig.add_trace(go.Scatter(x=[names.get(r, r) for r in prog.index], y=prog[team],
                                         name=store.team_display(year, team), mode="lines",
                                         line=dict(color=store.team_colour(year, team), width=3)))
        else:
            n = st.slider("Drivers shown", 2, 22, 8, key="title_n")
            prog = season.points_progression(race, sprint)
            order = list(prog.iloc[-1].sort_values(ascending=False).index[:n])
            styles = store.line_styles(order, year)
            for code in order:
                fig.add_trace(go.Scatter(x=[names.get(r, r) for r in prog.index], y=prog[code], name=code,
                                         mode="lines", line=dict(width=3, **styles[code])))
        fig.update_layout(yaxis_title="Points", hovermode="x unified", legend=dict(orientation="v"))
        chart(fig, 520)

    with tabs[3]:
        grid = season.finish_grid(race)
        order = [c for c in ds["driverCode"] if c in grid.index]
        grid = grid.loc[order]
        names = race.drop_duplicates("round").set_index("round")["raceName"].map(short_race)
        text = grid.map(lambda v: "" if pd.isna(v) else f"{int(v)}")
        fig = go.Figure(go.Heatmap(
            z=grid.values, x=[names.get(r, r) for r in grid.columns], y=grid.index, text=text.values,
            texttemplate="%{text}", textfont=dict(size=11), zmin=1, zmax=20, xgap=2, ygap=2,
            colorscale=[[0, "#F7D046"], [0.1, "#E10600"], [0.45, "#5a1a1a"], [1, "#22222c"]],
            colorbar=dict(title="Finish", tickvals=[1, 5, 10, 15, 20]),
            hovertemplate="%{y} · %{x}: P%{z}<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(tickangle=-45)
        chart(fig, max(420, 26 * len(order) + 120))
        st.caption("Finishing position in every race. Blank squares are retirements or missed races.")

    with tabs[4]:
        tb = season.teammate_battles(quali)
        if tb.empty:
            st.info("No teammate data yet.")
        else:
            fig = go.Figure()
            for r in tb.itertuples():
                c = store.team_colour(year, r.Team)
                label = store.team_display(year, r.Team)
                fig.add_trace(go.Bar(y=[label], x=[-r.WinsA], orientation="h", marker_color=c,
                                     text=f"{r.A} {r.WinsA}", textposition="inside", insidetextanchor="start",
                                     hovertemplate=f"{r.A}: {r.WinsA}<extra>{label}</extra>", showlegend=False))
                fig.add_trace(go.Bar(y=[label], x=[r.WinsB], orientation="h", marker_color=c, opacity=.55,
                                     text=f"{r.WinsB} {r.B}", textposition="inside", insidetextanchor="end",
                                     hovertemplate=f"{r.B}: {r.WinsB}<extra>{label}</extra>", showlegend=False))
            fig.update_layout(barmode="relative", bargap=.35, xaxis=dict(showticklabels=False, zeroline=True,
                              zerolinecolor="#fff", zerolinewidth=2), yaxis=dict(autorange="reversed"),
                              title="Qualifying head-to-head between teammates")
            chart(fig, 520)

    with tabs[5]:
        s = summary[(summary["Podiums"] > 0) | (summary["Poles"] > 0)].sort_values(["Wins", "Podiums"], ascending=False)
        fig = go.Figure()
        fig.add_trace(go.Bar(x=s.index, y=s["Wins"], name="Wins", marker_color="#F7D046"))
        fig.add_trace(go.Bar(x=s.index, y=s["Podiums"] - s["Wins"], name="Other podiums", marker_color="#E10600"))
        fig.add_trace(go.Scatter(x=s.index, y=s["Poles"], name="Poles", mode="markers",
                                 marker=dict(symbol="diamond", size=13, color="#fff", line=dict(color="#000", width=1))))
        fig.update_layout(barmode="stack", yaxis_title="Count", legend=dict(orientation="h", y=1.08))
        chart(fig, 460)
        cols = ["Starts", "Wins", "Podiums", "Poles", "FastestLaps", "DNFs", "AvgQuali", "AvgFinish", "AvgGained", "Points"]
        st.dataframe(summary[[c for c in cols if c in summary]].round(1), width="stretch",
                     column_config={"AvgGained": st.column_config.NumberColumn("Avg places gained", format="%+.1f"),
                                    "AvgQuali": "Avg grid (quali)", "AvgFinish": "Avg finish",
                                    "FastestLaps": "Fastest laps"})
