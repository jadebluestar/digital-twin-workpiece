"""
core/process_damping.py
=======================

Process damping: the worn edge rubs the wavy surface and acts as an extra
damper, stronger at low cutting speed [PDF p.2].  Total damping entering

    m x'' + c x' + (k + Lambda) x - Lambda x(t - T) = 0

is  c = c_s + c_p.

Project form (default)                                        [PDF p.2]
    c_p(N) = c_ref * N_ref / N
    c_ref = 59 N s/m at N_ref = 500 rpm  ->  14.75 N s/m at 2000 rpm (PDF: "15")
    (independent of depth; the PDF's fitted SLD form b = a + c/(N/1000) is
     consistent with this 1/N law.)

Literature form (optional; Altintas / Budak-Tunc, STANDARD)
    c_p = C_pd * b / V,   V = pi D N / 60   (C_pd: INFORMATION MISSING FROM SOURCE)
"""
from __future__ import annotations

import math

from config.parameters import ModelSettings, PD_MODELS


def cutting_speed(diameter_m: float, rpm: float) -> float:
    """V = pi D N / 60   [m/s]."""
    return math.pi * diameter_m * rpm / 60.0


def process_damping_terms(s: ModelSettings, rpm: float, V: float) -> tuple[float, float]:
    """Return (c_p0, dc_p/db):  c_p(b) = c_p0 + slope * b   [N s/m], [N s/m^2]."""
    if s.pd_model == PD_MODELS[0]:
        return s.c_p_ref * s.c_p_ref_rpm / rpm, 0.0
    if s.pd_model == PD_MODELS[1] and V > 0:
        return 0.0, s.C_pd / V
    return 0.0, 0.0
