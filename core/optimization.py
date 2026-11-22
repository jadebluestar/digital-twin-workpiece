"""
core/optimization.py
====================

Objective 3 - choose spindle speed and depth (PDF p.5).

"For each L/D and tool, we searched speeds and depths for the combination that
removes the most metal per minute while staying at 80% of the stability limit ...
we show results for three speed caps.  The paper's own cut (1000 rpm, 0.8 mm)
removes 13 cm^3/min."

Material removal rate (DERIVED from the PDF's reference cut; feed and bore
diameter are fixed and NOT printed, so MRR is proportional to b * N):

    MRR(N, b) = 13 cm^3/min * (b / 0.8 mm) * (N / 1000 rpm)

Optimum for a speed cap N_cap:
    b_safe(N) = 0.8 * b_lim(N)
    maximise  MRR(N, b_safe(N))  over  N <= N_cap      (SLD from the model)
"""
from __future__ import annotations

import numpy as np

PAPER_MRR_CM3_MIN = 13.0       # PROJECT [PDF p.5]
PAPER_B_MM = 0.8               # PROJECT
PAPER_RPM = 1000.0             # PROJECT
SAFETY_FRACTION = 0.8          # PROJECT: "staying at 80% of the stability limit"


PAPER_FEED_MM_REV = 0.2        # PROJECT (benchmark paper Table III)


def mrr_cm3_min(rpm, depth_mm, milling: dict | None = None, feed_mm_rev: float = PAPER_FEED_MM_REV):
    """MRR [cm^3/min].

    Boring : scaled from the paper's cut (13 cm^3/min at 1000 rpm, 0.8 mm, 0.2 mm/rev):
             MRR = 13 * (b/0.8) * (N/1000) * (f/0.2)
             (STANDARD: MRR = pi * D_bore * b * f * N is proportional to b, N and f;
              13 cm^3/min at those values implies a bore of ~25.9 mm, consistent with
              the 25 mm pre-drilled hole in the paper.)
    Milling: a_e * b * f_z * N_t * N / 1000  with the project milling set-up
             (25 mm cutter, 2 flutes, 0.05 mm/tooth [PDF p.4]); milling = dict(ae_mm, fz_mm, n_teeth).
    """
    rpm = np.asarray(rpm); depth_mm = np.asarray(depth_mm)
    if milling:
        return milling["ae_mm"] * depth_mm * milling["fz_mm"] * milling["n_teeth"] * rpm / 1000.0
    return (PAPER_MRR_CM3_MIN * (depth_mm / PAPER_B_MM) * (rpm / PAPER_RPM)
            * (feed_mm_rev / PAPER_FEED_MM_REV))


def stability_margin(b_lim: float, b: float) -> float:
    return float(b_lim / b) if b > 0 else float("inf")


def safe_depth(b_lim: float, fraction: float = SAFETY_FRACTION) -> float:
    return fraction * b_lim


def best_mrr(rpm_grid: np.ndarray, blim_mm: np.ndarray, rpm_cap: float,
             fraction: float = SAFETY_FRACTION, milling: dict | None = None,
             feed_mm_rev: float = PAPER_FEED_MM_REV):
    """Return (rpm, safe depth [mm], MRR [cm^3/min]) maximising MRR for N <= cap."""
    mask = rpm_grid <= rpm_cap + 1e-9
    if not mask.any():
        return float("nan"), float("nan"), float("nan")
    q = mrr_cm3_min(rpm_grid[mask], fraction * blim_mm[mask], milling, feed_mm_rev)
    i = int(np.argmax(q))
    return float(rpm_grid[mask][i]), float(fraction * blim_mm[mask][i]), float(q[i])


def best_speed(rpm_grid: np.ndarray, blim: np.ndarray,
               around_rpm: float | None = None, window: float = 0.3):
    """Speed with the largest stable depth (lobe peak), optionally within +/- window."""
    mask = np.ones_like(rpm_grid, dtype=bool)
    if around_rpm is not None:
        mask = (rpm_grid >= around_rpm * (1 - window)) & (rpm_grid <= around_rpm * (1 + window))
        if not mask.any():
            mask[:] = True
    i = np.nonzero(mask)[0][int(np.argmax(blim[mask]))]
    return float(rpm_grid[i]), float(blim[i])
