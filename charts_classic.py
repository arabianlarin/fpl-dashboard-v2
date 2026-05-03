"""
charts_classic.py — Plotly charts/tables for the classic league page.

All functions take pre-built dataframes (from classic_league.load_classic_league)
and return Plotly Figures. No globals, no implicit dependencies on call order.
"""

from __future__ import annotations

import duckdb
import pandas as pd
import plotly.colors as pc
import plotly.express as px
import plotly.graph_objects as go

from plot_utils import styled_table


# --------------------------------------------------------------------------- #
# Tables                                                                      #
# --------------------------------------------------------------------------- #

def table_standings(standings: pd.DataFrame, gw: int) -> go.Figure:
    snapshot = (standings[standings["event"] == gw]
                .loc[:, ["event", "player_name", "net_points", "total_points",
                         "league_rank_dyn", "prev_league_rank", "overall_rank", "chip"]]
                .sort_values("league_rank_dyn"))
    snapshot["overall_rank"] = snapshot["overall_rank"].apply(
        lambda x: f"{int(x):,}".replace(",", " ") if pd.notna(x) else "—"
    )
    return styled_table(
        snapshot,
        title=f"⚽️ League Standings · GW{gw}",
        columnwidth=[10, 80, 20, 50, 50, 50, 50, 50],
        column_labels=["GW", "Manager", "Points", "Total Points", "League Rank",
                       "Prev. Rank", "Overall Rank", "Chip"],
    )


def table_extreme_scores(scores: pd.DataFrame, *, highest: bool) -> go.Figure:
    title = "🔝 Highest Points Each GW" if highest else "👎🏻 Lowest Points Each GW"
    cols = scores[["event", "player_name", "net_points", "chip"]]
    return styled_table(
        cols,
        title=title,
        columnwidth=[10, 80, 20, 50],
        column_labels=["GW", "Manager", "Points", "Chip"],
    )


def table_gw_bench_points(bench: pd.DataFrame, top: int = 10) -> go.Figure:
    return styled_table(
        bench.head(top),
        title="🪑 Most Bench Points (Single GW)",
        columnwidth=[10, 40, 20],
        column_labels=["GW", "Manager", "Bench Points"],
        height=top * 25 + 60,
    )


def table_total_bench_points(bench: pd.DataFrame, top: int = 10) -> go.Figure:
    summary = (bench.groupby("player_name", as_index=False)
                    .agg(total=("points_on_bench", "sum"),
                         avg=("points_on_bench", "mean"))
                    .sort_values("total", ascending=False)
                    .head(top))
    summary["avg"] = summary["avg"].round(2)
    return styled_table(
        summary,
        title="🪑 Most Bench Points (Total)",
        columnwidth=[30, 25, 25],
        column_labels=["Manager", "Total Bench Points", "Avg / GW"],
        height=top * 25 + 60,
    )


# --------------------------------------------------------------------------- #
# Line charts                                                                 #
# --------------------------------------------------------------------------- #

def chart_points_by_gw(gw: pd.DataFrame) -> go.Figure:
    """Net points per manager per GW. The 'Average' line is rendered dashed."""
    fig = px.line(
        gw.sort_values(["player_name", "event"]),
        x="event",
        y="net_points",
        color="player_name",
        title="Points by GW",
        color_discrete_sequence=pc.qualitative.Light24,
    )
    fig.for_each_trace(
        lambda trace: trace.update(line=dict(color="gray", dash="dash", width=3))
        if trace.name == "Average" else trace
    )
    fig.update_layout(
        xaxis_title="Gameweek",
        yaxis_title="Net Points",
        legend_title="Manager",
        template="plotly_dark",
    )
    return fig


def chart_average_by_gw(gw: pd.DataFrame) -> go.Figure:
    """Compare league average vs global FPL average per GW."""
    league_avg = (gw[gw["player_name"] != "Average"]
                  .pivot_table(values="net_points", index="event", aggfunc="mean")
                  .reset_index()
                  .rename(columns={"net_points": "average"}))
    league_avg["flag"] = "League Average"
    league_avg["average"] = league_avg["average"].astype(int)

    global_avg = (gw[gw["player_name"] == "Average"][["event", "net_points"]]
                  .rename(columns={"net_points": "average"}))
    global_avg["flag"] = "Global Average"

    combined = pd.concat([league_avg, global_avg], ignore_index=True)

    fig = px.line(
        combined.sort_values(["event", "average"]),
        x="event", y="average", color="flag",
        title="League vs Global Average",
        text="average",
        color_discrete_sequence=pc.qualitative.Light24,
    )
    fig.update_traces(textposition="top center")
    fig.update_layout(
        xaxis_title="Gameweek",
        yaxis_title="Average Points",
        legend_title="",
        template="plotly_dark",
    )
    return fig


def chart_standings_by_gw(gw: pd.DataFrame) -> go.Figure:
    """Rank-trajectory chart: y axis is league rank (lower = better)."""
    df = gw[gw["player_name"] != "Average"]
    fig = px.line(
        df.sort_values(["player_name", "event"]),
        x="event", y="league_rank", color="player_name",
        title="League Rank by GW",
        color_discrete_sequence=pc.qualitative.Light24,
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(
        xaxis_title="Gameweek",
        yaxis_title="League Rank",
        legend_title="Manager",
        template="plotly_dark",
    )
    return fig


# --------------------------------------------------------------------------- #
# Manager vs Manager                                                          #
# --------------------------------------------------------------------------- #

def table_h2h_summary(h2h: pd.DataFrame, gw: pd.DataFrame, man1: str, man2: str) -> pd.DataFrame:
    """Return a summary dataframe (not Plotly figure) comparing two managers."""
    pair = h2h[(h2h["man1"] == man1) & (h2h["man2"] == man2)]
    if pair.empty:
        return pd.DataFrame()

    max_gw = int(gw["event"].max())
    summary = duckdb.query(f"""
        SELECT 'GWs won' AS metric,
               COUNT(*) FILTER (WHERE points1 > points2) AS man1,
               COUNT(*) FILTER (WHERE points2 > points1) AS man2
        FROM pair
        UNION ALL
        SELECT 'Total points', SUM(points1), SUM(points2) FROM pair
        UNION ALL
        SELECT 'Avg points', ROUND(AVG(points1), 1), ROUND(AVG(points2), 1) FROM pair
        UNION ALL
        SELECT 'Highest GW', MAX(points1), MAX(points2) FROM pair
        UNION ALL
        SELECT 'Lowest GW', MIN(points1), MIN(points2) FROM pair
        UNION ALL
        SELECT 'Overall rank', or1, or2 FROM pair WHERE gw = {max_gw}
    """).to_df()

    return summary.rename(columns={"metric": "Metric", "man1": man1, "man2": man2})


def chart_h2h(standings: pd.DataFrame, man1: str, man2: str) -> go.Figure:
    """Two-line GW chart for a head-to-head comparison."""
    df = standings[standings["player_name"].isin([man1, man2])]
    fig = px.line(
        df.sort_values("event")[["event", "player_name", "net_points"]],
        x="event", y="net_points", color="player_name",
        title=f"{man1} vs {man2} — Net Points by GW",
        category_orders={"player_name": [man1, man2]},
        color_discrete_sequence=pc.qualitative.Light24,
    )
    fig.update_layout(
        xaxis_title="Gameweek",
        yaxis_title="Net Points",
        legend_title="Manager",
        template="plotly_dark",
    )
    return fig
