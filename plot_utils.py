"""
plot_utils.py — Small Plotly helpers shared across pages.
"""

import plotly.graph_objects as go
import pandas as pd


def styled_table(
    df: pd.DataFrame,
    *,
    title: str | None = None,
    columnwidth: list[int] | None = None,
    height: int | None = None,
    column_labels: list[str] | None = None,
) -> go.Figure:
    """A consistent dark-themed Plotly Table from a dataframe."""
    headers = column_labels if column_labels is not None else list(df.columns)
    fig = go.Figure(data=[go.Table(
        columnwidth=columnwidth,
        header=dict(
            values=headers,
            fill_color="lightgray",
            align="center",
            font=dict(color="black", size=12),
        ),
        cells=dict(
            values=[df[col] for col in df.columns],
            fill_color="white",
            align="center",
            font=dict(color="black", size=11),
        ),
    )])
    if height is None:
        height = len(df) * 25 + 53
    fig.update_layout(
        title=title,
        template="plotly_dark",
        height=height,
        margin=dict(r=0, l=0, t=40 if title else 5, b=0),
    )
    return fig
