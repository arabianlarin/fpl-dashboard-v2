import streamlit as st

st.set_page_config(
    page_title="FPL Dashboard",
    page_icon="icon.png",
    initial_sidebar_state="expanded",
)

st.title("FPL Dashboard")

st.markdown(
    """
Welcome to the **FPL Dashboard** — a focused tool for reviewing your
Fantasy Premier League mini-leagues.

Use the sidebar to navigate:
- 🏆 **Classic League** — standings, GW winners, bench points, manager H2H
- ⚔️ **H2H League** — current table, longest win/loss streaks, tight wins & losses

Just paste your league ID and the dashboard handles the rest.

---

App developed by Rakhat Zhussupkhanov. For feedback and suggestions, reach out via
[@zhussupkhanov](https://t.me/zhussupkhanov).
"""
)
