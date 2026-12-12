"""
core/analysis.py
================

Orchestrates one complete Digital-Twin analysis run:

  inputs (process, tool type, N, b, L, D)  +  ModelSettings
     -> tool modal model (tool_model)
     -> DDE coefficients (chatter_model)
     -> rightmost eigenvalue at the operating point (eigenvalue_analysis)
     -> stability limit b_lim(N) by D-subdivision (stability)
     -> SLD curves (stability)
     -> time response + virtual accelerometer + FFT (vibration)
     -> recommendations (optimization)

Everything returned is computed - nothing is a placeholder.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import numpy as np

from config.parameters import ModelSettings
from core import dynamics
from core.tool_model import build_tool, ToolProperties
from core.chatter_model import build_system, milling_force_factor, ChatterSystem
from core.eigenvalue_analysis import rightmost_eigenvalue, EigenResult
from core.semi_discretization import sdm_eigen, SDMResult
from config.parameters import EIGEN_METHODS
from core.stability import critical_depth, stability_lobes
from core.vibration import simulate, spectrum, dominant_frequency, envelope_growth_rate, SimResult
from core.optimization import best_speed, best_mrr, mrr_cm3_min, SAFETY_FRACTION


@dataclass
class AnalysisResult:
    inputs: dict
    tool: ToolProperties
    system: ChatterSystem
    eig: EigenResult             # primary eigenvalue result (method chosen in settings)
    eig_other: EigenResult       # the other method, as an independent check
    sdm: SDMResult               # semi-discretization details (n, dt, P, R, |mu|)
    b_lim: float                 # [m] at the operating speed (inf if above cap)
    b_lim_capped: bool
    f_chatter_boundary: float    # [Hz] chatter frequency on the boundary at N
    stable: bool
    boundary_agrees: bool        # eigen verdict == (b < b_lim)
    c_total: float
    c_p: float
    k_dyn_min: float
    k_oriented: float
    k_dyn_chatter: float
    sim: SimResult
    sim_growth: float
    sim_freq: float
    fft_f: np.ndarray
    fft_amp: np.ndarray
    fft_acc_amp: np.ndarray
    sld_rpm: np.ndarray
    sld_curves: dict = field(default_factory=dict)   # label -> (b_lim[m], f_c[Hz])
    best_rpm: float = float("nan")
    best_blim: float = float("nan")
    milling_info: dict = field(default_factory=dict)
    mrr_now: float = float("nan")                    # [cm^3/min] at the operating point
    mrr_opt: dict = field(default_factory=dict)      # cap rpm -> (rpm, safe depth mm, MRR)
    notes: list = field(default_factory=list)


def sld_curves(process: str, tool_type: str, overhang_mm: float, diameter_mm: float,
               s: ModelSettings, rpm_grid: np.ndarray,
               compare_tools: bool = True, extra_ld: tuple = ()) -> dict:
    """Compute SLD curves: selected tool, the other tool, and extra L/D values."""
    curves = {}
    types = ["Solid", "Modified"] if compare_tools else [tool_type]
    ld_now = overhang_mm / diameter_mm
    for tt in types:
        tool = build_tool(tt, overhang_mm, diameter_mm, s)
        curves[f"{tt} tool, L/D = {ld_now:.2f}"] = stability_lobes(process, tool, s, rpm_grid)
    for ld in extra_ld:
        if abs(ld - ld_now) < 1e-6:
            continue
        tool = build_tool(tool_type, ld * diameter_mm, diameter_mm, s)
        curves[f"{tool_type} tool, L/D = {ld:.2f}"] = stability_lobes(process, tool, s, rpm_grid)
    return curves


def normalize_inputs(inputs: dict, s: ModelSettings) -> dict:
    """Complete the Digital-Twin inputs.

    User inputs (Version 3): process, tool_type, rpm, depth_mm, overhang_mm,
    diameter_mm, tool_material, feed.
    Derived: L/D = overhang / diameter (project definition).
    Also accepted: "ld" instead of overhang_mm (overhang = ld * D).
    Missing tool_material / feed fall back to the project values.

    Version 4: tool_type is no longer a GUI input; when it is absent the internal
    tool type (config.parameters.INTERNAL_TOOL_TYPE) is used.  insert_material is
    stored for guidance and export only - it does not enter the chatter model.
    """
    from config.parameters import DEFAULT_FEED, INTERNAL_TOOL_TYPE
    from config.inserts import DEFAULT_INSERT_MATERIAL, get_insert_material
    from config.materials import get_tool_material, require_model_data, resolve_material_name
    out = dict(inputs)
    out["tool_material"] = resolve_material_name(out.get("tool_material", s.material))
    # damping-ratio data set: the material's damping configuration (all bars use the
    # project's existing one, INTERNAL_TOOL_TYPE); an explicit tool_type still wins
    out.setdefault("tool_type", get_tool_material(out["tool_material"]).damping
                   or INTERNAL_TOOL_TYPE)
    out.setdefault("insert_material", DEFAULT_INSERT_MATERIAL)
    get_insert_material(out["insert_material"])          # validate the name
    if "overhang_mm" not in out and "ld" in out:
        D = float(out.get("diameter_mm", s.tool_diameter_mm))
        out["diameter_mm"] = D
        out["overhang_mm"] = float(out["ld"]) * D
    out["ld"] = float(out["overhang_mm"]) / float(out["diameter_mm"])
    # a material without the required properties is refused with a short
    # explanation instead of being evaluated with substitute values
    require_model_data(out["tool_material"])
    out.setdefault("feed", DEFAULT_FEED[out["process"]])
    return out


def settings_for(inputs: dict, s: ModelSettings) -> ModelSettings:
    """Settings with the user's tool material, so it reaches every calculation
    (operating point, SLD curves, optimisation, eigenvalue map)."""
    return s.with_updates(material=inputs["tool_material"])


def run_analysis(inputs: dict, s: ModelSettings, compare_tools: bool = True,
                 extra_ld: tuple = ()) -> AnalysisResult:
    inputs = normalize_inputs(inputs, s)
    s = settings_for(inputs, s)            # selected tool material -> whole pipeline
    process = inputs["process"]
    tool_type = inputs["tool_type"]
    rpm = float(inputs["rpm"])
    b = float(inputs["depth_mm"]) * 1e-3
    notes = []
    from config.parameters import (PROJECT_LD_RANGE, DEFAULT_FEED, FEED_UNITS,
                                   REFERENCE_TOOL_MATERIAL, MATERIALS)
    feed = float(inputs["feed"])
    if abs(feed - DEFAULT_FEED[process]) > 1e-9:
        notes.append(f"Feed {feed:g} {FEED_UNITS[process]} changes the material removal rate only. "
                     f"The cutting gain was calibrated at {DEFAULT_FEED[process]:g} {FEED_UNITS[process]}; "
                     "its dependence on feed is INFORMATION MISSING FROM SOURCE, so the stability "
                     "results are those of the calibration feed.")
    if MATERIALS[inputs["tool_material"]] != MATERIALS[REFERENCE_TOOL_MATERIAL]:
        notes.append(f"Tool material {inputs['tool_material']}: natural frequency scaled from the "
                     "AISI 4340 ANSYS values by sqrt(E/rho); damping ratios are the measured "
                     "steel-tool values (for this material: INFORMATION MISSING FROM SOURCE).")
    if not (PROJECT_LD_RANGE[0] <= inputs["ld"] <= PROJECT_LD_RANGE[1]):
        notes.append(f"L/D = {inputs['ld']:g} is outside the project data range 4-8: natural "
                     "frequency is extrapolated and damping ratio clamped to the nearest end.")

    tool = build_tool(tool_type, inputs["overhang_mm"], inputs["diameter_mm"], s)
    sys = build_system(process, tool, rpm, s)

    milling_info = {}
    if process == "Milling":
        factor, direction, warn = milling_force_factor(s)
        milling_info = dict(force_factor=factor, direction=direction,
                            tooth_passing_hz=1.0 / sys.T)
        if warn:
            notes.append(warn)

    # --- eigenvalue analysis at the operating point --------------------------
    sdm = sdm_eigen(sys, b)
    eig_sdm = EigenResult(lam=sdm.lam, growth_rate=sdm.growth_rate, freq_hz=sdm.freq_hz,
                          stable=sdm.stable, residual=0.0, spectrum=sdm.spectrum)
    eig_spec = rightmost_eigenvalue(sys, b)
    if s.eigen_method == EIGEN_METHODS[0]:
        eig, eig_other = eig_sdm, eig_spec
    else:
        eig, eig_other = eig_spec, eig_sdm

    # --- stability limit at this speed (D-subdivision) ---------------------------
    b_cap = s.sld_depth_cap_mm * 1e-3
    lim = critical_depth(sys, max(b_cap, 2 * b))
    boundary_stable = (b < lim.b_lim) if not lim.capped else True
    agrees = boundary_stable == eig.stable
    if not agrees:
        notes.append("Eigenvalue verdict and D-subdivision boundary disagree "
                     "(operating point extremely close to the boundary).")

    # --- dynamic stiffness --------------------------------------------------------
    c_tot = sys.c(b)
    c_p = c_tot - sys.c_s
    # frequency-dependent dynamic stiffness with the total damping at this speed/depth
    k_dyn_min = dynamics.min_dynamic_stiffness(sys.m, c_tot, sys.k)
    k_or = dynamics.oriented_dynamic_stiffness(sys.m, c_tot, sys.k)
    k_dyn_chatter = float(dynamics.dynamic_stiffness(2 * np.pi * eig.freq_hz, sys.m, c_tot, sys.k))

    # --- time domain + virtual accelerometer ---------------------------------
    sim = simulate(sys, b, s.x0_um * 1e-6, tool.wn,
                   max_duration=s.sim_max_duration,
                   pts_per_period=s.sim_points_per_period)
    win = max(sys.T, 5.0 / max(eig.freq_hz, 1e-9))
    sim_growth = envelope_growth_rate(sim.t, sim.x, win)
    f, amp = spectrum(sim.x, sim.h)
    _, amp_a = spectrum(sim.a, sim.h)
    sim_freq = dominant_frequency(sim.a, sim.h)
    if sim.stopped_early:
        notes.append("Time simulation stopped early: amplitude grew > 10^4 x initial "
                     "disturbance (linear model, unbounded chatter growth).")

    # --- SLD ----------------------------------------------------------------------
    # SLD range from settings, widened if needed so the operating point is visible
    lo0, hi0 = ((s.sld_mill_rpm_min, s.sld_mill_rpm_max) if process == "Milling"
                else (s.sld_rpm_min, s.sld_rpm_max))
    r_lo = min(lo0, 0.8 * rpm)
    r_hi = max(hi0, 1.25 * rpm)
    if r_hi > hi0:
        notes.append(f"SLD speed range extended to {r_hi:.0f} rpm to include the operating point.")
    rpm_grid = np.linspace(r_lo, r_hi, int(s.sld_points))
    curves = sld_curves(process, tool_type, inputs["overhang_mm"], inputs["diameter_mm"],
                        s, rpm_grid, compare_tools, extra_ld)
    sel_key = f"{tool_type} tool, L/D = {tool.L_over_D:.2f}"
    best_rpm, best_b = best_speed(rpm_grid, curves[sel_key][0], around_rpm=rpm)

    # --- Objective 3: best safe MRR (80 % of b_lim) for three speed caps -------------
    mill = None
    if process == "Milling":
        mill = dict(ae_mm=s.radial_immersion * inputs["diameter_mm"], fz_mm=feed,
                    n_teeth=int(s.n_teeth))
    mrr_opt = {}
    caps = (2000.0, 3000.0, 4000.0) if process == "Milling" else (1000.0, 1500.0, 2000.0)
    for cap in caps:
        grid = np.linspace(min(lo0, cap * 0.5), cap, 801)
        bl_cap, _ = stability_lobes(process, tool, s, grid)
        mrr_opt[cap] = best_mrr(grid, bl_cap * 1e3, cap, SAFETY_FRACTION, mill, feed)
    mrr_now = float(mrr_cm3_min(rpm, b * 1e3, mill, feed))

    return AnalysisResult(
        inputs=dict(inputs), tool=tool, system=sys, eig=eig, eig_other=eig_other, sdm=sdm,
        b_lim=lim.b_lim, b_lim_capped=lim.capped,
        f_chatter_boundary=lim.w_c / (2 * np.pi) if not lim.capped else float("nan"),
        stable=eig.stable, boundary_agrees=agrees,
        c_total=c_tot, c_p=c_p, k_dyn_min=k_dyn_min, k_oriented=k_or,
        k_dyn_chatter=k_dyn_chatter,
        sim=sim, sim_growth=sim_growth, sim_freq=sim_freq,
        fft_f=f, fft_amp=amp, fft_acc_amp=amp_a,
        sld_rpm=rpm_grid, sld_curves=curves, best_rpm=best_rpm, best_blim=best_b,
        milling_info=milling_info, mrr_now=mrr_now, mrr_opt=mrr_opt, notes=notes)


def display_curve_label(key: str) -> str:
    """SLD curve label for display: drops the internal tool type.

    "Modified tool, L/D = 7.00" -> "L/D = 7.00" (Version 4: the tool type is not
    shown in the GUI).
    """
    return key.split(" tool, ", 1)[1] if " tool, " in key else key


def display_curves(curves: dict) -> dict:
    """SLD curves keyed by their display label (order kept)."""
    return {display_curve_label(k): v for k, v in curves.items()}


def growth_rate_map(process: str, tool: ToolProperties, s: ModelSettings,
                    rpm_vals: np.ndarray, depth_vals_m: np.ndarray) -> np.ndarray:
    """Re(lambda_rightmost) on a (depth x rpm) grid - eigenvalue-based SLD check."""
    out = np.empty((depth_vals_m.size, rpm_vals.size))
    for j, N in enumerate(rpm_vals):
        sys = build_system(process, tool, float(N), s)
        for i, b in enumerate(depth_vals_m):
            if s.eigen_method == EIGEN_METHODS[0]:
                out[i, j] = sdm_eigen(sys, float(b)).growth_rate
            else:
                out[i, j] = rightmost_eigenvalue(sys, float(b), n_cheb=24).growth_rate
    return out


def summary_dict(r: AnalysisResult) -> dict:
    """Flat, JSON-friendly results summary (SI + engineering units)."""
    from config.materials import get_tool_material
    from config.inserts import get_insert_material
    t = r.tool
    insert = get_insert_material(r.inputs["insert_material"])
    return {
        "process": r.inputs["process"],
        "tool_bar_material": r.inputs["tool_material"],
        "tool_bar_density_kg_m3": r.tool.rho,
        "tool_bar_youngs_modulus_GPa": r.tool.E / 1e9,
        "tool_bar_poisson_ratio (not used in calculation)":
            get_tool_material(r.inputs["tool_material"]).poisson,
        "insert_material (not used in calculation)": insert.name,
        "insert_recommendations": insert.as_dict(),
        "feed": r.inputs["feed"],
        "internal_tool_type (damping-ratio data set)": r.inputs["tool_type"],
        "spindle_speed_rpm": r.inputs["rpm"],
        "depth_of_cut_mm": r.inputs["depth_mm"],
        "overhang_mm": r.inputs["overhang_mm"],
        "diameter_mm": r.inputs["diameter_mm"],
        "L_over_D (derived = L / D)": t.L_over_D,
        "stability": "STABLE" if r.stable else "CHATTER",
        "growth_rate_1_per_s": r.eig.growth_rate,
        "rightmost_eigenvalue_real": r.eig.lam.real,
        "rightmost_eigenvalue_imag": r.eig.lam.imag,
        "dominant_vibration_frequency_Hz": r.eig.freq_hz,
        "eigenvalue_method": "SDM" if r.eig is not None and r.sdm.lam == r.eig.lam else "Spectral + Newton",
        "SDM_floquet_multiplier_abs": r.sdm.mu_max,
        "SDM_steps_per_delay_n": r.sdm.n,
        "SDM_time_step_s": r.sdm.dt,
        "check_method_growth_rate_1_per_s": r.eig_other.growth_rate,
        "check_method_frequency_Hz": r.eig_other.freq_hz,
        "chatter_frequency_on_boundary_Hz": r.f_chatter_boundary,
        "stability_limit_mm": (r.b_lim * 1e3) if not r.b_lim_capped else None,
        "stability_limit_note": "above SLD depth cap" if r.b_lim_capped else "",
        "static_stiffness_N_per_um": t.k * 1e-6,
        "min_dynamic_stiffness_N_per_um": r.k_dyn_min * 1e-6,
        "oriented_dynamic_stiffness_N_per_um": r.k_oriented * 1e-6,
        "dynamic_stiffness_at_vibration_freq_N_per_um": r.k_dyn_chatter * 1e-6,
        "natural_frequency_Hz": t.fn,
        "modal_mass_kg": t.m,
        "structural_damping_Ns_per_m": t.c_s,
        "process_damping_Ns_per_m": r.c_p,
        "total_damping_Ns_per_m": r.c_total,
        "delay_T_s": r.system.T,
        "cutting_speed_m_per_min": r.system.V * 60,
        "Lambda_N_per_um": r.system.Lambda(r.inputs["depth_mm"] * 1e-3) * 1e-6,
        "sim_growth_rate_1_per_s": r.sim_growth,
        "sim_dominant_freq_Hz": r.sim_freq,
        "recommended_rpm_near_current": r.best_rpm,
        "stable_depth_at_recommended_rpm_mm": r.best_blim * 1e3,
        "eigen_and_boundary_agree": r.boundary_agrees,
        "MRR_operating_point_cm3_min": r.mrr_now,
        "best_safe_MRR_by_speed_cap": {f"{int(k)} rpm": dict(rpm=v[0], depth_mm=v[1], MRR_cm3_min=v[2])
                                        for k, v in r.mrr_opt.items()},
        "notes": r.notes,
    }
