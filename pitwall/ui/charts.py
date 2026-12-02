"""Track maps and telemetry charts shared by the Head to head and Track lab pages."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

TRACK_BG = "#2E2E3A"


def rotate(x, y, degrees: float):
    a = np.deg2rad(degrees)
    x, y = np.asarray(x, float), np.asarray(y, float)
    return x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a)


def circuit(session) -> tuple[pd.DataFrame | None, float]:
    """FastF1 corner markers (Number, Letter, X, Y, Angle, Distance) and map rotation, if available."""
    try:
        ci = session.get_circuit_info()
        return ci.corners, float(ci.rotation)
    except Exception:
        return None, 0.0


def track_figure(ref: pd.DataFrame, rotation: float = 0.0, corners: pd.DataFrame | None = None,
                 segments: list[tuple[np.ndarray, str, str]] | None = None,
                 highlight: tuple[float, float] | None = None, label_size: int = 11) -> go.Figure:
    """Track outline from a lap's X/Y. `segments` = (boolean mask over ref rows, colour, legend name)
    drawn on top; `highlight` = (start, end) distance shown in red."""
    x, y = rotate(ref["X"], ref["Y"], rotation)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color="#000", width=18),
                             hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color=TRACK_BG if segments else "#55556a", width=10),
                             hoverinfo="skip", showlegend=False))
    shown = set()
    for mask, colour, name in segments or []:
        # break the line wherever the mask is off, so segments don't join across gaps
        mask = np.asarray(mask, bool)
        mask = mask | np.roll(mask, 1)  # run each segment one point on, so neighbours join up
        xs, ys = np.where(mask, x, np.nan), np.where(mask, y, np.nan)
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=colour, width=9), name=name,
                                 showlegend=name not in shown, connectgaps=False, hoverinfo="skip"))
        shown.add(name)
    if highlight:
        m = (ref["Distance"] >= highlight[0]) & (ref["Distance"] <= highlight[1])
        fig.add_trace(go.Scatter(x=x[m], y=y[m], mode="lines", line=dict(color="#E10600", width=12),
                                 hoverinfo="skip", showlegend=False))
    if corners is not None and len(corners):
        ang = np.deg2rad(corners["Angle"].to_numpy(float))
        ox, oy = 650 * np.cos(ang), 650 * np.sin(ang)  # push labels off the racing line
        cx, cy = rotate(corners["X"] + ox, corners["Y"] + oy, rotation)
        text = [f"{int(n)}{l if isinstance(l, str) else ''}" for n, l in zip(corners["Number"], corners["Letter"])]
        fig.add_trace(go.Scatter(x=cx, y=cy, mode="markers+text", text=text, showlegend=False,
                                 marker=dict(size=label_size + 11, color="#1A1A22", line=dict(color="#9A9AA8", width=1)),
                                 textfont=dict(size=label_size, color="#fff"), hoverinfo="skip"))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1)
    fig.update_layout(legend=dict(orientation="h", y=1.04, font=dict(size=14)), margin=dict(l=0, r=0, t=30, b=0))
    return fig


def add_corner_markers(fig: go.Figure, corners: pd.DataFrame | None, start: float | None = None,
                       end: float | None = None) -> None:
    """Dotted vertical lines and T-numbers at each corner on a distance-based chart."""
    if corners is None or not len(corners):
        return
    for c in corners.itertuples():
        d = float(c.Distance)
        if (start is not None and d < start) or (end is not None and d > end):
            continue
        fig.add_vline(x=d, line=dict(color="rgba(255,255,255,.18)", width=1, dash="dot"))
        letter = c.Letter if isinstance(c.Letter, str) else ""
        fig.add_annotation(x=d, y=1.0, yref="paper", yanchor="bottom", showarrow=False,
                           text=f"T{int(c.Number)}{letter}", font=dict(size=10, color="#9A9AA8"))


def telemetry_figure(laps: list[tuple[str, pd.DataFrame, str]], start: float | None = None,
                     end: float | None = None, delta: pd.DataFrame | list | None = None,
                     corners: pd.DataFrame | None = None, apex: float | None = None) -> go.Figure:
    """Stacked speed / throttle / brake / gear traces for each (name, telemetry, colour),
    optionally limited to a distance window and topped with time-delta traces."""
    channels = [("Speed (km/h)", "Speed"), ("Throttle %", "Throttle"), ("Brake", "Brake"), ("Gear", "nGear")]
    heights = [0.42, 0.22, 0.12, 0.24]
    if delta is not None:
        channels = [("Gap (s)", None)] + channels
        heights = [0.18] + [h * 0.82 for h in heights]
    fig = make_subplots(rows=len(channels), cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=heights)
    row = 1
    if delta is not None:
        for name, d, colour in delta:
            fig.add_trace(go.Scatter(x=d["Distance"], y=d["Delta"], name=name, line=dict(color=colour, width=2),
                                     showlegend=False, hovertemplate=f"{name}: %{{y:+.3f}}s<extra></extra>"),
                          row=1, col=1)
        fig.add_hline(y=0, line=dict(color="rgba(255,255,255,.4)", width=1), row=1, col=1)
        row = 2
    for r, (_, col) in enumerate(channels[row - 1:], start=row):
        for name, tel, colour in laps:
            t = tel
            if start is not None:
                t = t[(t["Distance"] >= start) & (t["Distance"] <= end)]
            if col in t:
                fig.add_trace(go.Scatter(x=t["Distance"], y=t[col], name=name, legendgroup=name,
                                         showlegend=r == row, line=dict(color=colour, width=2)), row=r, col=1)
    for r, (label, _) in enumerate(channels, start=1):
        fig.update_yaxes(title_text=label, row=r, col=1)
    fig.update_xaxes(title_text="Distance (m)", row=len(channels), col=1)
    if start is not None:
        fig.update_xaxes(range=[start, end])
    if apex is not None:
        fig.add_vline(x=apex, line=dict(color="#E10600", width=1.5, dash="dash"))
    add_corner_markers(fig, corners, start, end)
    fig.update_layout(hovermode="x unified", legend=dict(orientation="h", y=1.06))
    return fig
