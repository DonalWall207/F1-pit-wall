"""Head-to-head: fastest-lap telemetry, track dominance, lap times and the season record of two drivers."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from pitwall import season
from pitwall.compare import (fastest_lap_telemetry, format_laptime, lap_times, minisector_dominance,
                             sector_times, time_delta)
from pitwall.data import SignInRequired
from pitwall.ui import store
from pitwall.ui.theme import chart, driver_card, esc, header, safe_colour, tiles


def rotate(x, y, degrees: float):
    a = np.deg2rad(degrees)
    return x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)


def h2h_html(rows: list[tuple[str, float, float, str]], col_a: str, col_b: str) -> str:
    """Mirrored bars: (label, value a, value b, format)."""
    out = ['<div class="pw-h2h">']
    for label, va, vb, fmt in rows:
        top = max(abs(va), abs(vb)) or 1
        wa, wb = 100 * abs(va) / top, 100 * abs(vb) / top
        out.append(
            f'<div class="row"><div class="v">{fmt.format(va)}</div>'
            f'<div class="bar l"><span style="width:{wa:.0f}%;background:{safe_colour(col_a)}"></span></div>'
            f'<div class="lab">{esc(label)}</div>'
            f'<div class="bar"><span style="width:{wb:.0f}%;background:{safe_colour(col_b)}"></span></div>'
            f'<div class="v">{fmt.format(vb)}</div></div>')
    return "".join(out) + "</div>"


def page() -> None:
    year = st.session_state.get("year")
    header("Head to head", "Driver comparison", "Fastest laps, telemetry and the season record, side by side")
    events = store.completed_events(year)
    if events.empty:
        st.info("No completed events this season yet.")
        return

    c1, c2 = st.columns([2, 1])
    labels = {int(r.RoundNumber): f"R{int(r.RoundNumber)} · {r.EventName}" for r in events.itertuples()}
    rnd = c1.selectbox("Event", list(labels)[::-1], format_func=labels.get, key=f"cmp_round_{year}")
    row = events[events["RoundNumber"] == rnd].iloc[0]
    kinds = [row[f"Session{n}"] for n in range(1, 6)
             if isinstance(row.get(f"Session{n}"), str) and row[f"Session{n}"]
             and pd.Timestamp(row[f"Session{n}DateUtc"]) < pd.Timestamp.now(tz="UTC").tz_localize(None)]
    kind = c2.selectbox("Session", kinds, index=kinds.index("Qualifying") if "Qualifying" in kinds else len(kinds) - 1)

    try:
        ses = store.session(year, int(rnd), kind, telemetry=True)
    except SignInRequired as exc:
        st.warning(str(exc), icon=":material/lock:")
        return
    except Exception as exc:
        st.error(f"Could not load the session: {exc}")
        return
    drivers = [d for d in ses.results.sort_values("Position")["Abbreviation"] if isinstance(d, str)]
    if len(drivers) < 2:
        st.warning("Not enough drivers in this session.")
        return

    left, mid, right = st.columns([5, 1, 5])
    a = left.selectbox("Driver A", drivers, index=0, key="cmp_a")
    b = right.selectbox("Driver B", [d for d in drivers if d != a], index=0, key="cmp_b")
    pa, pb = store.person(year, a), store.person(year, b)
    col_a, col_b = safe_colour(pa["colour"]), safe_colour(pb["colour"])
    if col_a.lower() == col_b.lower():  # teammates share a colour
        col_b = "#FFFFFF"

    try:
        lap_a, tel_a = fastest_lap_telemetry(ses, a)
        lap_b, tel_b = fastest_lap_telemetry(ses, b)
    except Exception as exc:
        st.error(str(exc))
        return
    ta, tb = lap_a["LapTime"].total_seconds(), lap_b["LapTime"].total_seconds()

    with left:
        st.html(driver_card(pa, stat=format_laptime(ta), stat_label=f"Fastest lap · {lap_a.get('Compound', '')}",
                            badge="FASTER" if ta < tb else ""))
    with mid:
        st.html('<div class="pw-vs">VS</div>')
    with right:
        st.html(driver_card(pb, stat=format_laptime(tb), stat_label=f"Fastest lap · {lap_b.get('Compound', '')}",
                            badge="FASTER" if tb < ta else ""))

    sa, sb = sector_times(lap_a), sector_times(lap_b)
    items = [("Gap", f"{abs(tb - ta):.3f}s", f"{a if ta < tb else b} quicker")]
    for i in range(3):
        if sa[i] and sb[i]:
            win = a if sa[i] < sb[i] else b
            items.append((f"Sector {i + 1}", f"{win} by {abs(sa[i] - sb[i]):.3f}s",
                          f"{a} {sa[i]:.3f} · {b} {sb[i]:.3f}", col_a if win == a else col_b))
    items.append(("Top speed", f"{tel_a['Speed'].max():.0f} / {tel_b['Speed'].max():.0f}", f"km/h · {a} / {b}"))
    tiles(items)

    t1, t2, t3, t4 = st.tabs(["Track dominance", "Telemetry", "Lap times", "Season head to head"])

    with t1:
        if {"X", "Y"} <= set(tel_a):
            track, gains = minisector_dominance(tel_a, tel_b)
            try:
                rot = float(ses.get_circuit_info().rotation)
            except Exception:
                rot = 0.0
            x, y = rotate(track["X"].to_numpy(), track["Y"].to_numpy(), rot)
            track["Xr"], track["Yr"] = x, y
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color="#000", width=16),
                                     hoverinfo="skip", showlegend=False))
            shown = set()
            for sec, d in track.groupby("Sector"):
                nxt = track[track["Sector"] == sec + 1].head(1)
                d = pd.concat([d, nxt])
                who = int(d["Faster"].iloc[0])
                code, colour = (a, col_a) if who == 0 else (b, col_b)
                fig.add_trace(go.Scatter(x=d["Xr"], y=d["Yr"], mode="lines", line=dict(color=colour, width=9),
                                         name=code, legendgroup=code, showlegend=code not in shown,
                                         hovertemplate=f"Mini-sector {sec + 1}: {code} by {abs(gains[sec]):.3f}s<extra></extra>"))
                shown.add(code)
            fig.update_xaxes(visible=False)
            fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1)
            fig.update_layout(legend=dict(orientation="h", y=1.02, font=dict(size=15)))
            b_wins = int((gains > 0).sum())  # gains = a time - b time, so > 0 means b was quicker
            st.caption(f"The lap is split into {len(gains)} equal mini-sectors, each coloured by the driver who was "
                       f"quicker through it. {a} wins {len(gains) - b_wins}, {b} wins {b_wins}.")
            chart(fig, 620)
        else:
            st.info("No position data for this session.")

    with t2:
        delta = time_delta(tel_a, tel_b)
        channels = [("Gap (s)", None), ("Speed (km/h)", "Speed"), ("Throttle %", "Throttle"),
                    ("Brake", "Brake"), ("Gear", "nGear")]
        fig = make_subplots(rows=len(channels), cols=1, shared_xaxes=True, vertical_spacing=0.025,
                            row_heights=[0.16, 0.36, 0.18, 0.1, 0.2])
        fig.add_trace(go.Scatter(x=delta["Distance"], y=delta["Delta"], name=f"{b} vs {a}",
                                 line=dict(color=col_b, width=2), fill="tozeroy",
                                 fillcolor="rgba(255,255,255,.08)", showlegend=False), row=1, col=1)
        for r, (_, ch) in enumerate(channels[1:], start=2):
            for code, tel, colour in ((a, tel_a, col_a), (b, tel_b, col_b)):
                if ch in tel:
                    fig.add_trace(go.Scatter(x=tel["Distance"], y=tel[ch], name=code, legendgroup=code,
                                             showlegend=r == 2, line=dict(color=colour, width=1.8)), row=r, col=1)
        for r, (label, _) in enumerate(channels, start=1):
            fig.update_yaxes(title_text=label, row=r, col=1)
        fig.update_xaxes(title_text="Distance (m)", row=len(channels), col=1)
        fig.update_layout(hovermode="x unified", legend=dict(orientation="h", y=1.03))
        chart(fig, 900)
        st.caption(f"Gap above zero means {b} is behind {a} at that point of the lap.")

    with t3:
        lt = lap_times(ses, [a, b])
        if lt["LapNumber"].nunique() > 3:
            fig = go.Figure()
            for code, colour in ((a, col_a), (b, col_b)):
                d = lt[lt["Driver"] == code]
                fig.add_trace(go.Scatter(x=d["LapNumber"], y=d["LapTime"], mode="lines+markers", name=code,
                                         line=dict(color=colour, width=2.5), marker=dict(size=7),
                                         text=d["Compound"], hovertemplate="Lap %{x}: %{y:.3f}s (%{text})"))
            fig.update_layout(xaxis_title="Lap", yaxis_title="Lap time (s)", hovermode="x unified")
            chart(fig, 460)
            st.caption("Pit laps and slow laps (safety car, traffic) are left out.")
        else:
            st.info("Too few laps in this session for a lap time chart. Try the race.")

    with t4:
        race = store.results(year, "race")
        quali = store.results(year, "qualifying")
        sprint = store.results(year, "sprint")
        if race.empty:
            st.info("No season results yet.")
        else:
            h2h = season.head_to_head(race, quali, a, b)
            summ = season.driver_summary(race, quali, sprint)
            get = lambda code, col: float(summ.loc[code, col]) if code in summ.index and pd.notna(summ.loc[code, col]) else 0.0
            rows = [("Ahead in qualifying", h2h.loc["Qualifying", a], h2h.loc["Qualifying", b], "{:.0f}"),
                    ("Ahead in the race", h2h.loc["Race", a], h2h.loc["Race", b], "{:.0f}")]
            for label, col, fmt in [("Points", "Points", "{:.0f}"), ("Wins", "Wins", "{:.0f}"),
                                    ("Podiums", "Podiums", "{:.0f}"), ("Poles", "Poles", "{:.0f}"),
                                    ("Fastest laps", "FastestLaps", "{:.0f}"), ("Retirements", "DNFs", "{:.0f}"),
                                    ("Average finish", "AvgFinish", "{:.1f}"), ("Average grid", "AvgQuali", "{:.1f}")]:
                rows.append((label, get(a, col), get(b, col), fmt))
            st.html(f'<div class="pw-h2h-head"><b style="color:{col_a}">{esc(a)}</b>'
                    f'<span>{year} season</span><b style="color:{col_b}">{esc(b)}</b></div>'
                    + h2h_html(rows, col_a, col_b))
            prog = season.points_progression(race, sprint)
            names = race.drop_duplicates("round").set_index("round")["raceName"].str.replace(" Grand Prix", "")
            fig = go.Figure()
            for code, colour in ((a, col_a), (b, col_b)):
                if code in prog:
                    fig.add_trace(go.Scatter(x=[names.get(r, r) for r in prog.index], y=prog[code], name=code,
                                             mode="lines+markers", line=dict(color=colour, width=3)))
            fig.update_layout(yaxis_title="Points", hovermode="x unified", title="Points through the season")
            chart(fig, 420)
