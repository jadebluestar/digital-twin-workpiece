"""
tests/test_model.py — validation of the mathematical implementation.

Run:  python -m pytest -q        (from the project folder)

Because the project PDF numerical cases were not available, these tests check
(a) textbook closed-form results the model must reproduce exactly and
(b) internal consistency between the three independent solution paths:
    eigenvalues  <->  D-subdivision boundary  <->  time-domain simulation.
Project-specific numerical cases are compared with validation/validate.py.
"""
import math
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.parameters import (DEFAULT_SETTINGS, DEFAULT_INPUTS, MATERIALS,  # noqa: E402
                               STIFFNESS_MODELS, DAMPING_MODELS, PD_MODELS,
                               PROJECT_LIMITS_1000RPM_MM, PROJECT_FN, PROJECT_K,
                               PROJECT_CHATTER_CASE, PROJECT_MRR_CAP1500)
from core.tool_model import build_tool, first_mode_shape, ld_ratio  # noqa: E402
from core.chatter_model import (build_system, milling_force_factor,  # noqa: E402
                                milling_directional_factors)
from core.dynamics import (receptance, oriented_dynamic_stiffness,  # noqa: E402
                           min_dynamic_stiffness, dynamic_stiffness)
from core.eigenvalue_analysis import rightmost_eigenvalue, char_eq  # noqa: E402
from core.stability import critical_depth, classical_blim, classical_lobes  # noqa: E402
from core.vibration import simulate, dominant_frequency, envelope_growth_rate  # noqa: E402
from core.analysis import run_analysis  # noqa: E402
from visualization.cad_loader import load_mesh, CADError  # noqa: E402

S = DEFAULT_SETTINGS                                   # project data model
S_NOPD = S.with_updates(pd_model="Off")
S_EB = S.with_updates(stiffness_model=STIFFNESS_MODELS[1],   # Euler-Bernoulli + custom zeta
                      damping_model=DAMPING_MODELS[1], zeta_solid=0.02,
                      zeta_modified=0.06, modified_bore_ratio=0.4)
S_LIT = S.with_updates(pd_model=PD_MODELS[1])           # literature process damping


# ------------------------------------------------------------------ tool model
def test_ld_ratio():
    assert ld_ratio(120, 20) == pytest.approx(6.0)


def test_cantilever_stiffness_and_frequency():
    t = build_tool("Solid", 120, 20, S_EB)
    E, rho = MATERIALS[S_EB.material]
    I = math.pi * 0.02**4 / 64
    assert t.k == pytest.approx(3 * E * I / 0.12**3, rel=1e-12)
    A = math.pi * 0.02**2 / 4
    wn = 1.8751040687**2 * math.sqrt(E * I / (rho * A * 0.12**4))
    assert t.wn == pytest.approx(wn, rel=1e-12)
    # modal mass of first cantilever mode ~ 0.2427 * beam mass (k/wn^2)
    assert t.m / (rho * A * 0.12) == pytest.approx(0.2427, abs=2e-3)


def test_frequency_scales_with_LD():
    """f_n ~ D / L^2  (same material, solid section)."""
    a = build_tool("Solid", 100, 20, S_EB).fn
    b = build_tool("Solid", 200, 20, S_EB).fn
    assert a / b == pytest.approx(4.0, rel=1e-9)


def test_mode_shape_tip_normalised():
    assert first_mode_shape(1.0) == pytest.approx(1.0)
    assert first_mode_shape(0.0) == pytest.approx(0.0, abs=1e-12)


def test_modified_tool_hollow():
    s = build_tool("Solid", 120, 20, S_EB)
    m = build_tool("Modified", 120, 20, S_EB)
    assert m.k < s.k and m.fn > s.fn            # hollow: lighter, slightly softer
    assert m.zeta == S_EB.zeta_modified


# ------------------------------------------------------------------ project data
@pytest.mark.parametrize("ld", [4, 8])
def test_project_fn_and_k(ld):
    t = build_tool("Solid", ld * 25, 25, S)
    assert t.fn == pytest.approx(PROJECT_FN[ld], rel=1e-9)
    assert t.k == pytest.approx(PROJECT_K[ld], rel=0.03)     # PDF rounds 1.536 -> 1.5


