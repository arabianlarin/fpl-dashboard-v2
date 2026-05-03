"""
h2h_league.py — Build derived datasets for an H2H mini-league.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

import fpl_client as api


@dataclass
class H2HLeague:
    """All derived dataframes for an H2H league."""
    league_name: str
    standings: pd.DataFrame      # one row per manager, ranked
    matches: pd.DataFrame        # one row per (manager, gw) — long format
    streaks: pd.DataFrame        # max win/loss streaks per manager


@st.cache_data(ttl=3600)
def load_h2h_league(league_id: int) -> H2HLeague:
    league = api.get_h2h_league(league_id)
    league_name = league["league"].get("name", f"League {league_id}")
    standings = _format_standings(league["standings"])

    raw_matches = api.get_h2h_matches(league_id)
    matches = _to_long_matches(raw_matches)
    streaks = _compute_streaks(matches)

    return H2HLeague(
        league_name=league_name,
        standings=standings,
        matches=matches,
        streaks=streaks,
    )


# --------------------------------------------------------------------------- #
# Builders                                                                    #
# --------------------------------------------------------------------------- #

def _format_standings(df: pd.DataFrame) -> pd.DataFrame:
    """Compact standings table with friendly column names."""
    if df.empty:
        return df
    out = df.rename(columns={
        "player_name": "Manager",
        "entry_name": "Team",
        "rank": "Rank",
        "matches_played": "Played",
        "matches_won": "Won",
        "matches_drawn": "Drawn",
        "matches_lost": "Lost",
        "points_for": "Points For",
        "total": "Points",
    })
    cols = ["Rank", "Manager", "Team", "Played", "Won", "Drawn", "Lost", "Points For", "Points"]
    return out[[c for c in cols if c in out.columns]].sort_values("Rank").reset_index(drop=True)


def _to_long_matches(matches: pd.DataFrame) -> pd.DataFrame:
    """Convert raw H2H match rows (one row per match) to long format
    (two rows per match — one per perspective)."""
    if matches.empty:
        return pd.DataFrame(columns=[
            "gw", "manager", "manager_id", "gw_points", "opponent", "opponent_points", "result"
        ])

    # Only keep finished matches (where someone has a recorded result).
    # The FPL API stores win/draw/loss as 0/1 ints, so cast to bool explicitly.
    finished_mask = (
        matches[["entry_1_win", "entry_1_draw", "entry_1_loss",
                 "entry_2_win", "entry_2_draw", "entry_2_loss"]]
        .astype(bool)
        .any(axis=1)
    )
    done = matches[finished_mask].copy()

    side_a = pd.DataFrame({
        "gw": done["event"],
        "manager": done["entry_1_player_name"],
        "manager_id": done["entry_1_entry"],
        "gw_points": done["entry_1_points"],
        "opponent": done["entry_2_player_name"],
        "opponent_points": done["entry_2_points"],
    })
    side_b = pd.DataFrame({
        "gw": done["event"],
        "manager": done["entry_2_player_name"],
        "manager_id": done["entry_2_entry"],
        "gw_points": done["entry_2_points"],
        "opponent": done["entry_1_player_name"],
        "opponent_points": done["entry_1_points"],
    })
    long = pd.concat([side_a, side_b], ignore_index=True)
    long["result"] = long.apply(_classify_result, axis=1)
    return long.sort_values(["manager", "gw"]).reset_index(drop=True)


def _classify_result(row) -> str:
    if row["gw_points"] > row["opponent_points"]:
        return "win"
    if row["gw_points"] < row["opponent_points"]:
        return "loss"
    return "draw"


def _compute_streaks(matches: pd.DataFrame) -> pd.DataFrame:
    """For each manager, return their longest win and loss streaks with start/end GWs."""
    if matches.empty:
        return pd.DataFrame(columns=[
            "manager", "max_win_streak", "win_start_gw", "win_end_gw",
            "max_loss_streak", "loss_start_gw", "loss_end_gw"
        ])

    rows = []
    for manager, group in matches.groupby("manager", sort=False):
        g = group.sort_values("gw").reset_index(drop=True)
        # Streak ID changes whenever the result changes
        g["streak_id"] = (g["result"] != g["result"].shift()).cumsum()
        agg = (g.groupby(["result", "streak_id"])
                 .agg(length=("gw", "count"), start=("gw", "min"), end=("gw", "max"))
                 .reset_index())

        win = agg[agg["result"] == "win"].sort_values("length", ascending=False).head(1)
        loss = agg[agg["result"] == "loss"].sort_values("length", ascending=False).head(1)

        rows.append({
            "manager": manager,
            "max_win_streak": int(win["length"].iloc[0]) if not win.empty else 0,
            "win_start_gw": int(win["start"].iloc[0]) if not win.empty else None,
            "win_end_gw": int(win["end"].iloc[0]) if not win.empty else None,
            "max_loss_streak": int(loss["length"].iloc[0]) if not loss.empty else 0,
            "loss_start_gw": int(loss["start"].iloc[0]) if not loss.empty else None,
            "loss_end_gw": int(loss["end"].iloc[0]) if not loss.empty else None,
        })
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Helpers used by the H2H page                                                #
# --------------------------------------------------------------------------- #

def close_match_counts(matches: pd.DataFrame, margin: tuple[int, int] = (1, 3)) -> dict:
    """Return tight wins ('otskokers') and tight losses ('antiotskokers') per manager.

    A match is 'tight' if the winning margin is between margin[0] and margin[1] inclusive.
    """
    if matches.empty:
        return {"wins": pd.DataFrame(), "losses": pd.DataFrame()}

    diff = matches["gw_points"] - matches["opponent_points"]
    tight = matches[(diff >= margin[0]) & (diff <= margin[1])]

    wins = (tight.groupby("manager").size()
                 .reset_index(name="Tight Wins")
                 .sort_values("Tight Wins", ascending=False)
                 .reset_index(drop=True))
    losses = (matches[(diff <= -margin[0]) & (diff >= -margin[1])]
                .groupby("manager").size()
                .reset_index(name="Tight Losses")
                .sort_values("Tight Losses", ascending=False)
                .reset_index(drop=True))
    return {"wins": wins, "losses": losses}
