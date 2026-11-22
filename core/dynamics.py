"""
core/dynamics.py
================

Frequency-domain description of the SDOF tool mode (STANDARD).

Frequency response function (receptance)
    G(iw) = 1 / (k - m w^2 + i c w)                                     [m/N]

Dynamic stiffness
    K_dyn(w) = |1/G(iw)| = sqrt((k - m w^2)^2 + (c w)^2)                 [N/m]

Two scalar "dynamic stiffness" figures are reported in the GUI:

* Minimum dynamic stiffness (at resonance)       K_dyn,min ~= 2 zeta k sqrt(1-zeta^2)
* Oriented (chatter-relevant) dynamic stiffness  K_or = 1 / (2 max|Re G_-|)
                                                       = 2 zeta k (1 + zeta)
  K_or / K_f is exactly the classical, speed-independent minimum stable depth
  b_lim,min of Tlusty's theory (no process damping, direction factor = 1).
"""
from __future__ import annotations

import numpy as np


def receptance(w, m: float, c: float, k: float):
    """Complex FRF G(iw) = 1/(k - m w^2 + i c w)."""
    w = np.asarray(w, dtype=float)
    return 1.0 / (k - m * w**2 + 1j * c * w)


def dynamic_stiffness(w, m: float, c: float, k: float):
    """|k - m w^2 + i c w| [N/m]."""
    w = np.asarray(w, dtype=float)
    return np.abs(k - m * w**2 + 1j * c * w)


def min_dynamic_stiffness(m: float, c: float, k: float) -> float:
    """Minimum of |k - m w^2 + i c w| over w (exact, for zeta < 1/sqrt(2))."""
    zeta = c / (2.0 * np.sqrt(k * m))
    if zeta >= 1 / np.sqrt(2):
        return k
    return 2.0 * zeta * k * np.sqrt(1.0 - zeta**2)


def oriented_dynamic_stiffness(m: float, c: float, k: float) -> float:
    """1 / (2 * max(-Re G)) = 2 zeta k (1 + zeta)  [N/m] (exact for SDOF)."""
    zeta = c / (2.0 * np.sqrt(k * m))
    return 2.0 * zeta * k * (1.0 + zeta)
