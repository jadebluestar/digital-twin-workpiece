"""
validation/validate.py — compare the implementation with the numbers printed in
the project PDF ("Chatter in Slender Tools: Project Progress in Simple Words").

Run from the project folder:   python validation/validate.py

Every check prints PASS, or "VALIDATION DIFFERENCE" with the responsible
parameter/equation.  Results are also written to validation/validation_report.csv.
"""
from __future__ import annotations

import csv
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config.parameters import (DEFAULT_SETTINGS as S, PROJECT_FN, PROJECT_K,  # noqa: E402
                               PROJECT_LIMITS_1000RPM_MM, PROJECT_FIT_A_C,
                               PROJECT_CHATTER_CASE, PROJECT_NO_PD_LD4, PROJECT_ZETA,
                               PAPER_CUT_DEPTH_MM, PROJECT_MRR_CAP1500)
from core.tool_model import build_tool  # noqa: E402
from core.chatter_model import build_system  # noqa: E402
from core.stability import critical_depth, stability_lobes  # noqa: E402
from core.eigenvalue_analysis import rightmost_eigenvalue  # noqa: E402
from core.vibration import simulate, dominant_frequency  # noqa: E402
from core.optimization import best_mrr  # noqa: E402

D = 25.0
rows = []
# PDF p.3 column "Paper's 0.8 mm cut" (L/D 7 solid "just stable", L/D 8 modified "just stable")
PAPER_CUT_VERDICT = {("Solid", 4): True, ("Modified", 4): True, ("Solid", 5): False,
                     ("Modified", 5): True, ("Solid", 6): True, ("Modified", 6): True,
                     ("Solid", 7): True, ("Modified", 7): True, ("Solid", 8): False,
                     ("Modified", 8): True}


def check(name, source, expected, got, tol, unit, cause=""):
    rel = (got - expected) / expected if expected else float("nan")
    ok = abs(rel) <= tol
    rows.append(dict(check=name, source=source, expected=round(expected, 4),
                     implementation=round(got, 4),
                     unit=unit, difference_pct=round(100 * rel, 2), tolerance_pct=100 * tol,
                     status="PASS" if ok else "VALIDATION DIFFERENCE",
                     responsible=("" if ok else cause)))