def test_project_zeta_table_used():
    assert build_tool("Solid", 125, 25, S).zeta == 0.001
    assert build_tool("Modified", 200, 25, S).zeta == 0.07


def test_project_process_damping_values():
    t = build_tool("Solid", 100, 25, S)
    assert build_system("Boring", t, 500, S).c_p0 == pytest.approx(59.0)
    assert build_system("Boring", t, 2000, S).c_p0 == pytest.approx(15.0, abs=0.3)


@pytest.mark.parametrize("key", list(PROJECT_LIMITS_1000RPM_MM))
def test_project_limits_1000rpm(key):
    tt, ld = key
    t = build_tool(tt, ld * 25, 25, S)
    b = critical_depth(build_system("Boring", t, 1000, S), 0.02).b_lim * 1e3
    assert b == pytest.approx(PROJECT_LIMITS_1000RPM_MM[key], rel=0.05)


def test_project_chatter_frequency_646Hz():
    cc = PROJECT_CHATTER_CASE
    t = build_tool(cc["tool"], cc["ld"] * 25, 25, S)
    sys = build_system("Boring", t, cc["rpm"], S)
    e = rightmost_eigenvalue(sys, cc["depth_mm"] * 1e-3)
    assert not e.stable
    assert e.freq_hz == pytest.approx(cc["f_eig_hz"], rel=0.01)


def test_project_mrr_ld4_solid():
    from core.optimization import best_mrr
    from core.stability import stability_lobes
    t = build_tool("Solid", 100, 25, S)
    rpm = np.linspace(500, 1500, 401)
    bl, _ = stability_lobes("Boring", t, S, rpm)
    assert best_mrr(rpm, bl * 1e3, 1500)[2] == pytest.approx(PROJECT_MRR_CAP1500[("Solid", 4)],
                                                             rel=0.06)


# ------------------------------------------------------------------ dynamics
def test_oriented_dynamic_stiffness_matches_frf():
    t = build_tool("Solid", 120, 20, S)
    w = np.linspace(0.5 * t.wn, 1.5 * t.wn, 400001)
    G = receptance(w, t.m, t.c_s, t.k)
    k_or_num = 1 / (2 * np.max(-G.real))
    assert oriented_dynamic_stiffness(t.m, t.c_s, t.k) == pytest.approx(k_or_num, rel=1e-3)
    assert min_dynamic_stiffness(t.m, t.c_s, t.k) == pytest.approx(
        dynamic_stiffness(w, t.m, t.c_s, t.k).min(), rel=1e-6)


# ------------------------------------------------------------------ stability
def test_minimum_blim_equals_tlusty():
    """No process damping: global minimum of b_lim = 2 k zeta (1+zeta) / K_f."""
    t = build_tool("Solid", 120, 20, S)
    expected = oriented_dynamic_stiffness(t.m, t.c_s, t.k) / (S.Keff_boring * 1e6)
    bl = []
    for N in np.linspace(2000, 8000, 600):
        bl.append(critical_depth(build_system("Boring", t, N, S_NOPD), 0.01).b_lim)
    assert min(bl) == pytest.approx(expected, rel=2e-3)


def test_dsubdivision_equals_classical_formula():
    t = build_tool("Solid", 120, 20, S)
    for N in [700, 1500, 4321]:
        sys = build_system("Boring", t, N, S_NOPD)
        r = critical_depth(sys, 0.01)
        assert r.b_lim == pytest.approx(classical_blim(sys, r.w_c), rel=1e-8)
        # point lies on characteristic equation with lambda = i w
        h = char_eq(1j * r.w_c, sys.m, sys.c(r.b_lim), sys.k, sys.Lambda(r.b_lim), sys.T)
        assert abs(h) / sys.k < 1e-8


def test_classical_lobes_lie_on_boundary():
    t = build_tool("Solid", 120, 20, S)
    sys = build_system("Boring", t, 3000, S_NOPD)
    wn = np.sqrt(sys.k / sys.m)
    w = np.linspace(wn * 1.0001, wn * 1.6, 600)
    for rpm_l, b_l in classical_lobes(sys, 3, 1):
        for i in range(0, 600, 60):
            N, b = rpm_l[i], b_l[i]
            sysN = build_system("Boring", t, N, S_NOPD)
            # each lobe point is an imaginary-axis root lambda = i w ...
            h = char_eq(1j * w[i], sysN.m, sysN.c(b), sysN.k, sysN.Lambda(b), sysN.T)
            assert abs(h) / sysN.k < 1e-8
            # ... and the D-subdivision limit is the lower envelope of all lobes
            assert critical_depth(sysN, 0.05).b_lim <= b * (1 + 1e-6)


