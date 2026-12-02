"""F1 pit-wall: season stats, race hub, driver comparison and fantasy optimiser.

    streamlit run app.py
"""
from pathlib import Path

import pandas as pd
import streamlit as st

from pitwall import data
from pitwall.ui import compare_page, fantasy_page, race_page, season_page, store, theme, track_page

st.set_page_config(page_title="Pit Wall", page_icon=":material/sports_motorsports:", layout="wide")
theme.apply()
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")


def default_year() -> int:
    """This season, or last season if no race has run yet this year."""
    now = pd.Timestamp.now().year
    try:
        return now if len(store.completed_events(now)) else now - 1
    except Exception:
        return now - 1


with st.sidebar:
    years = list(range(pd.Timestamp.now().year, 2017, -1))
    if "year" not in st.session_state:
        st.session_state["year"] = default_year()
    st.selectbox("Season", years, key="year")

nav = st.navigation({
    "Championship": [
        st.Page(season_page.page, title="Season", icon=":material/emoji_events:", url_path="season", default=True),
        st.Page(race_page.page, title="Race hub", icon=":material/sports_score:", url_path="race"),
    ],
    "Analysis": [
        st.Page(compare_page.page, title="Head to head", icon=":material/compare_arrows:", url_path="compare"),
        st.Page(track_page.page, title="Track lab", icon=":material/route:", url_path="track"),
    ],
    "Fantasy": [
        st.Page(fantasy_page.page, title="Team optimiser", icon=":material/groups:", url_path="fantasy"),
    ],
})


def signin_status() -> None:
    """Show whether FastF1 can download new sessions (needs a signed-in F1 account)."""
    exp = data.f1_signin_expiry()
    auto = data.auto_signin_configured()
    if exp is not None and exp > pd.Timestamp.now():
        st.caption(f":material/check_circle: F1 sign-in valid until {exp:%a %d %b %H:%M}"
                   + (", renews automatically" if auto else ""))
    elif auto:
        st.caption(":material/check_circle: F1 login saved in .env: signs in automatically on the next download")
    else:
        st.caption(":material/lock: F1 sign-in needed to download new races and telemetry. Add your login to "
                   "`.env`, or run `python -m pitwall.login`. Downloaded races and the Season page still work.")

with st.sidebar:
    signin_status()
    st.html('<div class="pw-disclaimer">Unofficial fan project, not associated with Formula 1. '
            'Data from FastF1 and the Jolpica API. F1 and FORMULA 1 are trademarks of Formula One Licensing B.V.</div>')

nav.run()
