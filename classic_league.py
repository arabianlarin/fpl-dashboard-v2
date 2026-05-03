"""
classic_league.py — Build derived datasets for a classic mini-league.

Pure data layer: takes a league_id, returns clean dataframes ready for charts.
"""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import pandas as pd
import streamlit as st

import fpl_client as api


CHIP_LABELS = {
    "wildcard": "Wildcard",
    "freehit": "Free Hit",
    "3xc": "Triple Captain",
    "bboost": "Bench Boost",
}


@dataclass
class ClassicLeague:
    """All derived dataframes for a classic league, in one bundle."""
    league_name: str
    gw: pd.DataFrame
    standings: pd.DataFrame
    highest_scores: pd.DataFrame
    lowest_scores: pd.DataFrame
    bench: pd.DataFrame
    h2h: pd.DataFrame


@st.cache_data(ttl=3600)
def load_classic_league(league_id: int) -> ClassicLeague:
    """Fetch + transform everything needed to render the classic league page."""
    league = api.get_classic_league(league_id)
    league_name = league["league"].get("name", f"League {league_id}")

    df_history = api.get_league_history(league_id)
    df_info = api.get_league_info(league_id)
    df_chips = api.get_league_chips(league_id)
    df_avg = api.get_event_averages()

    if df_history.empty:
        empty = pd.DataFrame()
        return ClassicLeague(league_name, empty, empty, empty, empty, empty, empty)

    gw = _build_gw_frame(df_history, df_info, df_chips, df_avg)
    return ClassicLeague(
        league_name=league_name,
        gw=gw,
        standings=_build_standings(gw),
        highest_scores=_build_extreme_scores(gw, highest=True),
        lowest_scores=_build_extreme_scores(gw, highest=False),
        bench=_build_bench(gw),
        h2h=_build_h2h(gw),
    )


# --------------------------------------------------------------------------- #
# Internal builders                                                           #
# --------------------------------------------------------------------------- #

def _build_gw_frame(
    df_history: pd.DataFrame,
    df_info: pd.DataFrame,
    df_chips: pd.DataFrame,
    df_avg: pd.DataFrame,
) -> pd.DataFrame:
    """One row per (manager × GW) plus an 'Average' row per GW."""
    return duckdb.query("""
        SELECT
            event,
            CONCAT(mi.player_first_name, ' ', mi.player_last_name) AS player_name,
            mi.team_name,
            gh.points,
            gh.points - gh.event_transfers_cost AS net_points,
            gh.total_points,
            ROW_NUMBER() OVER (PARTITION BY gh.event ORDER BY gh.total_points DESC) AS league_rank,
            gh.overall_rank,
            gh.percentile_rank,
            gh.event_transfers,
            gh.event_transfers_cost,
            gh.points_on_bench,
            cu.chip
        FROM df_history gh
        LEFT JOIN df_info mi ON gh.team_id = mi.team_id
        LEFT JOIN df_chips cu ON gh.team_id = cu.team_id AND gh.event = cu.gameweek

        UNION ALL

        SELECT
            gameweek AS event,
            'Average' AS player_name,
            'Average' AS team_name,
            average_points AS points,
            average_points AS net_points,
            NULL::INTEGER AS total_points,
            NULL::BIGINT AS league_rank,
            NULL::INTEGER AS overall_rank,
            NULL::DOUBLE AS percentile_rank,
            0 AS event_transfers,
            0 AS event_transfers_cost,
            0 AS points_on_bench,
            NULL AS chip
        FROM df_avg
    """).to_df()


def _label_chip(col: str) -> str:
    """SQL CASE expression for translating chip codes to human labels."""
    cases = " ".join(f"WHEN {col} = '{k}' THEN '{v}'" for k, v in CHIP_LABELS.items())
    return f"COALESCE(CASE {cases} ELSE {col} END, 'None')"


def _build_extreme_scores(gw: pd.DataFrame, *, highest: bool) -> pd.DataFrame:
    agg = "MAX" if highest else "MIN"
    return duckdb.query(f"""
        SELECT event, player_name, team_name, net_points, {_label_chip("chip")} AS chip
        FROM (
            SELECT *,
                {agg}(net_points) OVER (PARTITION BY event) AS extreme
            FROM gw
            WHERE player_name != 'Average'
        )
        WHERE net_points = extreme
        ORDER BY event ASC
    """).to_df()


def _build_standings(gw: pd.DataFrame) -> pd.DataFrame:
    """Standings per GW with a rank-change indicator and labelled chip."""
    return duckdb.query(f"""
        WITH ranked AS (
            SELECT
                event, player_name, team_name, net_points, total_points, league_rank,
                LAG(league_rank) OVER (PARTITION BY player_name ORDER BY event) AS prev_league_rank,
                overall_rank,
                chip
            FROM gw
            WHERE player_name != 'Average'
        )
        SELECT
            event, player_name, team_name, net_points, total_points,
            CASE
                WHEN league_rank = 1 AND league_rank < prev_league_rank THEN '🥇 ⬆️'
                WHEN league_rank = 1 AND league_rank = prev_league_rank THEN '🥇 ↔️'
                WHEN league_rank = 2 AND league_rank < prev_league_rank THEN '🥈 ⬆️'
                WHEN league_rank = 2 AND league_rank = prev_league_rank THEN '🥈 ↔️'
                WHEN league_rank = 2 AND league_rank > prev_league_rank THEN '🥈 ⬇️'
                WHEN league_rank = 3 AND league_rank < prev_league_rank THEN '🥉 ⬆️'
                WHEN league_rank = 3 AND league_rank = prev_league_rank THEN '🥉 ↔️'
                WHEN league_rank = 3 AND league_rank > prev_league_rank THEN '🥉 ⬇️'
                WHEN league_rank < prev_league_rank THEN CONCAT(CAST(league_rank AS VARCHAR), ' ⬆️')
                WHEN league_rank > prev_league_rank THEN CONCAT(CAST(league_rank AS VARCHAR), ' ⬇️')
                ELSE CONCAT(CAST(league_rank AS VARCHAR), ' ↔️')
            END AS league_rank_dyn,
            league_rank,
            COALESCE(prev_league_rank - league_rank, 0) AS rank_gain,
            COALESCE(CAST(prev_league_rank AS VARCHAR), 'N/A') AS prev_league_rank,
            overall_rank,
            {_label_chip("chip")} AS chip
        FROM ranked
        ORDER BY event, league_rank
    """).to_df()


def _build_bench(gw: pd.DataFrame) -> pd.DataFrame:
    return duckdb.query("""
        SELECT event, player_name, points_on_bench
        FROM gw
        WHERE player_name != 'Average'
        ORDER BY points_on_bench DESC
    """).to_df()


def _build_h2h(gw: pd.DataFrame) -> pd.DataFrame:
    return duckdb.query("""
        SELECT
            gw1.event AS gw,
            gw1.player_name AS man1, gw1.net_points AS points1, gw1.overall_rank AS or1,
            gw2.player_name AS man2, gw2.net_points AS points2, gw2.overall_rank AS or2
        FROM gw gw1
        LEFT JOIN gw gw2 ON gw1.event = gw2.event
    """).to_df()
