"""
visualization/scene_3d.py
=========================
Simple 3-D "tool working" scene (Plotly).  Visualisation only - nothing here
feeds back into the mathematical model.

* Milling : vertical slender end mill above a block workpiece; engaged length b
            highlighted at the tip.
* Boring  : horizontal boring bar inside a bored tube workpiece; cutting ring
            at the tip.
* Tool bending uses the first cantilever mode shape (core/tool_model.py) and is
  EXAGGERATED for visibility.  The optional animation is stroboscopic: frame
  amplitudes follow the simulated displacement envelope.
"""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from core.tool_model import first_mode_shape
from visualization.plots import SURFACE, TEXT_2, CRITICAL

TOOL_COL = "#8a99ad"
HOLDER_COL = "#3d4752"
WORK_COL = "#c9b48a"
CUT_COL = CRITICAL


def _mono(color):
    return [[0, color], [1, color]]


def _cyl(axis, s0, s1, r, defl=None, n_s=30, n_t=28, center=(0.0, 0.0)):
    """Cylinder along `axis` ('x' or 'z') from s0 to s1, radius r.

    defl(s) -> lateral offset (applied in z for axis 'x', in y for axis 'z').
    """
    s = np.linspace(s0, s1, n_s)
    th = np.linspace(0, 2 * np.pi, n_t)
    S, TH = np.meshgrid(s, th)
    off = defl(S) if defl is not None else 0.0
    if axis == "z":
        X = center[0] + r * np.cos(TH)
        Y = center[1] + r * np.sin(TH) + off
        Z = S
    else:
        X = S
        Y = center[0] + r * np.cos(TH)
        Z = center[1] + r * np.sin(TH) + off
    return X, Y, Z


def _surface(XYZ, color, name, opacity=1.0, showlegend=True):
    X, Y, Z = XYZ
    return go.Surface(x=X, y=Y, z=Z, colorscale=_mono(color), showscale=False,
                      opacity=opacity, name=name, showlegend=showlegend,
                      hoverinfo="name", lighting=dict(ambient=0.55, diffuse=0.7, specular=0.25),
                      surfacecolor=np.zeros_like(X))


def _box(x0, x1, y0, y1, z0, z1, color, name, opacity=0.55):
    x = [x0, x1, x1, x0, x0, x1, x1, x0]
    y = [y0, y0, y1, y1, y0, y0, y1, y1]
    z = [z0, z0, z0, z0, z1, z1, z1, z1]
    i = [0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3]
    j = [1, 2, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4]
    k = [2, 3, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7]
    return go.Mesh3d(x=x, y=y, z=z, i=i, j=j, k=k, color=color, opacity=opacity,
                     name=name, showlegend=True, hoverinfo="name", flatshading=True)


def _tool_traces(process, L, D, b, amp, ghost=True):
    """Return list of traces for tool + holder with tip deflection `amp` [mm]."""
    r = D / 2
    tr = []
    if process == "Milling":
        # clamp at z = L, tip at z = 0; xi measured from clamp
        defl = lambda Z: amp * first_mode_shape(np.clip((L - Z) / L, 0, 1))
        tr.append(_surface(_cyl("z", 0, L, r, defl), TOOL_COL, "Slender tool (overhang L)"))
        tr.append(_surface(_cyl("z", 0, min(b, L), r * 1.02, defl, n_s=6), CUT_COL,
                           "Cutting region (engaged depth b)"))
        tr.append(_surface(_cyl("z", L, L + max(1.2 * D, 25), 1.6 * r), HOLDER_COL,
                           "Tool holder / spindle"))
        if ghost:
            tr.append(go.Scatter3d(x=[0, 0], y=[0, 0], z=[0, L], mode="lines",
                                   line=dict(color=TEXT_2, width=3, dash="dash"),
                                   name="Undeflected axis"))
    else:
        # clamp at x = 0, tip at x = L
        defl = lambda X: amp * first_mode_shape(np.clip(X / L, 0, 1))
        tr.append(_surface(_cyl("x", 0, L, r, defl), TOOL_COL, "Boring bar (overhang L)"))
        tr.append(_surface(_cyl("x", L - 0.06 * D, L, r + b, defl, n_s=4), CUT_COL,
                           "Cutting edge / region (depth b)"))
        tr.append(_surface(_cyl("x", -max(1.5 * D, 30), 0, 1.6 * r), HOLDER_COL,
                           "Bar holder / clamp"))
        if ghost:
            tr.append(go.Scatter3d(x=[0, L], y=[0, 0], z=[0, 0], mode="lines",
                                   line=dict(color=TEXT_2, width=3, dash="dash"),
                                   name="Undeflected axis"))
    return tr


