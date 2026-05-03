# FPL Dashboard

A focused Streamlit dashboard for reviewing your Fantasy Premier League
mini-leagues. Built around the public FPL API.

Two pages, both interactive:

- **🏆 Classic League** — standings per GW with rank-change indicators, top
  / bottom GW scores, bench points (single-GW and total), league-vs-global
  average chart, rank-trajectory chart, and a manager-vs-manager comparison.
- **⚔️ H2H League** — current table, longest win and loss streaks per
  manager, and "tight" wins/losses (matches decided by 1–3 points).

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then enter your league ID in the page (find it in the URL on
`fantasy.premierleague.com`).

## Project layout

```
app.py                  — landing page
pages/
  1_🏆_Classic_League.py
  2_⚔️_H2H_League.py
fpl_client.py           — thin wrapper over the FPL public API (with retry/backoff)
classic_league.py       — derived dataframes for the classic league page
h2h_league.py           — derived dataframes for the H2H league page
charts_classic.py       — Plotly tables/charts for the classic page
charts_h2h.py           — Plotly tables/charts for the H2H page
plot_utils.py           — shared Plotly helpers
.streamlit/config.toml  — dark theme
icon.png                — page icon
```

## Caching

Every API call is cached for 1 hour via `@st.cache_data(ttl=3600)`. Re-running
the same league ID within an hour will not hit the FPL API again.

For very large leagues (hundreds of managers) the first load will be slow
because we fetch one history endpoint per manager. The data layer is fully
cacheable, so subsequent loads are near-instant.

## Notes on the FPL API

- All endpoints used are public — no FPL login required.
- Pagination is handled for both `/leagues-classic/.../standings/` and
  `/leagues-h2h-matches/league/.../`.
- We deliberately avoid the per-GW picks endpoint (`/entry/{id}/event/{gw}/picks/`),
  because it costs N × 38 requests per league. Chip usage is read from the
  cheaper `/entry/{id}/history/` endpoint instead.