def main():
    # 1. natural frequency and stiffness end points --------------------------------
    for ld in (4, 8):
        t = build_tool("Solid", ld * D, D, S)
        check(f"f_n, L/D {ld}", "PDF p.1", PROJECT_FN[ld], t.fn, 0.005, "Hz")
        check(f"k, L/D {ld}", "PDF p.1", PROJECT_K[ld] / 1e6, t.k / 1e6, 0.05, "MN/m",
              "k from m = 0.2504*rho*A*L and the ANSYS f_n; PDF value is rounded (1.5)")
    # 2. L/D
    t = build_tool("Solid", 175, 25, S)
    check("L/D = L/D for 175/25 mm", "definition", 7.0, t.L_over_D, 1e-9, "-")
    # 3. process damping
    for N, cp in ((500, 59.0), (2000, 15.0)):
        sysN = build_system("Boring", t, N, S)
        check(f"process damping c_p at {N} rpm", "PDF p.2", cp, sysN.c_p0, 0.03, "N s/m",
              "PDF rounds 14.75 to 15")
    # 4. stability limits at 1000 rpm (table) --------------------------------------
    for (tt, ld), v in PROJECT_LIMITS_1000RPM_MM.items():
        tool = build_tool(tt, ld * D, D, S)
        b = critical_depth(build_system("Boring", tool, 1000, S), 0.02).b_lim * 1e3
        check(f"b_lim 1000 rpm, L/D {ld} {tt}", "PDF p.3 table", v, b, 0.05, "mm",
              "f_n for L/D 5-7 interpolated (ANSYS values not printed); K_eff calibrated")
        # verdict for the paper's 0.8 mm cut
        e = rightmost_eigenvalue(build_system("Boring", tool, 1000, S), PAPER_CUT_DEPTH_MM * 1e-3)
        exp_stable = PAPER_CUT_VERDICT[(tt, ld)]
        rows.append(dict(check=f"0.8 mm cut verdict, L/D {ld} {tt}", source="PDF p.3 table",
                         expected="stable" if exp_stable else "chatter",
                         implementation="stable" if e.stable else "chatter", unit="",
                         difference_pct="", tolerance_pct="",
                         status="PASS" if exp_stable == e.stable else "VALIDATION DIFFERENCE",
                         responsible="" if exp_stable == e.stable else
                         "limit within a few % of 0.8 mm (inputs rounded in PDF)"))
    # 5. Figure 2 fits b = a + c/(N/1000), 500-2500 rpm -----------------------------
    rpm = np.linspace(500, 2500, 801)
    for (tt, ld), (a, c) in PROJECT_FIT_A_C.items():
        tool = build_tool(tt, ld * D, D, S)
        bl, _ = stability_lobes("Boring", tool, S, rpm)
        X = np.vstack([np.ones_like(rpm), 1000.0 / rpm]).T
        (a_f, c_f), *_ = np.linalg.lstsq(X, bl * 1e3, rcond=None)
        for N in (500, 1500, 2500):
            exp_b = a + c * 1000 / N
            got_b = a_f + c_f * 1000 / N
            check(f"Fig.2 fitted SLD at {N} rpm, L/D {ld} {tt}", "PDF Fig. 2", exp_b, got_b, 0.10,
                  "mm", "zeta table / interpolated f_n for this L/D")
    # 5b. Objective 3: best safe MRR, speed cap 1500 rpm (80 % of limit) ------------
    rpm_o = np.linspace(500, 1500, 1001)
    for (tt, ld), v in PROJECT_MRR_CAP1500.items():
        tool = build_tool(tt, ld * D, D, S)
        bl, _ = stability_lobes("Boring", tool, S, rpm_o)
        _, _, q = best_mrr(rpm_o, bl * 1e3, 1500.0)
        check(f"best safe MRR (cap 1500 rpm), L/D {ld} {tt}", "PDF p.5 table", v, q, 0.06,
              "cm3/min", "follows the b_lim difference for this L/D")
    # 6. no-process-damping limit, L/D 4 -------------------------------------------
    s0 = S.with_updates(pd_model="Off")
    tool = build_tool("Solid", 100, D, s0)
    bl, _ = stability_lobes("Boring", tool, s0, np.linspace(500, 2500, 801))
    check("boring b_lim without PD, L/D 4 solid (min)", "PDF p.4", PROJECT_NO_PD_LD4["boring_mm"],
          bl.min() * 1e3, 0.05, "mm")
    bl, _ = stability_lobes("Milling", tool, s0, np.linspace(800, 4000, 801))
    check("milling slotting b_lim without PD, L/D 4 solid (min)", "PDF p.4 (calibration target)",
          PROJECT_NO_PD_LD4["milling_mm"], bl.min() * 1e3, 0.05, "mm")
    # 7. chatter frequency case (eigenvalue and virtual accelerometer) ---------------
    cc = PROJECT_CHATTER_CASE
    tool = build_tool(cc["tool"], cc["ld"] * D, D, S)
    sysc = build_system("Boring", tool, cc["rpm"], S)
    e = rightmost_eigenvalue(sysc, cc["depth_mm"] * 1e-3)
    check("chatter frequency (eigenvalue), L/D 7 mod, 1.2 mm", "PDF p.4", cc["f_eig_hz"],
          e.freq_hz, 0.03, "Hz", "f_n of L/D 7 interpolated (ANSYS value not printed)")
    sim = simulate(sysc, cc["depth_mm"] * 1e-3, 1e-5, tool.wn, max_duration=2.0)
    check("chatter frequency (virtual accelerometer FFT)", "PDF p.4", cc["f_fft_hz"],
          dominant_frequency(sim.a, sim.h), 0.03, "Hz", "f_n of L/D 7 interpolated")
    rows.append(dict(check="1.2 mm, L/D 7 mod verdict (b_lim 1.11 mm)", source="PDF p.3/p.4",
                     expected="chatter", implementation="stable" if e.stable else "chatter",
                     unit="", difference_pct="", tolerance_pct="",
                     status="PASS" if not e.stable else "VALIDATION DIFFERENCE", responsible=""))

    # report ---------------------------------------------------------------------
    out = os.path.join(ROOT, "validation", "validation_report.csv")
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    n_pass = sum(r["status"] == "PASS" for r in rows)
    for r in rows:
        flag = "PASS " if r["status"] == "PASS" else "VALIDATION DIFFERENCE"
        print(f"{flag:22s} {r['check']:58s} expected {r['expected']!s:>8} got "
              f"{r['implementation']!s:>9} {r['unit']:6s} {r['difference_pct']!s:>7}%  "
              f"{r['responsible']}")
    print(f"\n{n_pass}/{len(rows)} checks PASS. Report: {out}")
    return n_pass, len(rows)


if __name__ == "__main__":
    main()