def _workpiece_traces(process, L, D, b):
    r = D / 2
    if process == "Milling":
        w = 4 * D
        return [_box(-w, w, -2.5 * D, 2.5 * D, -0.6 * D, b, WORK_COL, "Workpiece", 0.35)]
    bore_r = r + b + 0.02 * D
    outer = bore_r + 1.5 * D
    x0, x1 = 0.35 * L, L + 0.15 * L
    inner = _cyl("x", x0, x1, bore_r)
    outer_s = _cyl("x", x0, x1, outer)
    return [_surface(outer_s, WORK_COL, "Workpiece (bored part)", opacity=0.22),
            _surface(inner, WORK_COL, "Bore surface", opacity=0.30, showlegend=False)]


def tool_scene(process: str, L_mm: float, D_mm: float, b_mm: float,
               t=None, x=None, exaggeration: float = 0.25, animate: bool = False,
               n_frames: int = 36, height: int = 420) -> go.Figure:
    """Build the 3-D scene.

    t, x       : simulated time [s] and displacement [m] (envelope drives the
                 exaggerated deflection); if None, the tool is drawn straight.
    exaggeration: max drawn tip deflection as a fraction of D.
    """
    amp_max = exaggeration * D_mm
    env_frames = None
    static_amp = 0.0
    if t is not None and x is not None and len(x) > 10:
        ax = np.abs(x)
        idx = np.linspace(0, len(x) - 1, n_frames + 1).astype(int)
        # envelope = running max over the segment preceding each frame
        seg = np.split(ax, idx[1:-1])
        env = np.array([s.max() if s.size else 0 for s in seg])
        env = env / (env.max() if env.max() > 0 else 1)
        env_frames = env
        static_amp = amp_max * env[-1]

    traces = _workpiece_traces(process, L_mm, D_mm, b_mm) + \
        _tool_traces(process, L_mm, D_mm, b_mm, static_amp)
    fig = go.Figure(data=traces)

    if animate and env_frames is not None:
        n_wp = len(_workpiece_traces(process, L_mm, D_mm, b_mm))
        frames = []
        for kf, e in enumerate(env_frames):
            a = amp_max * e * np.sin(2 * np.pi * kf / 6.0)
            tt = _tool_traces(process, L_mm, D_mm, b_mm, a, ghost=True)
            frames.append(go.Frame(data=tt, traces=list(range(n_wp, n_wp + len(tt))),
                                   name=str(kf)))
        fig.frames = frames
        fig.update_layout(updatemenus=[dict(
            type="buttons", showactive=False, x=0.0, y=0.0, xanchor="left", yanchor="bottom",
            buttons=[dict(label="Play", method="animate",
                          args=[None, dict(frame=dict(duration=80, redraw=True),
                                           fromcurrent=True, transition=dict(duration=0))]),
                     dict(label="Stop", method="animate",
                          args=[[None], dict(frame=dict(duration=0, redraw=False),
                                             mode="immediate")])])])

    span = max(L_mm, 4 * D_mm)
    fig.update_layout(
        height=height, paper_bgcolor=SURFACE, margin=dict(l=0, r=0, t=30, b=0),
        title=dict(text=f"Tool working: {process.lower()} (deflection exaggerated)",
                   x=0, xanchor="left", font=dict(size=14)),
        legend=dict(orientation="h", y=-0.02, font=dict(size=10)),
        scene=dict(aspectmode="data",
                   xaxis=dict(title="x [mm]", backgroundcolor=SURFACE, gridcolor="#e1e0d9"),
                   yaxis=dict(title="y [mm]", backgroundcolor=SURFACE, gridcolor="#e1e0d9"),
                   zaxis=dict(title="z [mm]", backgroundcolor=SURFACE, gridcolor="#e1e0d9"),
                   camera=dict(eye=dict(x=1.5, y=-1.6, z=0.9) if process == "Milling"
                               else dict(x=0.6, y=-1.9, z=0.8))),
    )
    return fig


def cad_figure(vertices: np.ndarray, faces: np.ndarray, name: str,
               overlay_tool: dict | None = None, height: int = 420) -> go.Figure:
    """Display an uploaded STL/OBJ mesh (visualisation only)."""
    v = vertices
    fig = go.Figure(go.Mesh3d(x=v[:, 0], y=v[:, 1], z=v[:, 2],
                              i=faces[:, 0], j=faces[:, 1], k=faces[:, 2],
                              color=WORK_COL, opacity=0.85, flatshading=True,
                              name=name, showlegend=True, hoverinfo="name"))
    if overlay_tool:
        for tr in _tool_traces(**overlay_tool):
            fig.add_trace(tr)
    fig.update_layout(height=height, paper_bgcolor=SURFACE, margin=dict(l=0, r=0, t=30, b=0),
                      title=dict(text=f"Uploaded CAD: {name}", x=0, xanchor="left",
                                 font=dict(size=14)),
                      legend=dict(orientation="h", y=-0.02, font=dict(size=10)),
                      scene=dict(aspectmode="data"))
    return fig