@pytest.mark.parametrize("process,tool,N,pd", [
    ("Boring", "Solid", 1000, False), ("Boring", "Solid", 3000, True),
    ("Boring", "Modified", 1500, True), ("Milling", "Solid", 4000, False),
    ("Milling", "Modified", 12000, True), ("Boring", "Solid", 400, True)])
def test_eigen_crosses_zero_at_dsubdivision_limit(process, tool, N, pd):
    s = S if pd else S_NOPD
    t = build_tool(tool, 120, 20, s)
    sys = build_system(process, t, N, s)
    r = critical_depth(sys, 0.05)
    assert not r.capped
    lo = rightmost_eigenvalue(sys, 0.97 * r.b_lim)
    hi = rightmost_eigenvalue(sys, 1.03 * r.b_lim)
    assert lo.growth_rate < 0 < hi.growth_rate
    on = rightmost_eigenvalue(sys, r.b_lim)
    assert abs(on.growth_rate) < 0.02 * t.wn * 1e-2       # ~ zero on the boundary
    assert on.freq_hz == pytest.approx(r.w_c / (2 * np.pi), rel=1e-3)


def test_process_damping_unconditional_stability_at_low_speed():
    """With c_p = C_pd b / V and Lambda = K b, g(w) > 0 for all w when
    C_pd w_n / (V K_eff) > 1, i.e. no stability boundary exists (model property)."""
    t = build_tool("Solid", 120, 20, S_EB)
    s = S_EB.with_updates(pd_model=PD_MODELS[1], C_pd=1e5, Keff_boring=2000.0)
    sys = build_system("Boring", t, 150, s)
    assert s.C_pd * t.wn / (sys.V * sys.K_eff) > 1
    assert critical_depth(sys, 0.05).capped
    assert rightmost_eigenvalue(sys, 0.02).stable


def test_process_damping_raises_low_speed_limit():
    t = build_tool("Solid", 120, 20, S)
    lo_pd = critical_depth(build_system("Boring", t, 500, S), 0.05).b_lim
    lo_no = critical_depth(build_system("Boring", t, 500, S_NOPD), 0.05).b_lim
    hi_pd = critical_depth(build_system("Boring", t, 20000, S), 0.05).b_lim
    hi_no = critical_depth(build_system("Boring", t, 20000, S_NOPD), 0.05).b_lim
    assert lo_pd > 1.5 * lo_no                    # strong effect at low cutting speed
    assert hi_pd == pytest.approx(hi_no, rel=0.15)  # weak at high speed


def test_milling_slotting_factor():
    s = S.with_updates(milling_mode="Slotting", radial_immersion=1.0, n_teeth=4, Kr=0.3)
    f, _, _ = milling_force_factor(s)
    assert f == pytest.approx(4 * 0.3 / 4, rel=1e-12)      # N_t K_r / 4
    axx, ayy = milling_directional_factors(0.3, 0, math.pi)
    assert axx == pytest.approx(-0.3 * math.pi) and ayy == pytest.approx(-0.3 * math.pi)


def test_milling_delay_is_tooth_period():
    t = build_tool("Solid", 60, 12, S)
    sys = build_system("Milling", t, 6000, S.with_updates(n_teeth=3))
    assert sys.T == pytest.approx(60 / (6000 * 3))


# ------------------------------------------------------------------ simulation
@pytest.mark.parametrize("factor", [0.85, 1.15])
def test_simulation_matches_eigenvalue(factor):
    t = build_tool("Solid", 120, 20, S)
    sys = build_system("Boring", t, 3000, S_NOPD)
    b = factor * critical_depth(sys, 0.01).b_lim
    e = rightmost_eigenvalue(sys, b)
    sim = simulate(sys, b, 1e-5, t.wn, max_duration=2.0, pts_per_period=60)
    g = envelope_growth_rate(sim.t, sim.x, max(sys.T, 5 / e.freq_hz))
    assert np.sign(g) == np.sign(e.growth_rate)
    assert g == pytest.approx(e.growth_rate, rel=0.15)
    assert dominant_frequency(sim.a, sim.h) == pytest.approx(e.freq_hz, rel=5e-3)


