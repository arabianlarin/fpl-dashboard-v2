"""H2H League page — standings, win/loss streaks, tight wins & losses."""

import streamlit as st

import charts_h2h as ch
from h2h_league import close_match_counts, load_h2h_league


st.set_page_config(
    page_title="H2H League · FPL Dashboard",
    page_icon="⚔️",
    layout="wide",
)

st.title("⚔️ H2H League")

league_id_raw = st.text_input(
    "Enter your H2H League ID",
    placeholder="e.g. 1209828",
    help="Find this in the URL when viewing your H2H league on fantasy.premierleague.com",
)

if not league_id_raw:
    st.info("Enter your league ID above to see data.")
    st.stop()

try:
    league_id = int(league_id_raw)
except ValueError:
    st.error("League ID must be a number.")
    st.stop()

with st.spinner("Fetching H2H data…"):
    try:
        league = load_h2h_league(league_id)
    except Exception as e:  # noqa: BLE001
        st.error(f"Couldn't load league {league_id}. ({e})")
        st.stop()

if league.standings.empty:
    st.warning("This league has no standings yet.")
    st.stop()

st.caption(f"**{league.league_name}** · League ID `{league_id}`")

# Standings
st.plotly_chart(ch.table_standings(league.standings), use_container_width=True)

# Streaks side by side
col1, col2 = st.columns(2)
with col1:
    st.plotly_chart(ch.table_win_streaks(league.streaks), use_container_width=True)
with col2:
    st.plotly_chart(ch.table_loss_streaks(league.streaks), use_container_width=True)

# Tight matches side by side
margin = (1, 3)
counts = close_match_counts(league.matches, margin=margin)

col3, col4 = st.columns(2)
with col3:
    if counts["wins"].empty:
        st.info("No tight wins yet.")
    else:
        st.plotly_chart(ch.table_tight_wins(counts["wins"], margin=margin), use_container_width=True)
with col4:
    if counts["losses"].empty:
        st.info("No tight losses yet.")
    else:
        st.plotly_chart(ch.table_tight_losses(counts["losses"], margin=margin), use_container_width=True)
