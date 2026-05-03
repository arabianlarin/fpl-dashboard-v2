"""
fpl_client.py — Thin, focused client for the public FPL API.

Only includes endpoints needed for league-level analytics. No player/team
catalog, no FBref data, no element-summary scraping.
"""

from __future__ import annotations

import time
from typing import Iterator

import pandas as pd
import requests
import streamlit as st

BASE_URL = "https://fantasy.premierleague.com/api"
DEFAULT_TIMEOUT = 15
RETRY_DELAYS = (1, 3, 7)  # seconds between retries
POLITE_DELAY = 0.15       # between paginated calls


@st.cache_resource
def _session() -> requests.Session:
    """One shared session per Streamlit process — keeps connection pool alive."""
    s = requests.Session()
    s.headers.update({
        "User-Agent": "fpl-dashboard/1.0 (+https://github.com/arabianlarin/fpl-dashboard)",
        "Accept": "application/json",
    })
    return s


def _get_json(url: str, params: dict | None = None) -> dict:
    """GET with retries and rate-limit awareness."""
    last_exc: Exception | None = None
    for delay in (0, *RETRY_DELAYS):
        if delay:
            time.sleep(delay)
        try:
            r = _session().get(url, params=params, timeout=DEFAULT_TIMEOUT)
            if r.status_code == 429:
                # Honor Retry-After if present
                wait = int(r.headers.get("Retry-After", "5"))
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            last_exc = e
    raise RuntimeError(f"Failed to fetch {url}") from last_exc


# --------------------------------------------------------------------------- #
# Bootstrap (only the small bits we need: events, for league-average overlay) #
# --------------------------------------------------------------------------- #

@st.cache_data(ttl=3600)
def get_event_averages() -> pd.DataFrame:
    """Return [gameweek, average_points] for finished GWs only."""
    data = _get_json(f"{BASE_URL}/bootstrap-static/")
    rows = [
        {"gameweek": e["id"], "name": "Average", "average_points": e["average_entry_score"]}
        for e in data["events"]
        if e["finished"]
    ]
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Classic league                                                              #
# --------------------------------------------------------------------------- #

def _paginate_standings(url: str, page_param: str = "page_standings") -> Iterator[dict]:
    page = 1
    while True:
        data = _get_json(url, params={page_param: page})
        results = data.get("standings", {}).get("results", []) or []
        for row in results:
            yield row
        if not data.get("standings", {}).get("has_next"):
            break
        page += 1
        time.sleep(POLITE_DELAY)


@st.cache_data(ttl=3600)
def get_classic_league(league_id: int) -> dict:
    """Fetch league name + full standings (paginated)."""
    url = f"{BASE_URL}/leagues-classic/{league_id}/standings/"
    # First page also gives us league metadata
    first = _get_json(url, params={"page_standings": 1})
    rows = list(first.get("standings", {}).get("results", []) or [])
    if first.get("standings", {}).get("has_next"):
        page = 2
        while True:
            data = _get_json(url, params={"page_standings": page})
            results = data.get("standings", {}).get("results", []) or []
            rows.extend(results)
            if not data.get("standings", {}).get("has_next"):
                break
            page += 1
            time.sleep(POLITE_DELAY)
    return {
        "league": first.get("league", {}),
        "standings": pd.DataFrame(rows),
    }


@st.cache_data(ttl=3600)
def get_manager_history(team_id: int) -> pd.DataFrame:
    """GW-by-GW history for one manager (current season only)."""
    data = _get_json(f"{BASE_URL}/entry/{team_id}/history/")
    df = pd.DataFrame(data.get("current", []))
    df["team_id"] = team_id
    return df


@st.cache_data(ttl=3600)
def get_manager_info(team_id: int) -> pd.DataFrame:
    """One-row frame with manager + team metadata."""
    data = _get_json(f"{BASE_URL}/entry/{team_id}/")
    return pd.DataFrame([{
        "team_id": team_id,
        "team_name": data["name"],
        "player_first_name": data["player_first_name"],
        "player_last_name": data["player_last_name"],
        "overall_points": data["summary_overall_points"],
        "overall_rank": data["summary_overall_rank"],
        "team_value": data["last_deadline_value"] / 10,
        "bank": data["last_deadline_bank"] / 10,
    }])


@st.cache_data(ttl=3600)
def get_manager_chips(team_id: int) -> pd.DataFrame:
    """One row per chip used (wildcard, freehit, 3xc, bboost)."""
    data = _get_json(f"{BASE_URL}/entry/{team_id}/history/")
    chips = data.get("chips", []) or []
    if not chips:
        return pd.DataFrame(columns=["team_id", "gameweek", "chip"])
    df = pd.DataFrame(chips)
    df = df.rename(columns={"event": "gameweek", "name": "chip"})
    df["team_id"] = team_id
    return df[["team_id", "gameweek", "chip"]]


@st.cache_data(ttl=3600)
def get_league_history(league_id: int) -> pd.DataFrame:
    """Concatenated GW history for every manager in the league."""
    league = get_classic_league(league_id)
    frames = [get_manager_history(eid) for eid in league["standings"]["entry"].tolist()]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


@st.cache_data(ttl=3600)
def get_league_info(league_id: int) -> pd.DataFrame:
    league = get_classic_league(league_id)
    frames = [get_manager_info(eid) for eid in league["standings"]["entry"].tolist()]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


@st.cache_data(ttl=3600)
def get_league_chips(league_id: int) -> pd.DataFrame:
    """All chips played in the league. Pulled from /history/, not /event/N/picks/.

    This is far cheaper than the old approach (1 request per manager, not 38).
    """
    league = get_classic_league(league_id)
    frames = [get_manager_chips(eid) for eid in league["standings"]["entry"].tolist()]
    if not frames:
        return pd.DataFrame(columns=["team_id", "gameweek", "chip"])
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------- #
# H2H league                                                                  #
# --------------------------------------------------------------------------- #

@st.cache_data(ttl=3600)
def get_h2h_league(league_id: int) -> dict:
    """Fetch H2H league name + paginated standings as a dataframe."""
    url = f"{BASE_URL}/leagues-h2h/{league_id}/standings/"
    first = _get_json(url, params={"page_standings": 1})
    rows = list(first.get("standings", {}).get("results", []) or [])
    if first.get("standings", {}).get("has_next"):
        page = 2
        while True:
            data = _get_json(url, params={"page_standings": page})
            results = data.get("standings", {}).get("results", []) or []
            rows.extend(results)
            if not data.get("standings", {}).get("has_next"):
                break
            page += 1
            time.sleep(POLITE_DELAY)
    return {
        "league": first.get("league", {}),
        "standings": pd.DataFrame(rows),
    }


@st.cache_data(ttl=3600)
def get_h2h_matches(league_id: int) -> pd.DataFrame:
    """Return all H2H matches across all pages, as a flat dataframe."""
    url = f"{BASE_URL}/leagues-h2h-matches/league/{league_id}/"
    rows: list[dict] = []
    page = 1
    while True:
        data = _get_json(url, params={"page": page})
        rows.extend(data.get("results", []) or [])
        if not data.get("has_next"):
            break
        page += 1
        time.sleep(POLITE_DELAY)
    return pd.DataFrame(rows)