def test_full_analysis_default_case_runs():
    r = run_analysis(DEFAULT_INPUTS, S)
    assert r.boundary_agrees
    assert np.isfinite(r.eig.growth_rate)
    assert r.stable == (r.inputs["depth_mm"] * 1e-3 < r.b_lim)
    assert len(r.sld_curves) == 2


def test_cad_loader_ascii_stl_and_fallback():
    stl = b"""solid t
facet normal 0 0 1
 outer loop
  vertex 0 0 0
  vertex 1 0 0
  vertex 0 1 0
 endloop
endfacet
endsolid t"""
    v, f = load_mesh("a.stl", stl)
    assert v.shape == (3, 3) and f.shape == (1, 3)
    v, f = load_mesh("a.obj", b"v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\nf 1 2 3 4\n")
    assert f.shape == (2, 3)
    with pytest.raises(CADError):
        load_mesh("a.step", b"ISO-10303-21;")
    with pytest.raises(CADError):
        load_mesh("bad.stl", b"garbage")


def test_ld_input_equivalent_to_overhang():
    """GUI inputs: overhang given as L/D, D assumed (25 mm) -> L = L/D * D."""
    from core.analysis import normalize_inputs
    a = normalize_inputs(dict(process="Boring", tool_type="Solid", rpm=1000, depth_mm=0.8, ld=6), S)
    assert a["diameter_mm"] == S.tool_diameter_mm == 25.0
    assert a["overhang_mm"] == pytest.approx(150.0)
    r = run_analysis(dict(process="Boring", tool_type="Solid", rpm=1000, depth_mm=0.8, ld=6), S,
                     compare_tools=False)
    assert r.tool.L_over_D == pytest.approx(6.0)
    assert r.b_lim * 1e3 == pytest.approx(PROJECT_LIMITS_1000RPM_MM[("Solid", 6)], rel=0.05)


# ------------------------------------------------------------------ semi-discretization
def test_sdm_matrix_and_determinant_form_identical():
    """eig(D) of the full (n+2)x(n+2) SDM matrix == 2x2 determinant form."""
    from core.semi_discretization import sdm_eigen, sdm_eigen_matrix
    t = build_tool("Modified", 175, 25, S)
    sys = build_system("Boring", t, 1000, S)
    for n in (400, 800):
        a = sdm_eigen_matrix(sys, 1.2e-3, n).lam
        f = sdm_eigen(sys, 1.2e-3, n).lam
        assert abs(a - f) < 1e-6


@pytest.mark.parametrize("process,tool,ld,N,b_mm", [
    ("Boring", "Modified", 7, 1000, 1.2), ("Boring", "Modified", 7, 1000, 1.0),
    ("Boring", "Solid", 4, 500, 2.2), ("Boring", "Solid", 8, 2500, 0.3),
    ("Milling", "Solid", 4, 3000, 0.2)])
def test_sdm_matches_exact_eigenvalue(process, tool, ld, N, b_mm):
    from core.semi_discretization import sdm_eigen
    t = build_tool(tool, ld * 25, 25, S)
    sys = build_system(process, t, N, S)
    e = rightmost_eigenvalue(sys, b_mm * 1e-3)
    r = sdm_eigen(sys, b_mm * 1e-3)
    assert r.stable == e.stable
    assert r.growth_rate == pytest.approx(e.growth_rate, abs=0.01)
    assert r.freq_hz == pytest.approx(e.freq_hz, rel=1e-5)
    assert r.mu_max == pytest.approx(np.exp(e.growth_rate * sys.T), rel=1e-3)


def test_sdm_floquet_multiplier_one_on_boundary():
    from core.semi_discretization import sdm_eigen
    t = build_tool("Modified", 175, 25, S)
    sys = build_system("Boring", t, 1000, S)
    bl = critical_depth(sys, 0.02).b_lim
    assert sdm_eigen(sys, 0.99 * bl).mu_max < 1 < sdm_eigen(sys, 1.01 * bl).mu_max
    assert sdm_eigen(sys, bl).mu_max == pytest.approx(1.0, abs=1e-3)


