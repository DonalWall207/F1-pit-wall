"""Race hub: podium, results, position chart, tyre strategy, gaps, pace and movers for one Grand Prix."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pitwall import race as ra
from pitwall.compare import format_laptime
from pitwall.data import SignInRequired
from pitwall.ui import store
from pitwall.ui.theme import COMPOUND_COLOURS, chart, driver_card, esc, header, podium, table, tiles, who_cell


def fmt_td(td) -> str:
    s = td.total_seconds()
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{sec:06.3f}" if h else f"{int(m)}:{sec:06.3f}"


def result_time(r, winner: bool, lead_laps: float | None = None) -> str:
    """Race time for the winner, gap for others on the lead lap, laps down or status for the rest."""
    status = str(r.get("Status") or "")
    laps = r.get("Laps")
    if not winner and lead_laps and pd.notna(laps) and status in ("Finished", "Lapped") and laps < lead_laps:
        n = int(lead_laps - laps)
        return f"+{n} Lap" + ("s" if n > 1 else "")
    t = r.get("Time")
    if status in ("Finished", "Lapped", "") and t is not None and not pd.isna(t):
        return fmt_td(t) if winner else f"+{t.total_seconds():.3f}s"
    return status


def page() -> None:
    year = st.session_state.get("year")
    events = store.completed_events(year)
    if events.empty:
        header("Race hub", f"{year}")
        st.info("No races completed this season yet.")
        return
    labels = {int(r.RoundNumber): f"R{int(r.RoundNumber)} · {r.EventName}" for r in events.itertuples()}
    rnd = st.selectbox("Grand Prix", list(labels)[::-1], format_func=labels.get, key=f"race_round_{year}")
    ev = events[events["RoundNumber"] == rnd].iloc[0]
    header(ev["EventName"], f"Round {rnd} · {ev['Location']}, {ev['Country']}",
           f"{pd.Timestamp(ev['Session5DateUtc']):%A %d %B %Y}")
    try:
        ses = store.session(year, int(rnd), "R")
    except SignInRequired as exc:
        st.warning(str(exc), icon=":material/lock:")
        return
    except Exception as exc:
        st.error(f"Could not load this race: {exc}")
        return

    res = ses.results.sort_values("Position")
    laps = ses.laps
    finished = res.dropna(subset=["Position"])
    order = [d for d in finished["Abbreviation"]]
    lead_laps = finished["Laps"].iloc[0] if len(finished) and "Laps" in finished else None

    podium([driver_card(store.person(year, r["Abbreviation"]), pos=f"P{int(r['Position'])}",
                        stat=result_time(r, i == 0, lead_laps), stat_label="Race time" if i == 0 else "Gap")
            for i, (_, r) in enumerate(finished.head(3).iterrows())])

    pole = res[res["GridPosition"] == 1]["Abbreviation"]
    fl = laps.pick_fastest()
    movers = ra.places_gained(res)
    dnf = res[~res["Status"].astype(str).str.contains("Finished|Lap", case=False, na=False)]
    items = []
    if len(pole):
        items.append(("Pole position", pole.iloc[0], "started P1", store.person(year, pole.iloc[0])["colour"]))
    if fl is not None and not getattr(fl, "empty", False):
        items.append(("Fastest lap", format_laptime(fl["LapTime"].total_seconds()),
                      f"{fl['Driver']} · lap {int(fl['LapNumber'])}", store.person(year, fl["Driver"])["colour"]))
    if len(movers):
        m = movers.iloc[0]
        items.append(("Driver of the climb", f"{m.Driver} +{m.Gained}", f"P{m.Grid} → P{m.Finish}",
                      store.person(year, m.Driver)["colour"]))
    items.append(("Laps", f"{int(laps['LapNumber'].max())}", f"{len(order)} classified"))
    items.append(("Retirements", str(len(dnf)), ", ".join(dnf["Abbreviation"].head(4)) or "none"))
    tiles(items)

    tabs = st.tabs(["Results", "Positions", "Tyre strategy", "Gaps", "Race pace", "Movers"])
    styles = store.line_styles(list(res["Abbreviation"]), year)

    with tabs[0]:
        rows = []
        for i, (_, r) in enumerate(res.iterrows()):
            p = store.person(year, r["Abbreviation"])
            grid = int(r["GridPosition"]) if r["GridPosition"] > 0 else "PL"
            gain = ""
            if pd.notna(r["Position"]) and r["GridPosition"] > 0:
                g = int(r["GridPosition"] - r["Position"])
                gain = (f'<span style="color:#3ad07a">▲{g}</span>' if g > 0
                        else f'<span style="color:#ff5a52">▼{-g}</span>' if g < 0 else '<span class="dim">–</span>')
            pos = esc(r.get("ClassifiedPosition") or (int(r["Position"]) if pd.notna(r["Position"]) else ""))
            rows.append([pos, who_cell(p), f'<span class="dim">{grid}</span>', gain,
                         esc(result_time(r, i == 0, lead_laps)), f'<div class="pts">{r["Points"]:g}</div>'])
        table(["Pos", "Driver", "Grid", "+/-", "Time / status", "Pts"], rows)

    with tabs[1]:
        fig = go.Figure()
        for code in res["Abbreviation"]:
            d = laps[laps["Driver"] == code].sort_values("LapNumber")
            if d.empty:
                continue
            fig.add_trace(go.Scatter(x=d["LapNumber"], y=d["Position"], name=code, mode="lines",
                                     line=dict(width=2.5, **styles.get(code, {})),
                                     hovertemplate=f"{code} · lap %{{x}}: P%{{y}}<extra></extra>"))
            last = d.iloc[-1]
            fig.add_annotation(x=last["LapNumber"], y=last["Position"], text=code, showarrow=False,
                               xanchor="left", xshift=6, font=dict(color=styles.get(code, {}).get("color", "#fff"), size=11))
        fig.update_yaxes(range=[len(res) + 0.5, 0.5], dtick=1, title="Position")
        fig.update_xaxes(title="Lap")
        fig.update_layout(showlegend=False, margin=dict(r=50))
        chart(fig, 620)

    with tabs[2]:
        st_df = ra.stints(laps)
        fig = go.Figure()
        shown = set()
        for code in order:
            for s in st_df[st_df["Driver"] == code].itertuples():
                comp = str(s.Compound).upper()
                fig.add_trace(go.Bar(y=[code], x=[s.Laps], base=[s.Start - 1], orientation="h",
                                     marker=dict(color=COMPOUND_COLOURS.get(comp, "#666"),
                                                 line=dict(color="#0F0F14", width=2)),
                                     name=comp.title(), legendgroup=comp, showlegend=comp not in shown,
                                     text=f"{comp[:1]} · {int(s.Laps)}", textposition="inside",
                                     insidetextanchor="middle", textfont=dict(color="#111", size=11),
                                     hovertemplate=f"{code} · {comp.title()}: laps {int(s.Start)}–{int(s.End)}<extra></extra>"))
                shown.add(comp)
        fig.update_layout(barmode="overlay", xaxis_title="Lap", legend=dict(orientation="h", y=1.06),
                          yaxis=dict(autorange="reversed", categoryorder="array", categoryarray=order))
        chart(fig, max(460, 28 * len(order) + 100))

    with tabs[3]:
        gaps = ra.gap_to_leader(laps)
        pick = st.multiselect("Drivers", order, default=order[:6], key=f"gap_pick_{year}_{rnd}")
        fig = go.Figure()
        for code in pick:
            d = gaps[gaps["Driver"] == code].sort_values("LapNumber")
            fig.add_trace(go.Scatter(x=d["LapNumber"], y=d["Gap"], name=code, mode="lines",
                                     line=dict(width=2.5, **styles.get(code, {}))))
        fig.update_layout(xaxis_title="Lap", yaxis_title="Seconds behind leader", hovermode="x unified")
        fig.update_yaxes(autorange="reversed")
        chart(fig, 520)

    with tabs[4]:
        pace = ra.race_pace(laps)
        fig = go.Figure()
        for code in order:
            d = pace[pace["Driver"] == code]
            if d.empty:
                continue
            c = styles.get(code, {}).get("color", "#888")
            fig.add_trace(go.Box(y=d["LapTime"], name=code, marker_color=c, line_color=c, fillcolor=c,
                                 opacity=.85, boxpoints=False, showlegend=False))
        fig.update_layout(yaxis_title="Lap time (s)", title="Clean-lap pace (pit laps and slow laps removed)")
        chart(fig, 520)

    with tabs[5]:
        mv = movers.sort_values("Gained")
        fig = go.Figure(go.Bar(x=mv["Gained"], y=mv["Driver"], orientation="h",
                               marker_color=["#3ad07a" if g > 0 else "#ff5a52" if g < 0 else "#555" for g in mv["Gained"]],
                               text=[f"{g:+d}" for g in mv["Gained"]], textposition="outside",
                               customdata=mv[["Grid", "Finish"]],
                               hovertemplate="%{y}: P%{customdata[0]} → P%{customdata[1]}<extra></extra>"))
        fig.update_layout(xaxis_title="Places gained from grid to flag")
        chart(fig, max(420, 24 * len(mv) + 80))
