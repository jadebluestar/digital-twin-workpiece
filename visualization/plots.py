"""
visualization/plots.py
======================
Shared Plotly styling (Version 3: restrained engineering style).

One accent colour (dark blue) for the main result, greys for secondary curves.
Red is used only for CHATTER / unstable, green only for STABLE, and both are
always accompanied by a text label.
"""
from __future__ import annotations

import plotly.graph_objects as go

FONT = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', "
        "Arial, sans-serif")

SURFACE = "#ffffff"
TEXT = "#1a1a1a"
TEXT_2 = "#4a4a4a"
MUTED = "#8a8a8a"
GRID = "#e6e6e6"
AXIS = "#9a9a9a"

ACCENT = "#1f4e79"           # main curve / signal
SECONDARY = "#7f7f7f"        # comparison curves
TERTIARY = "#b0b0b0"

# kept for modules that index a series list: accent first, then greys
SERIES = [ACCENT, SECONDARY, "#4f6f8f", TERTIARY, "#5a5a5a", "#a3b4c6", "#3d3d3d", "#c9c9c9"]

GOOD = "#2e7d32"             # STABLE
CRITICAL = "#b3261e"         # CHATTER / unstable
WARNING = "#9a6700"

DIV_NEG = "#1f4e79"          # growth-rate map: stable side
DIV_MID = "#f2f2f2"
DIV_POS = "#b3261e"          # unstable side


def base_layout(fig: go.Figure, height: int = 380, **kw) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=64, r=16, t=28, b=48),
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font=dict(family=FONT, size=12, color=TEXT_2),
        title_font=dict(size=13, color=TEXT),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0,
                    bgcolor="rgba(0,0,0,0)", font=dict(color=TEXT_2, size=11)),
        hoverlabel=dict(bgcolor="white", font=dict(color=TEXT, family=FONT)),
        **kw,
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, linecolor=AXIS, showline=True,
                     mirror=True, ticks="outside", tickcolor=AXIS,
                     title_font=dict(color=TEXT_2, size=12))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=AXIS, showline=True,
                     mirror=True, ticks="outside", tickcolor=AXIS,
                     title_font=dict(color=TEXT_2, size=12))
    return fig


def hex_to_rgba(h: str, a: float) -> str:
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{a})"
