"""
charts_h2h.py — Plotly tables and figures for the H2H league page.

All functions accept pre-built dataframes from h2h_league.load_h2h_league()
and return Plotly Figures. No globals.
"""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go

from plot_utils import styled_table


def table_standings(standings: pd.DataFrame) -> go.Figure:
    return styled_table(
        standings,
        title="H2H League Standings",
    )


def table_win_streaks(streaks: pd.DataFrame, top: int = 10) -> go.Figure:
    cols = ["manager", "max_win_streak", "win_start_gw", "win_end_gw"]
    df = (streaks[cols]
          .sort_values("max_win_streak", ascending=False)
          .head(top))
    return styled_table(
        df,
        title="🔥 Longest Win Streaks",
        column_labels=["Manager", "Length", "Start GW", "End GW"],
    )


def table_loss_streaks(streaks: pd.DataFrame, top: int = 10) -> go.Figure:
    cols = ["manager", "max_loss_streak", "loss_start_gw", "loss_end_gw"]
    df = (streaks[cols]
          .sort_values("max_loss_streak", ascending=False)
          .head(top))
    return styled_table(
        df,
        title="🥶 Longest Loss Streaks",
        column_labels=["Manager", "Length", "Start GW", "End GW"],
    )


def table_tight_wins(wins: pd.DataFrame, top: int = 10, margin: tuple[int, int] = (1, 3)) -> go.Figure:
    return styled_table(
        wins.head(top),
        title=f"🎯 Tight Wins (margin {margin[0]}–{margin[1]})",
        column_labels=["Manager", "Tight Wins"],
    )


def table_tight_losses(losses: pd.DataFrame, top: int = 10, margin: tuple[int, int] = (1, 3)) -> go.Figure:
    return styled_table(
        losses.head(top),
        title=f"😤 Tight Losses (margin {margin[0]}–{margin[1]})",
        column_labels=["Manager", "Tight Losses"],
    )
