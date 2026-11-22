"""
visualization/vibration_plots.py
================================
Displacement-time response and virtual-accelerometer FFT, both computed by
core/vibration.py from the project DDE.
"""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from visualization.plots import base_layout, ACCENT, SECONDARY, TERTIARY, MUTED, TEXT_2, GOOD, CRITICAL


def _decimate(t, y, n_max=6000):
    if t.size <= n_max:
        return t, y
    # keep min/max per bucket so the oscillation envelope is preserved
    k = int(np.ceil(t.size / (n_max / 2)))
    m = (t.size // k) * k
    tt = t[:m].reshape(-1, k)
    yy = y[:m].reshape(-1, k)
    imin = yy.argmin(axis=1); imax = yy.argmax(axis=1)
    idx = np.sort(np.stack([imin, imax], axis=1), axis=1)
    rows = np.arange(tt.shape[0])[:, None]
    return tt[rows, idx].ravel(), yy[rows, idx].ravel()


def displacement_figure(t, x, stable: bool, delay_T: float, height: int = 380) -> go.Figure:
    tm, xm = _decimate(t * 1e3, x * 1e6)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=tm, y=xm, mode="lines", name="Tool-tip displacement x(t)",
                             line=dict(color=ACCENT, width=1.1),
                             hovertemplate="t = %{x:.2f} ms<br>x = %{y:.3g} µm<extra></extra>"))
    # envelope per delay window (max |x|)
    win = max(delay_T, 5 * (t[1] - t[0]) * 10)
    edges = np.arange(0, t[-1] + win, win)
    ec, ev = [], []
    for a0, a1 in zip(edges[:-1], edges[1:]):
        msk = (t >= a0) & (t < a1)
        if msk.any():
            ec.append(0.5 * (a0 + a1) * 1e3); ev.append(np.abs(x[msk]).max() * 1e6)
    if len(ec) > 2:
        fig.add_trace(go.Scatter(x=ec, y=ev, mode="lines", name="Envelope max|x| per window",
                                 line=dict(color=SECONDARY, width=1.5, dash="dash"),
                                 hovertemplate="%{y:.3g} µm<extra>envelope</extra>"))
    base_layout(fig, height=height)
    trend = "decaying (stable)" if stable else "growing (chatter)"
    fig.update_layout(xaxis_title="Time t [ms]", yaxis_title="Displacement x [µm]",
                      hovermode="x unified")
    return fig


def fft_figure(f, amp, markers: dict, ylabel: str, title: str, f_max: float,
               log_y: bool = True, height: int = 380) -> go.Figure:
    """Amplitude spectrum with marker lines; marker names go to the legend
    (no rotated labels, so close frequencies do not overlap)."""
    msk = (f > 0) & (f <= f_max)
    fig = go.Figure(go.Scatter(x=f[msk], y=amp[msk], mode="lines", name="Spectrum",
                               line=dict(color=ACCENT, width=1.2),
                               hovertemplate="%{x:.1f} Hz<br>%{y:.3g}<extra></extra>"))
    styles = {"natural": (MUTED, "dash"), "chatter": (CRITICAL, "solid"),
              "dominant": (GOOD, "solid"), "tooth": (TERTIARY, "dot")}
    pos = amp[msk][amp[msk] > 0]
    y_lo = float(pos.min()) if pos.size else 1e-12
    y_hi = float(pos.max()) if pos.size else 1.0
    for name, (freq, kind) in markers.items():
        if freq is None or not np.isfinite(freq) or freq > f_max:
            continue
        col, dash = styles.get(kind, (MUTED, "dot"))
        labelled = not name.startswith("_")
        fig.add_trace(go.Scatter(x=[freq, freq], y=[y_lo, y_hi * 3], mode="lines",
                                 line=dict(color=col, dash=dash, width=1.2),
                                 name=name if labelled else "", showlegend=labelled,
                                 hovertemplate=f"{name if labelled else 'harmonic'}: "
                                               f"{freq:.1f} Hz<extra></extra>"))
    base_layout(fig, height=height)
    fig.update_layout(xaxis_title="Frequency [Hz]", yaxis_title=ylabel, showlegend=True)
    if log_y:
        fig.update_yaxes(type="log", exponentformat="power")
    return fig