def test_sdm_too_few_steps_is_inaccurate():
    """Documents why n must be large: n = 200 gives the wrong verdict for 1.2 mm."""
    from core.semi_discretization import sdm_eigen_matrix
    t = build_tool("Modified", 175, 25, S)
    sys = build_system("Boring", t, 1000, S)
    assert sdm_eigen_matrix(sys, 1.2e-3, 200).stable          # wrong (exact: chatter)
    assert not sdm_eigen_matrix(sys, 1.2e-3, 1500).stable     # right


# ------------------------------------------------------------------ Version 3: materials and feed
def test_material_database_matches_paper_table1():
    from config.materials import TOOL_MATERIALS, REFERENCE_ONLY, VERIFY
    m = TOOL_MATERIALS
    assert (m["AISI 4340 Steel"].density, m["AISI 4340 Steel"].youngs_modulus) == (7850.0, 209.0)
    assert (m["Solid Carbide (Tungsten Carbide)"].density, m["Solid Carbide (Tungsten Carbide)"].youngs_modulus) == (15800.0, 555.0)
    assert (m["Aluminium"].density, m["Aluminium"].youngs_modulus) == (2710.0, 70.0)
    assert REFERENCE_ONLY["PU Rubber"].density == 31.9          # copied unchanged ...
    assert VERIFY in REFERENCE_ONLY["PU Rubber"].flag             # ... and flagged


def test_reference_material_keeps_project_values():
    """AISI 4340 = the bar of the ANSYS data: f_n and k unchanged by the material link."""
    t = build_tool("Solid", 100, 25, S, material="AISI 4340 Steel")
    assert t.fn == pytest.approx(1760.0, rel=1e-12)
    assert t.k == pytest.approx(11.8e6, rel=0.01)


@pytest.mark.parametrize("name", ["Solid Carbide (Tungsten Carbide)", "Aluminium"])
def test_material_changes_mass_frequency_stiffness(name):
    """m ~ rho, f_n ~ sqrt(E/rho), k = m w_n^2 ~ E (same geometry)."""
    from config.materials import TOOL_MATERIALS
    ref = TOOL_MATERIALS["AISI 4340 Steel"]
    mat = TOOL_MATERIALS[name]
    a = build_tool("Solid", 175, 25, S, material="AISI 4340 Steel")
    b = build_tool("Solid", 175, 25, S, material=name)
    assert b.m / a.m == pytest.approx(mat.density / ref.density, rel=1e-12)
    assert b.fn / a.fn == pytest.approx(np.sqrt((mat.youngs_modulus / mat.density)
                                                / (ref.youngs_modulus / ref.density)), rel=1e-12)
    assert b.k / a.k == pytest.approx(mat.youngs_modulus / ref.youngs_modulus, rel=1e-12)


def test_selected_material_reaches_results():
    base = dict(process="Boring", tool_type="Modified", rpm=1000.0, depth_mm=1.2,
                overhang_mm=175.0, diameter_mm=25.0, feed=0.2)
    r1 = run_analysis({**base, "tool_material": "AISI 4340 Steel"}, S, compare_tools=False)
    r2 = run_analysis({**base, "tool_material": "Solid Carbide (Tungsten Carbide)"}, S, compare_tools=False)
    assert r2.tool.rho == 15800.0 and r1.tool.rho == 7850.0
    assert r2.b_lim > r1.b_lim and r2.eig.freq_hz > r1.eig.freq_hz
    assert r1.b_lim * 1e3 == pytest.approx(1.11, rel=0.02)       # PDF table, L/D 7 modified


def test_feed_changes_mrr_not_stability():
    base = dict(process="Boring", tool_type="Solid", rpm=1000.0, depth_mm=0.8,
                overhang_mm=175.0, diameter_mm=25.0, tool_material="AISI 4340 Steel")
    a = run_analysis({**base, "feed": 0.2}, S, compare_tools=False)
    b = run_analysis({**base, "feed": 0.1}, S, compare_tools=False)
    assert a.mrr_now == pytest.approx(13.0)                       # paper's cut
    assert b.mrr_now == pytest.approx(6.5)
    assert a.b_lim == b.b_lim
    assert any("Feed" in n for n in b.notes)
