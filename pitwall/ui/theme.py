"""Look and feel: CSS, the Plotly chart template and HTML building blocks (cards, tables, tiles)."""
from __future__ import annotations

import html
import re

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

RED = "#E10600"
BG = "#0F0F14"
PANEL = "#1A1A22"
GRID = "#2A2A35"
MUTED = "#9A9AA8"
FONT = "Titillium Web, Segoe UI, sans-serif"

COMPOUND_COLOURS = {"SOFT": "#DA291C", "MEDIUM": "#FFD12E", "HARD": "#F0F0EC",
                    "INTERMEDIATE": "#43B02A", "WET": "#0067AD", "UNKNOWN": "#666666",
                    "TEST_UNKNOWN": "#666666"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Titillium+Web:ital,wght@0,300;0,400;0,600;0,700;0,900;1,700;1,900&display=swap');

.stApp, .stApp p, .stApp li, .stApp label, .stApp input, .stApp textarea, .stApp button,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, [data-testid="stMetricValue"], [data-testid="stMetricLabel"],
.stTabs button p { font-family: 'Titillium Web', 'Segoe UI', sans-serif !important; }

.stApp { background:
  radial-gradient(1200px 500px at 100% -10%, rgba(225,6,0,.14), transparent 60%),
  linear-gradient(180deg, #121219 0%, #0B0B10 100%); }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebar"] { background: #0B0B10; border-right: 1px solid #22222c; }
.block-container { padding-top: 2.2rem; max-width: 1400px; }
h2, h3 { text-transform: uppercase; letter-spacing: .04em; font-weight: 900 !important; }
.stTabs [data-baseweb="tab-list"] { gap: .25rem; border-bottom: 1px solid #2a2a35; }
.stTabs [data-baseweb="tab"] p { text-transform: uppercase; font-weight: 700; letter-spacing: .05em; }
[data-testid="stMetric"] { background: #1A1A22; border-left: 3px solid #E10600; padding: .6rem .9rem; border-radius: 4px; }

/* sidebar */
.pw-disclaimer { font-size:.72rem; color:#6c6c7a; line-height:1.35; }

/* page header */
.pw-header { margin: 0 0 1.2rem; position:relative; }
.pw-kicker { color:#E10600; font-weight:700; text-transform:uppercase; letter-spacing:.18em; font-size:.8rem; }
.pw-title { font-weight:900 !important; font-style:italic; text-transform:uppercase; font-size:2.6rem !important;
  line-height:1.05 !important; margin:.1rem 0 .35rem !important; padding:0 !important; color:#fff; letter-spacing:-.01em; }
.pw-sub { color:#9A9AA8; font-size:1rem; }
.pw-stripe { height:4px; width:120px; margin-top:.6rem; background: linear-gradient(90deg,#E10600 0 70%, transparent 70% 75%, #E10600 75% 85%, transparent 85%);
  transform: skewX(-25deg); }

/* driver cards */
.pw-grid { display:grid; grid-template-columns: repeat(auto-fill, minmax(220px,1fr)); gap:14px; margin:.4rem 0 1rem; }
.pw-card { position:relative; overflow:hidden; border-radius:10px; min-height:150px;
  background: linear-gradient(135deg, var(--team) -20%, #1A1A22 62%); border:1px solid rgba(255,255,255,.06);
  box-shadow: 0 6px 22px rgba(0,0,0,.35); }
.pw-card::after { content:""; position:absolute; inset:0; background:
  repeating-linear-gradient(115deg, rgba(255,255,255,.035) 0 2px, transparent 2px 9px); pointer-events:none; }
.pw-card .num { position:absolute; right:10px; top:-14px; font-weight:900; font-style:italic; font-size:6rem;
  color:rgba(255,255,255,.10); line-height:1; }
.pw-card img.head { position:absolute; right:-6px; bottom:0; height:92%; max-height:170px; object-fit:contain;
  filter: drop-shadow(0 4px 10px rgba(0,0,0,.45)); z-index:1; }
.pw-card .avatar { position:absolute; right:18px; bottom:18px; width:86px; height:86px; border-radius:50%;
  display:flex; align-items:center; justify-content:center; font-weight:900; font-size:2rem; color:#fff;
  background: rgba(0,0,0,.25); border:2px solid var(--team); z-index:1; }
.pw-card .body { position:relative; z-index:2; padding:14px 16px; max-width:62%; }
.pw-card .pos { font-weight:900; font-style:italic; font-size:1.6rem; color:#fff; line-height:1; }
.pw-card .first { font-weight:400; color:#e6e6ea; font-size:.95rem; margin-top:.35rem; line-height:1.1; }
.pw-card .last { font-weight:900; text-transform:uppercase; font-size:1.3rem; color:#fff; line-height:1.05; }
.pw-card .team { color:rgba(255,255,255,.72); font-size:.8rem; margin-top:.15rem; text-transform:uppercase; letter-spacing:.06em; }
.pw-card .stat { margin-top:.55rem; font-weight:900; font-size:1.45rem; color:#fff; line-height:1; }
.pw-card .stat small { display:block; font-weight:600; font-size:.68rem; color:rgba(255,255,255,.65);
  text-transform:uppercase; letter-spacing:.1em; margin-top:.15rem; }
.pw-card .badge { display:inline-block; margin-top:.5rem; background:#E10600; color:#fff;
  font-weight:900; font-style:italic; padding:.12rem .55rem; border-radius:3px; font-size:.8rem; letter-spacing:.04em; }
.pw-card.team-card { min-height:110px; }

/* podium */
.pw-podium { display:grid; grid-template-columns: 1fr 1.12fr 1fr; gap:14px; align-items:end; margin:.4rem 0 1.2rem; }
.pw-podium .pw-card { min-height:190px; }
.pw-podium .p1 .pw-card { min-height:235px; border:1px solid rgba(255,215,0,.45); }
.pw-podium .step { height:10px; border-radius:0 0 6px 6px; margin-top:-4px; }
.pw-podium .p1 .step { background:linear-gradient(90deg,#d4af37,#f7e27c); }
.pw-podium .p2 .step { background:linear-gradient(90deg,#9fa4ad,#e3e6ea); }
.pw-podium .p3 .step { background:linear-gradient(90deg,#a0623a,#d79a6c); }

/* stat tiles */
.pw-tiles { display:grid; grid-template-columns: repeat(auto-fit, minmax(160px,1fr)); gap:12px; margin:.3rem 0 1.1rem; }
.pw-tile { background:#1A1A22; border-radius:8px; padding:.8rem 1rem; border-top:3px solid var(--accent,#E10600); }
.pw-tile .label { color:#9A9AA8; font-size:.72rem; font-weight:700; text-transform:uppercase; letter-spacing:.12em; }
.pw-tile .value { color:#fff; font-size:1.55rem; font-weight:900; line-height:1.15; margin-top:.15rem; }
.pw-tile .sub { color:#9A9AA8; font-size:.82rem; }

/* tables */
.pw-table { width:100%; border-collapse:separate; border-spacing:0 5px; font-size:.95rem; }
.pw-table th { color:#9A9AA8; text-transform:uppercase; font-size:.7rem; letter-spacing:.12em; text-align:left;
  padding:0 .6rem .2rem; font-weight:700; }
.pw-table td { background:#1A1A22; padding:.45rem .6rem; color:#fff; vertical-align:middle; }
.pw-table tr td:first-child { border-radius:6px 0 0 6px; font-weight:900; font-style:italic; width:2.6rem; text-align:center; }
.pw-table tr td:last-child { border-radius:0 6px 6px 0; }
.pw-table .who { display:flex; align-items:center; gap:.65rem; }
.pw-table .bar { width:4px; height:28px; border-radius:2px; background:var(--team); flex:none; }
.pw-table img.mini { width:34px; height:34px; border-radius:50%; object-fit:cover; object-position:top;
  background:var(--team); flex:none; }
.pw-table .ini { width:34px; height:34px; border-radius:50%; background:var(--team); display:flex; flex:none;
  align-items:center; justify-content:center; font-weight:900; font-size:.8rem; }
.pw-table .nm b { text-transform:uppercase; font-weight:900; }
.pw-table .tm { color:#9A9AA8; font-size:.8rem; }
.pw-table .pts { font-weight:900; text-align:right; white-space:nowrap; }
.pw-table .meter { height:6px; background:#2A2A35; border-radius:3px; overflow:hidden; min-width:80px; }
.pw-table .meter span { display:block; height:100%; background:var(--team); }
.pw-table .dim { color:#9A9AA8; }

/* versus */
.pw-vs { display:flex; align-items:center; justify-content:center; height:100%; min-height:150px;
  font-weight:900; font-style:italic; font-size:3rem; color:#E10600; }

/* head to head */
.pw-h2h-head { display:grid; grid-template-columns: 1fr auto 1fr; align-items:center; margin:.2rem 0 .6rem;
  font-weight:900; font-style:italic; font-size:1.6rem; }
.pw-h2h-head b:last-child { text-align:right; }
.pw-h2h-head span { color:#9A9AA8; font-size:.8rem; font-style:normal; text-transform:uppercase; letter-spacing:.14em; }
.pw-h2h { display:flex; flex-direction:column; gap:6px; margin-bottom:1rem; }
.pw-h2h .row { display:grid; grid-template-columns: 3.5rem 1fr 11rem 1fr 3.5rem; align-items:center; gap:.6rem;
  background:#1A1A22; border-radius:6px; padding:.45rem .7rem; }
.pw-h2h .v { font-weight:900; font-size:1.15rem; color:#fff; text-align:center; }
.pw-h2h .lab { text-align:center; text-transform:uppercase; font-size:.72rem; letter-spacing:.12em; color:#9A9AA8; font-weight:700; }
.pw-h2h .bar { height:10px; background:#2A2A35; border-radius:5px; overflow:hidden; display:flex; }
.pw-h2h .bar.l { justify-content:flex-end; }
.pw-h2h .bar span { display:block; height:100%; border-radius:5px; }

/* next race */
.pw-next { border-radius:10px; padding:1rem 1.2rem; min-height:190px;
  background: linear-gradient(135deg, rgba(225,6,0,.85), #3b0200 70%); position:relative; overflow:hidden; }
.pw-next::after { content:""; position:absolute; right:-30px; top:0; bottom:0; width:160px;
  background: repeating-conic-gradient(#fff 0 25%, #000 0 50%) 0 0/24px 24px; opacity:.13; transform:skewX(-15deg); }
.pw-next .k { text-transform:uppercase; letter-spacing:.16em; font-size:.75rem; font-weight:700; color:#ffd7d5; }
.pw-next .n { font-weight:900; font-style:italic; text-transform:uppercase; font-size:1.7rem; color:#fff; line-height:1.05; margin:.2rem 0; }
.pw-next .l { color:#ffe9e8; }
.pw-next .cd { display:flex; gap:.9rem; margin-top:.8rem; }
.pw-next .cd div { text-align:center; }
.pw-next .cd b { display:block; font-size:1.9rem; font-weight:900; color:#fff; line-height:1; }
.pw-next .cd span { font-size:.68rem; text-transform:uppercase; letter-spacing:.12em; color:#ffd7d5; }
</style>
"""


def apply() -> None:
    """Inject the CSS and make the Plotly template the default. Call once per run."""
    st.html(CSS)
    _register_template()


def _register_template() -> None:
    if "pitwall" in pio.templates:
        return
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color="#E8E8EE", size=13),
        title=dict(font=dict(size=16, color="#fff"), x=0, xanchor="left"),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID, tickcolor=GRID, automargin=True),
        yaxis=dict(gridcolor=GRID, zerolinecolor="#3a3a48", linecolor=GRID, tickcolor=GRID, automargin=True),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=12)),
        hoverlabel=dict(bgcolor="#1A1A22", bordercolor=RED, font=dict(family=FONT, color="#fff")),
        colorway=[RED, "#00D7B6", "#F47600", "#4781D7", "#ED1131", "#229971", "#00A1E8", "#9C9FA2"],
        margin=dict(l=10, r=10, t=40, b=10),
    )
    pio.templates["pitwall"] = t
    pio.templates.default = "pitwall"


def chart(fig: go.Figure, height: int | None = None, key: str | None = None) -> None:
    """Render a Plotly figure with our template (Streamlit's own chart theme would override it)."""
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(fig, theme=None, width="stretch", key=key, config={"displayModeBar": False})


# ------------------------------------------------------------------ html blocks

def esc(x) -> str:
    return html.escape("" if x is None else str(x))


def safe_colour(c: str | None, fallback: str = "#888888") -> str:
    c = str(c or "")
    return c if re.fullmatch(r"#[0-9A-Fa-f]{6}", c) else fallback


def safe_url(u: str | None) -> str:
    u = str(u or "")
    return esc(u) if u.startswith("https://") else ""


def header(title: str, kicker: str = "", sub: str = "") -> None:
    st.html(f'<div class="pw-header"><div class="pw-kicker">{esc(kicker)}</div>'
            f'<h1 class="pw-title">{esc(title)}</h1>'
            + (f'<div class="pw-sub">{esc(sub)}</div>' if sub else "")
            + '<div class="pw-stripe"></div></div>')


def tiles(items: list[tuple[str, str, str] | tuple[str, str, str, str]]) -> None:
    """Stat tiles: (label, value, sub[, accent colour])."""
    out = []
    for it in items:
        label, value, sub = it[:3]
        accent = safe_colour(it[3]) if len(it) > 3 else "#E10600"
        out.append(f'<div class="pw-tile" style="--accent:{accent}"><div class="label">{esc(label)}</div>'
                   f'<div class="value">{esc(value)}</div><div class="sub">{esc(sub)}</div></div>')
    st.html('<div class="pw-tiles">' + "".join(out) + "</div>")


def initials(first: str, last: str) -> str:
    return (str(first)[:1] + str(last)[:1]).upper() or "?"


def driver_card(p: dict, *, pos: str = "", stat: str = "", stat_label: str = "", badge: str = "") -> str:
    """A driver card. `p` is a person record from pitwall.ui.store.people()."""
    colour = safe_colour(p.get("colour"))
    url = safe_url(p.get("headshot"))
    face = (f'<img class="head" src="{url}" alt="">' if url
            else f'<div class="avatar">{esc(initials(p.get("first", ""), p.get("last", "")))}</div>')
    return (f'<div class="pw-card" style="--team:{colour}">'
            f'<div class="num">{esc(p.get("number", ""))}</div>{face}<div class="body">'
            + (f'<div class="pos">{esc(pos)}</div>' if pos else "")
            + f'<div class="first">{esc(p.get("first", ""))}</div><div class="last">{esc(p.get("last", ""))}</div>'
            f'<div class="team">{esc(p.get("team", ""))}</div>'
            + (f'<div class="stat">{esc(stat)}<small>{esc(stat_label)}</small></div>' if stat else "")
            + (f'<div class="badge">{esc(badge)}</div>' if badge else "")
            + "</div></div>")


def team_card(name: str, colour: str, *, stat: str = "", stat_label: str = "", pos: str = "") -> str:
    colour = safe_colour(colour)
    return (f'<div class="pw-card team-card" style="--team:{colour}"><div class="body" style="max-width:100%">'
            + (f'<div class="pos">{esc(pos)}</div>' if pos else "")
            + f'<div class="last" style="margin-top:.3rem">{esc(name)}</div><div class="team">Constructor</div>'
            + (f'<div class="stat">{esc(stat)}<small>{esc(stat_label)}</small></div>' if stat else "")
            + "</div></div>")


def card_grid(cards: list[str]) -> None:
    st.html('<div class="pw-grid">' + "".join(cards) + "</div>")


def podium(cards: list[str]) -> None:
    """Three cards in finishing order (P1, P2, P3); shown P2 | P1 | P3."""
    cards = (cards + ["", "", ""])[:3]
    slot = lambda c, cls: f'<div class="{cls}">{c}<div class="step"></div></div>' if c else "<div></div>"
    st.html('<div class="pw-podium">' + slot(cards[1], "p2") + slot(cards[0], "p1")
            + slot(cards[2], "p3") + "</div>")


def who_cell(p: dict) -> str:
    colour = safe_colour(p.get("colour"))
    url = safe_url(p.get("headshot"))
    face = (f'<img class="mini" src="{url}" alt="">' if url
            else f'<div class="ini">{esc(initials(p.get("first", ""), p.get("last", "")))}</div>')
    return (f'<div class="who" style="--team:{colour}"><div class="bar"></div>{face}'
            f'<div class="nm">{esc(p.get("first", ""))} <b>{esc(p.get("last", ""))}</b>'
            f'<div class="tm">{esc(p.get("team", ""))}</div></div></div>')


def table(headers: list[str], rows: list[list[str]]) -> None:
    """An HTML table. Cell strings are inserted as-is: escape user text with esc()."""
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    st.html(f'<table class="pw-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')


def meter(value: float, maximum: float, colour: str) -> str:
    pct = 0 if not maximum else max(0.0, min(100.0, 100 * value / maximum))
    return f'<div class="meter" style="--team:{safe_colour(colour)}"><span style="width:{pct:.1f}%"></span></div>'
