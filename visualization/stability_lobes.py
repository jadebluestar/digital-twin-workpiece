"""
visualization/stability_lobes.py
================================
Stability Lobe Diagram (SLD) built ONLY from b_lim(N) computed in
core/stability.py (D-subdivision of the project characteristic equation).
"""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from visualization.plots import (base_layout, GOOD, CRITICAL, hex_to_rgba, ACCENT,
                                 SECONDARY, TEXT, TEXT_2, MUTED, DIV_NEG, DIV_MID, DIV_POS)


def sld_figure(rpm, curves: dict, selected_key: str, op_rpm: float, op_depth_mm: float,
               op_stable: bool, cap_mm: float, best=None, log_y: bool = False,
               height: int = 420) -> go.Figure:
    """SLD: selected tool's boundary (accent), other curves (grey), operating point.

    Region above the selected boundary is lightly shaded as the chatter region.
    """
    fig = go.Figure()
    keys = list(curves.keys())
    others = [k for k in keys if k != selected_key]
    grey_dash = ["dash", "dot", "dashdot", "longdash", "longdashdot", "solid"]

    sel_b = curves[selected_key][0] * 1e3
    ymax = max(np.nanmax(sel_b) * 1.15, op_depth_mm * 1.25)
    for kk in others:
        ymax = max(ymax, float(np.nanmax(curves[kk][0] * 1e3)) * 1.05)
    ymax = float(min(ymax, cap_mm))

    # chatter region above the selected boundary (light red, no legend clutter)
    fig.add_trace(go.Scatter(x=rpm, y=np.full_like(sel_b, ymax * 1.5), mode="lines",
                             line=dict(width=0), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatter(x=rpm, y=sel_b, mode="lines", line=dict(width=0),
                             fill="tonexty", fillcolor=hex_to_rgba(CRITICAL, 0.06),
                             hoverinfo="skip", showlegend=False))

    for i, kk in enumerate(others):
        fig.add_trace(go.Scatter(
            x=rpm, y=curves[kk][0] * 1e3, mode="lines", name=kk,
            line=dict(color=SECONDARY, width=1.3, dash=grey_dash[i % len(grey_dash)]),
            customdata=np.stack([curves[kk][1]], axis=-1),
            hovertemplate="%{x:.0f} rpm<br>b_lim = %{y:.3f} mm<br>f_c = %{customdata[0]:.1f} Hz"
                          "<extra>" + kk + "</extra>"))
    fig.add_trace(go.Scatter(
        x=rpm, y=sel_b, mode="lines", name=selected_key + " (selected)",
        line=dict(color=ACCENT, width=2.2),
        customdata=np.stack([curves[selected_key][1]], axis=-1),
        hovertemplate="%{x:.0f} rpm<br>b_lim = %{y:.3f} mm<br>f_c = %{customdata[0]:.1f} Hz"
                      "<extra>selected</extra>"))

    label = "STABLE" if op_stable else "CHATTER"
    col = GOOD if op_stable else CRITICAL
    right = op_rpm < rpm[0] + 0.65 * (rpm[-1] - rpm[0])
    fig.add_trace(go.Scatter(
        x=[op_rpm], y=[op_depth_mm], mode="markers+text",
        marker=dict(size=11, color=col, symbol="circle", line=dict(width=1.5, color=TEXT)),
        text=[f"  {op_rpm:.0f} rpm, {op_depth_mm:g} mm: {label}  "],
        textposition="middle right" if right else "middle left",
        textfont=dict(color=col, size=12), name="Operating point",
        hovertemplate=f"Operating point<br>%{{x:.0f}} rpm, %{{y:.3f}} mm<br>{label}<extra></extra>"))
    if best is not None and np.isfinite(best[1]):
        fig.add_trace(go.Scatter(
            x=[best[0]], y=[best[1] * 1e3], mode="markers",
            marker=dict(size=9, color="white", symbol="diamond", line=dict(width=1.5, color=ACCENT)),
            name="Highest limit within +/-30 % speed",
            hovertemplate="%{x:.0f} rpm<br>b_lim = %{y:.3f} mm<extra>best nearby speed</extra>"))

    # plain region labels
    fig.add_annotation(xref="paper", yref="paper", x=0.01, y=0.97, showarrow=False,
                       text="Unstable (chatter) above boundary", xanchor="left",
                       font=dict(size=11, color=CRITICAL))
    fig.add_annotation(xref="paper", yref="paper", x=0.01, y=0.03, showarrow=False,
                       text="Stable below boundary", xanchor="left",
                       font=dict(size=11, color=GOOD))

    base_layout(fig, height=height)
    fig.update_layout(xaxis_title="Spindle speed N [rpm]",
                      yaxis_title="Maximum stable depth of cut b_lim [mm]",
                      hovermode="closest")
    fig.update_xaxes(range=[float(rpm[0]), float(rpm[-1])])
    if log_y:
        fig.update_yaxes(type="log")
    else:
        fig.update_yaxes(range=[0, ymax])
    return fig


def growth_map_figure(rpm_vals, depth_mm_vals, sigma, rpm_line=None, b_line_mm=None,
                      height: int = 420) -> go.Figure:
    """Heat map of Re(lambda_rightmost) - independent eigenvalue check of the SLD."""
    s = np.asarray(sigma)
    lim = float(np.nanpercentile(np.abs(s), 95)) or 1.0
    fig = go.Figure(go.Heatmap(
        x=rpm_vals, y=depth_mm_vals, z=s, zmin=-lim, zmax=lim, zmid=0,
        colorscale=[[0, DIV_NEG], [0.5, DIV_MID], [1, DIV_POS]],
        colorbar=dict(title="Re(λ) [1/s]"),
        hovertemplate="%{x:.0f} rpm, %{y:.3f} mm<br>Re(λ) = %{z:.2f} 1/s<extra></extra>"))
    if rpm_line is not None:
        fig.add_trace(go.Scatter(x=rpm_line, y=b_line_mm, mode="lines",
                                 line=dict(color=TEXT, width=2),
                                 name="SLD boundary (D-subdivision)"))
    base_layout(fig, height=height)
    fig.update_layout(xaxis_title="Spindle speed N [rpm]",
                      yaxis_title="Depth of cut b [mm]")
    fig.update_yaxes(range=[float(depth_mm_vals[0]), float(depth_mm_vals[-1])])
    fig.update_xaxes(range=[float(rpm_vals[0]), float(rpm_vals[-1])])
    return fig
