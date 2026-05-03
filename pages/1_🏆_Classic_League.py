"""Classic League page — standings, GW winners, bench points, head-to-head."""

import streamlit as st

import charts_classic as cc
from classic_league import load_classic_league


st.set_page_config(
    page_title="Classic League · FPL Dashboard",
    page_icon="🏆",
    layout="wide",
)

st.title("🏆 Classic League")

league_id_raw = st.text_input(
    "Enter your Classic League ID",
    placeholder="e.g. 1209664",
    help="Find this in the URL when viewing your league on fantasy.premierleague.com",
)

if not league_id_raw:
    st.info("Enter your league ID above to see data.")
    st.stop()

try:
    league_id = int(league_id_raw)
except ValueError:
    st.error("League ID must be a number.")
    st.stop()

with st.spinner("Fetching league data — this can take a minute for large leagues…"):
    try:
        league = load_classic_league(league_id)
    except Exception as e:  # noqa: BLE001  — user-facing error is fine here
        st.error(f"Couldn't load league {league_id}. ({e})")
        st.stop()

if league.gw.empty:
    st.warning("This league has no GW data yet — come back after the first GW finishes.")
    st.stop()

st.caption(f"**{league.league_name}** · League ID `{league_id}`")

# ----------------------------- GW selector ------------------------------- #
gws = sorted(league.standings["event"].unique(), reverse=True)
selected_gw = st.selectbox("Gameweek", gws, index=0)

# ------------------------- Manager-of-the-week cards --------------------- #
gw_slice = league.standings[league.standings["event"] == selected_gw]
top = gw_slice.sort_values("net_points", ascending=False).head(1).iloc[0]
bot = gw_slice.sort_values("net_points", ascending=True).head(1).iloc[0]

rise = gw_slice.sort_values("rank_gain", ascending=False).head(1).iloc[0]
fall = gw_slice.sort_values("rank_gain", ascending=True).head(1).iloc[0]

c1, c2 = st.columns(2)
c1.markdown(
    f"""
    <div style='text-align:center; padding:15px; border-radius:10px; background:rgba(0,255,135,0.05); border:1px solid rgba(0,255,135,0.2)'>
      <div style='font-size:13px; color:#888'>👑 Manager of the Week</div>
      <div style='font-size:22px; font-weight:600; margin-top:6px'>{top['player_name']}</div>
      <div style='font-size:14px; color:#0f0'>{top['net_points']} pts</div>
    </div>
    """,
    unsafe_allow_html=True,
)
c2.markdown(
    f"""
    <div style='text-align:center; padding:15px; border-radius:10px; background:rgba(233,0,82,0.04); border:1px solid rgba(233,0,82,0.2)'>
      <div style='font-size:13px; color:#888'>🤡 Unskill of the Week</div>
      <div style='font-size:22px; font-weight:600; margin-top:6px'>{bot['player_name']}</div>
      <div style='font-size:14px; color:#e90052'>{bot['net_points']} pts</div>
    </div>
    """,
    unsafe_allow_html=True,
)

st.write("")

c3, c4 = st.columns(2)
c3.markdown(
    f"""
    <div style='text-align:center; padding:15px; border-radius:10px; background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.06)'>
      <div style='font-size:13px; color:#888'>↗️ Rise of the Week</div>
      <div style='font-size:20px; font-weight:600; margin-top:6px'>{rise['player_name']}</div>
      <div style='color:#0f0; font-weight:600'>+{int(rise['rank_gain'])}</div>
    </div>
    """,
    unsafe_allow_html=True,
)
c4.markdown(
    f"""
    <div style='text-align:center; padding:15px; border-radius:10px; background:rgba(255,255,255,0.02); border:1px solid rgba(255,255,255,0.06)'>
      <div style='font-size:13px; color:#888'>↘️ Downfall of the Week</div>
      <div style='font-size:20px; font-weight:600; margin-top:6px'>{fall['player_name']}</div>
      <div style='color:#e90052; font-weight:600'>{int(fall['rank_gain'])}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# ------------------------------- Tables ---------------------------------- #
st.divider()
st.plotly_chart(cc.table_standings(league.standings, selected_gw), use_container_width=True)
st.plotly_chart(cc.table_extreme_scores(league.highest_scores, highest=True), use_container_width=True)
st.plotly_chart(cc.table_extreme_scores(league.lowest_scores, highest=False), use_container_width=True)
st.plotly_chart(cc.table_gw_bench_points(league.bench), use_container_width=True)
st.plotly_chart(cc.table_total_bench_points(league.bench), use_container_width=True)

# ------------------------------- Charts ---------------------------------- #
st.plotly_chart(cc.chart_average_by_gw(league.gw), use_container_width=True)
st.plotly_chart(cc.chart_standings_by_gw(league.gw), use_container_width=True)

# ----------------------------- Manager H2H ------------------------------- #
st.divider()
st.subheader("Managers H2H Comparison")

managers = sorted(league.standings["player_name"].unique())
col_m1, col_m2 = st.columns(2)
with col_m1:
    man1 = st.selectbox("Manager 1", [""] + managers, key="m1")
with col_m2:
    man2 = st.selectbox("Manager 2", [""] + managers, key="m2")

if man1 and man2:
    if man1 == man2:
        st.info("Please choose two different managers.")
    else:
        summary = cc.table_h2h_summary(league.h2h, league.gw, man1, man2)
        if summary.empty:
            st.warning("No head-to-head data for this pair.")
        else:
            st.dataframe(summary, hide_index=True, use_container_width=True)
            st.plotly_chart(
                cc.chart_h2h(league.standings, man1, man2),
                use_container_width=True,
            )
