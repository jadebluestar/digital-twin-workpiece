"""
core/stability.py
=================

STABILITY BOUNDARY from the project equation (no classification rules).

On the stability boundary the rightmost eigenvalue is purely imaginary,
lambda = i w.  Inserting into h(lambda) = 0 and separating real and
imaginary parts gives (D-subdivision method):

  Real:  k - m w^2 + Lambda (1 - cos wT) = 0
         => Lambda(w) = (m w^2 - k) / (1 - cos wT)              (needs w > w_n)
  Imag:  c(b) w + Lambda sin wT = 0

With Lambda = K_eff b and c(b) = c0 + (dc/db) b, eliminating b gives one
smooth scalar equation in w (multiplied through by (1 - cos wT)):

  g(w) = c0 w (1 - cos wT) + (m w^2 - k) [ (dc/db / K_eff) w + sin wT ] = 0
  with c(b) = c0 + (dc/db) b,  c0 = c_s + c_p(N)  (project process damping)

Every root w* of g (with 1 - cos w*T != 0) is a point where an eigenvalue
crosses the imaginary axis, at depth

  b*(w*) = (m w*^2 - k) / (K_eff (1 - cos w*T)).

The system is stable for b -> 0 (c0 > 0), so the SMALLEST crossing depth is
the stability limit b_lim(N) and f_c = w*/2pi the chatter frequency there.

Without process damping this reduces exactly to Tlusty's classical result
    b_lim = -1 / (2 K_eff Re G(iw)),  G = 1/(k - m w^2 + i c w).
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from config.parameters import ModelSettings
from core.chatter_model import ChatterSystem, build_system
from core.tool_model import ToolProperties


@dataclass(frozen=True)
class LimitResult:
    b_lim: float        # [m]  (np.inf if above cap)
    w_c: float          # [rad/s] chatter frequency on the boundary
    capped: bool        # True if b_lim >= cap


def _g(w, sys: ChatterSystem):
    T = sys.T
    pd = sys.pd_slope / sys.K_eff          # (dc/db) / K_eff
    return (sys.c0 * w * (1 - np.cos(w * T))
            + (sys.m * w**2 - sys.k) * (pd * w + np.sin(w * T)))


def _b_of_w(w, sys: ChatterSystem):
    with np.errstate(divide="ignore", invalid="ignore"):
        return (sys.m * w**2 - sys.k) / (sys.K_eff * (1 - np.cos(w * sys.T)))


def critical_depth(sys: ChatterSystem, b_cap: float,
                   pts_per_rad: float = 8.0) -> LimitResult:
    """Stability limit b_lim [m] at the speed of `sys` by D-subdivision.

    b_cap : only crossings below this depth are searched [m].
    """
    m, k, T = sys.m, sys.k, sys.T
    wn = np.sqrt(k / m)
    # b >= (m w^2 - k)/(2 K_eff)  => no crossing below b_cap beyond w_hi
    w_hi = np.sqrt((k + 2.0 * sys.K_eff * b_cap) / m)
    w_lo = wn * (1 + 1e-9)
    # resolve the sin(wT) oscillation: about pts_per_rad samples per radian of wT
    n = int(np.clip((w_hi - w_lo) * T * pts_per_rad, 400, 400_000))
    w = np.linspace(w_lo, w_hi, n)
    g = _g(w, sys)
    sgn = np.sign(g)
    idx = np.nonzero(sgn[:-1] * sgn[1:] < 0)[0]
    if idx.size == 0:
        return LimitResult(np.inf, np.nan, True)
    a, bb = w[idx], w[idx + 1]
    # linear estimate -> keep the most promising brackets (smallest b)
    ga, gb = g[idx], g[idx + 1]
    w_est = a - ga * (bb - a) / (gb - ga)
    one_m_cos = 1 - np.cos(w_est * T)
    valid = one_m_cos > 1e-8
    b_est = np.where(valid, _b_of_w(w_est, sys), np.inf)
    keep = np.argsort(b_est)[:8]
    a, bb, ga = a[keep], bb[keep], ga[keep]
    # vectorised bisection (50 iterations -> machine precision)
    for _ in range(50):
        mid = 0.5 * (a + bb)
        gm = _g(mid, sys)
        left = np.sign(gm) == np.sign(ga)
        a = np.where(left, mid, a)
        ga = np.where(left, gm, ga)
        bb = np.where(left, bb, mid)
    w_root = 0.5 * (a + bb)
    omc = 1 - np.cos(w_root * T)
    b_root = np.where(omc > 1e-10, _b_of_w(w_root, sys), np.inf)
    b_root = np.where(b_root > 0, b_root, np.inf)
    j = int(np.argmin(b_root))
    if not np.isfinite(b_root[j]) or b_root[j] >= b_cap:
        return LimitResult(np.inf, np.nan, True)
    return LimitResult(float(b_root[j]), float(w_root[j]), False)


def classical_blim(sys: ChatterSystem, w):
    """Tlusty's b_lim(w) = -1/(2 K_eff Re G), damping c0 = c_s + c_p(N) (for checks)."""
    G = 1.0 / (sys.k - sys.m * w**2 + 1j * sys.c0 * w)
    return -1.0 / (2.0 * sys.K_eff * G.real)


def classical_lobes(sys: ChatterSystem, n_lobes: int, n_teeth: int):
    """Classical lobe curves (no process damping): list of (rpm, b) arrays.

    Phase: eps = 3 pi - 2 atan(ReG / ImG)... computed via angle of G;
    w T = 2 pi j + eps   =>   N = 60 / (n_teeth * T).
    """
    wn = np.sqrt(sys.k / sys.m)
    w = np.linspace(wn * 1.0001, wn * 1.6, 600)
    G = 1.0 / (sys.k - sys.m * w**2 + 1j * sys.c0 * w)
    b = -1.0 / (2.0 * sys.K_eff * G.real)
    psi = np.arctan2(G.imag, G.real)              # in (-pi, 0)
    eps = 3 * np.pi + 2 * psi                     # = 3pi - 2 atan(Re/Im) form
    lobes = []
    for j in range(n_lobes):
        T = (eps + 2 * np.pi * j) / w
        lobes.append((60.0 / (n_teeth * T), b))
    return lobes


def stability_lobes(process: str, tool: ToolProperties, s: ModelSettings,
                    rpm_grid: np.ndarray):
    """b_lim(N) [m] and chatter frequency [Hz] over a spindle-speed grid."""
    b_cap = s.sld_depth_cap_mm * 1e-3
    blim = np.empty(rpm_grid.size)
    fc = np.empty(rpm_grid.size)
    for i, N in enumerate(rpm_grid):
        sys = build_system(process, tool, float(N), s)
        r = critical_depth(sys, b_cap)
        blim[i] = b_cap if r.capped else r.b_lim
        fc[i] = r.w_c / (2 * np.pi) if not r.capped else np.nan
    return blim, fc
