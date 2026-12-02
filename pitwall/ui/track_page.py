"""Track lab: compare up to four fastest laps at one circuit, from any driver, session or season,
corner by corner."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from pitwall import data
from pitwall.compare import fastest_lap_telemetry, format_laptime, time_delta
from pitwall.corners import compare_corners, corner_zones, minisector_leaders
from pitwall.data import SignInRequired
from pitwall.ui import store
from pitwall.ui.charts import circuit, telemetry_figure, track_figure
from pitwall.ui.theme import card_grid, chart, driver_card, esc, header, safe_colour, table

MAX_LAPS = 4
EXTRA_COLOURS = ["#FFFFFF", "#F7D046", "#FF6EC7", "#8BE9FD"]
SHORT = {"Qualifying": "Q", "Race": "Race", "Sprint": "Sprint", "Sprint Qualifying": "SQ",
         "Sprint Shootout": "SQ", "Practice 1": "FP1", "Practice 2": "FP2", "Practice 3": "FP3"}


def distinct_colours(colours: list[str]) -> list[str]:
    """Team colours, swapped for a spare colour when two laps would share one."""
    used, out = set(), []
    for c in colours:
        c = safe_colour(c)
        if c.lower() in used:
            c = next(x for x in EXTRA_COLOURS if x.lower() not in used)
        used.add(c.lower())
        out.append(c)
    return out


def lap_labels(laps: list[dict]) -> list[str]:
    """Short unique names: driver code, plus the year and session only where they differ."""
    years = {l["year"] for l in laps}
    kinds = {l["kind"] for l in laps}
    names = []
    for l in laps:
        n = l["code"]
        if len(years) > 1:
            n += f" {l['year']}"
        if len(kinds) > 1:
            n += f" {SHORT.get(l['kind'], l['kind'])}"
        names.append(n)
    for i, n in enumerate(names):  # still clashing (same driver, year and session twice)
        if names.count(n) > 1:
            names[i] = f"{n} #{i + 1}"
    return names


def lap_slot(i: int, track_key: str, location: str, years: list[int], default_year: int,
             taken: list[tuple[int, str]]) -> dict | None:
    """One row of pickers (season, session, driver). Returns the loaded lap, or None."""
    c_year, c_kind, c_drv = st.columns([1, 1.3, 1.7])
    year = c_year.selectbox("Season", years, index=years.index(default_year) if default_year in years else 0,
                            key=f"lab_{track_key}_y{i}", label_visibility="visible" if i == 0 else "collapsed")
    ev = store.event_at(int(year), location)
    if ev is None:
        c_kind.caption("No race here that season.")
        return None
    kinds = store.past_sessions(ev)
    default_kind = "Qualifying" if "Qualifying" in kinds else kinds[-1]
    kind = c_kind.selectbox("Session", kinds, index=kinds.index(default_kind), key=f"lab_{track_key}_k{i}",
                            label_visibility="visible" if i == 0 else "collapsed")
    try:
        ses = store.session(int(year), int(ev["RoundNumber"]), kind, telemetry=True)
    except SignInRequired as exc:
        c_drv.warning(str(exc), icon=":material/lock:")
        return None
    except Exception as exc:
        c_drv.error(f"Couldn't load {year} {kind}: {exc}")
        return None
    drivers = [d for d in ses.results.sort_values("Position")["Abbreviation"] if isinstance(d, str)]
    if not drivers:
        c_drv.caption("No drivers in this session.")
        return None
    ppl = store.people(int(year))
    # default to the next driver down the order when an earlier lap uses the same session
    code = c_drv.selectbox("Driver", drivers, index=min(taken.count((int(year), kind)), len(drivers) - 1),
                           key=f"lab_{track_key}_d{i}_{year}_{kind}",
                           format_func=lambda c: f"{c} · {ppl.get(c, {}).get('first', '')} {ppl.get(c, {}).get('last', '')}",
                           label_visibility="visible" if i == 0 else "collapsed")
    try:
        lap, tel = fastest_lap_telemetry(ses, code)
    except Exception as exc:
        c_drv.caption(f"No timed lap: {exc}")
        return None
    return {"year": int(year), "kind": kind, "code": code, "session": ses, "lap": lap, "tel": tel,
            "person": store.person(int(year), code), "time": lap["LapTime"].total_seconds(), "event": ev}


def page() -> None:
    year = st.session_state.get("year")
    header("Track lab", "Corners, tracks and seasons",
           "Compare up to four fastest laps at one circuit, from any driver, session or season")
    events = store.completed_events(year)
    if events.empty:
        st.info("No completed events this season yet. Pick another season in the sidebar.")
        return

    labels = {i: f"{r.EventName} · {r.Location}" for i, r in events.iterrows()}
    ev_idx = st.selectbox("Circuit", list(labels)[::-1], format_func=labels.get, key=f"lab_track_{year}")
    location = events.loc[ev_idx, "Location"]
    track_key = data.circuit_key(location)
    years = [y for y in range(pd.Timestamp.now().year, 2017, -1) if store.event_at(y, location) is not None]
    if not years:
        st.info("No race data for this circuit yet.")
        return

    n_key = f"lab_n_{track_key}"
    n = st.session_state.setdefault(n_key, 2)
    st.markdown("##### Laps to compare")
    earlier = [y for y in years if y < year]
    defaults = [year, earlier[0] if earlier else year] + [year] * (MAX_LAPS - 2)
    laps, taken = [], []
    for i in range(n):
        lap = lap_slot(i, track_key, location, years, defaults[i], taken)
        if lap:
            laps.append(lap)
            taken.append((lap["year"], lap["kind"]))
    b1, b2, _ = st.columns([1, 1, 4])
    if b1.button("Add a lap", icon=":material/add:", disabled=n >= MAX_LAPS, width="stretch"):
        st.session_state[n_key] = n + 1
        st.rerun()
    if b2.button("Remove last", icon=":material/remove:", disabled=n <= 2, width="stretch"):
        st.session_state[n_key] = n - 1
        st.rerun()

    if not laps:
        return
    for lap, name, colour in zip(laps, lap_labels(laps),
                                 distinct_colours([l["person"]["colour"] for l in laps])):
        lap["name"], lap["colour"] = name, colour
    best = min(l["time"] for l in laps)
    card_grid([driver_card({**l["person"], "colour": l["colour"]}, stat=format_laptime(l["time"]),
                           stat_label=f"{l['year']} · {l['kind']}",
                           badge="FASTEST" if l["time"] == best and len(laps) > 1 else
                           (f"+{l['time'] - best:.3f}s" if len(laps) > 1 else ""))
               for l in laps])
    if len(laps) < 2:
        st.info("Pick at least two laps to compare.")
        return

    ref = laps[0]
    corners, rotation = circuit(ref["session"])
    lengths = [l["tel"]["Distance"].max() for l in laps]
    if max(lengths) - min(lengths) > 0.02 * min(lengths):
        st.warning(f"These laps differ in length by {max(lengths) - min(lengths):.0f} m, so the layout may have "
                   f"changed between seasons. Corners follow {ref['name']}'s lap.", icon=":material/warning:")
    has_xy = all({"X", "Y"} <= set(l["tel"]) for l in laps)

    t_focus, t_all, t_map, t_lap = st.tabs(["Corner focus", "Corner by corner", "Track map", "Full lap"])
    zones = corner_zones(corners, min(lengths)) if corners is not None and len(corners) else None
    cmp = compare_corners({l["name"]: l["tel"] for l in laps}, zones) if zones is not None else None
    trace_set = [(l["name"], l["tel"], l["colour"]) for l in laps]

    with t_focus:
        if zones is None:
            st.info("No corner data for this circuit.")
        else:
            pick = st.pills("Corner", list(zones["Corner"]), default=zones["Corner"].iloc[0],
                            key=f"lab_corner_{track_key}") or zones["Corner"].iloc[0]
            z = zones.set_index("Corner").loc[pick]
            lo, hi = max(z.Start - 120, 0), z.End + 120
            left, right = st.columns([1, 1.6], gap="medium")
            with left:
                if has_xy:
                    chart(track_figure(ref["tel"], rotation, corners, highlight=(z.Start, z.End), label_size=10), 420)
                stats = cmp[cmp["Corner"] == pick].set_index("Lap")
                quickest = stats["Time"].idxmin()
                st.html(f'<div class="pw-sub">Quickest through {esc(pick)}: <b style="color:#fff">{esc(quickest)}</b></div>')
            with right:
                chart(telemetry_figure(trace_set, lo, hi, corners=corners, apex=float(z.Distance)), 520)
            rows = []
            for l in laps:
                s = stats.loc[l["name"]]
                brake = "no braking" if pd.isna(s.BrakePoint) else f"{s.BrakePoint:.0f} m before"
                lost = "quickest" if s.TimeLost < 0.0005 else f"+{s.TimeLost:.3f}s"
                rows.append([f'<span style="color:{l["colour"]}">●</span>',
                             f'<b>{esc(l["name"])}</b>', f'{s.MinSpeed:.0f} km/h',
                             f'{s.EntrySpeed:.0f} → {s.ExitSpeed:.0f}', esc(s.Gear), esc(brake),
                             f'{s.Time:.3f}s', f'<div class="pts">{esc(lost)}</div>'])
            table(["", "Lap", "Apex speed", "Entry → exit", "Gear", "Brakes", "Time in corner", "Lost"], rows)
            st.caption("Each corner covers the track from halfway after the previous corner to halfway before "
                       "the next (at most 250 m either side). The braking point is where braking starts, "
                       "measured back from the corner marker.")

    with t_all:
        if cmp is None:
            st.info("No corner data for this circuit.")
        else:
            order = list(zones["Corner"])
            lost = cmp.pivot(index="Lap", columns="Corner", values="TimeLost")[order].loc[[l["name"] for l in laps]]
            text = lost.map(lambda v: "best" if v < 0.0005 else f"+{v:.3f}")
            fig = go.Figure(go.Heatmap(z=lost.values, x=order, y=lost.index, text=text.values, texttemplate="%{text}",
                                       colorscale=[[0, "#1f7a4d"], [0.15, "#2A2A35"], [1, "#E10600"]],
                                       xgap=3, ygap=3, colorbar=dict(title="Lost (s)"),
                                       hovertemplate="%{y} · %{x}: %{text}s<extra></extra>"))
            fig.update_yaxes(autorange="reversed")
            fig.update_layout(title="Time lost to the quickest lap in each corner")
            chart(fig, 140 + 60 * len(laps))
            total = lost.sum(axis=1)
            st.caption("Total time lost in the corners: "
                       + " · ".join(f"{k} {v:+.3f}s" for k, v in total.items()))

            fig = go.Figure()
            for l in laps:
                d = cmp[cmp["Lap"] == l["name"]].set_index("Corner").loc[order]
                fig.add_trace(go.Bar(x=order, y=d["MinSpeed"], name=l["name"], marker_color=l["colour"]))
            fig.update_layout(barmode="group", title="Apex (minimum) speed per corner", yaxis_title="km/h",
                              legend=dict(orientation="h", y=1.08, x=1, xanchor="right"))
            chart(fig, 420)

    with t_map:
        if not has_xy:
            st.info("No position data for these laps.")
        else:
            edges, leader = minisector_leaders([l["tel"] for l in laps])
            sector = np.clip(np.searchsorted(edges, ref["tel"]["Distance"], side="right") - 1, 0, len(leader) - 1)
            owner = leader[sector]
            segments = [(owner == i, l["colour"], l["name"]) for i, l in enumerate(laps)]
            counts = ", ".join(f"{l['name']} {int((leader == i).sum())}" for i, l in enumerate(laps))
            st.caption(f"The lap split into {len(leader)} equal mini-sectors, each coloured by the quickest lap "
                       f"through it: {counts}.")
            chart(track_figure(ref["tel"], rotation, corners, segments=segments), 640)

    with t_lap:
        deltas = [(f"{l['name']} vs {ref['name']}", time_delta(ref["tel"], l["tel"]), l["colour"]) for l in laps[1:]]
        chart(telemetry_figure(trace_set, delta=deltas, corners=corners), 950)
        st.caption(f"Gap above zero means that lap is behind {ref['name']} at that point.")
