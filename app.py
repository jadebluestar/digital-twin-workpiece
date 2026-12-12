"""
app.py - Chatter Digital Twin (Version 5)
=========================================
Regenerative chatter of slender tools in deep-hole boring and end milling.

Run:   streamlit run app.py

Layout
  left  : Machine setup / Tool bar configuration / Insert configuration /
          Machining parameters, buttons, results table
  right : SLD (stability lobe diagram), then Displacement-time / vibration analysis
  below : tool-working 3-D view (secondary), material table, parameter sources

All numbers come from core/ (project delay differential equation, semi-discretization
eigenvalues, D-subdivision stability boundary, time integration, FFT).
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.parameters import (DEFAULT_INPUTS, ModelSettings, PROJECT_LD_RANGE,  # noqa: E402
                               FEED_UNITS, DEFAULT_FEED, INTERNAL_TOOL_TYPE)
from config.materials import TOOL_BAR_MATERIALS, missing_data_message  # noqa: E402
from config.inserts import INSERT_MATERIALS  # noqa: E402
from core.analysis import (run_analysis, growth_rate_map, normalize_inputs,  # noqa: E402
                           settings_for, display_curves, display_curve_label)
from core.export import build_export_zip  # noqa: E402
from core.guidance import insert_guidance, overhang_guidance  # noqa: E402
from core.tool_model import build_tool  # noqa: E402
from core.stability import stability_lobes  # noqa: E402
from gui.components import (inject_css, section, results_table, sidebar_settings,  # noqa: E402
                            parameters_table, material_properties, material_table,
                            insert_recommendations, guidance_messages, reference_data_tables,
                            references_list)
from visualization.stability_lobes import sld_figure, growth_map_figure  # noqa: E402
from visualization.vibration_plots import displacement_figure, fft_figure  # noqa: E402
from visualization.scene_3d import tool_scene, cad_figure  # noqa: E402
from visualization.cad_loader import load_mesh, CADError  # noqa: E402

st.set_page_config(page_title="Chatter Digital Twin", layout="wide")
inject_css()

PLOT_H = 400


# ---------------------------------------------------------------------------
# cached computations (inputs are plain tuples -> hashable)
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False, max_entries=32)
def cached_analysis(inputs_items: tuple, settings_items: tuple, compare: bool, extra_ld: tuple):
    return run_analysis(dict(inputs_items), ModelSettings(**dict(settings_items)),
                        compare_tools=compare, extra_ld=extra_ld)


@st.cache_data(show_spinner=False, max_entries=8)
def cached_growth_map(inputs_items: tuple, settings_items: tuple, n_rpm: int, n_b: int,
                      b_max_mm: float):
    s0 = ModelSettings(**dict(settings_items))
    inp = normalize_inputs(dict(inputs_items), s0)
    s = settings_for(inp, s0)
    tool = build_tool(inp["tool_type"], inp["overhang_mm"], inp["diameter_mm"], s)
    lo, hi = ((s.sld_mill_rpm_min, s.sld_mill_rpm_max) if inp["process"] == "Milling"
              else (s.sld_rpm_min, s.sld_rpm_max))
    rpm = np.linspace(lo, hi, n_rpm)
    b = np.linspace(b_max_mm / n_b, b_max_mm, n_b)
    sig = growth_rate_map(inp["process"], tool, s, rpm, b * 1e-3)
    rpm_line = np.linspace(lo, hi, 600)
    bl, _ = stability_lobes(inp["process"], tool, s, rpm_line)
    return rpm, b, sig, rpm_line, bl * 1e3


def reset_all():
    for k in list(st.session_state.keys()):
        del st.session_state[k]


if "inputs" not in st.session_state:
    st.session_state.inputs = None

# ---------------------------------------------------------------------------
# header + advanced settings
# ---------------------------------------------------------------------------
st.markdown('<p class="app-title">Chatter Digital Twin</p>'
            '<p class="app-sub">Regenerative chatter of slender tools in deep-hole boring and '
            'end milling &nbsp;|&nbsp; model: m x\'\' + c x\' + (k + Λ) x − Λ x(t − T) = 0</p>',
            unsafe_allow_html=True)
settings, view = sidebar_settings()
settings_items = tuple(sorted(settings.to_dict().items()))

left, right = st.columns([1, 2.15], gap="large")

# ---------------------------------------------------------------------------
# LEFT: inputs
# ---------------------------------------------------------------------------
with left:
    section("Machine setup")
    process = st.radio("Machining process", ["Boring", "Milling"], horizontal=True,
                       index=["Boring", "Milling"].index(DEFAULT_INPUTS["process"]),
                       key="w_process")

    # Version 4: no Solid/Modified selector. The internal tool type selects the
    # damping-ratio data set (config/parameters.py, INTERNAL_TOOL_TYPE).
    tool_type = INTERNAL_TOOL_TYPE

    section("Tool bar configuration")
    names = list(TOOL_BAR_MATERIALS)
    material = st.selectbox("Tool bar material", names,
                            index=names.index(DEFAULT_INPUTS["tool_material"]), key="w_mat")
    material_properties(material)
    # Version 5: None if the material has density and E; otherwise the reason
    # the chatter analysis cannot run (no substitute values are used).
    missing_msg = missing_data_message(material)

    section("Insert configuration")
    insert_names = list(INSERT_MATERIALS)
    insert_material = st.selectbox("Insert material / tool-tip material", insert_names,
                                   index=insert_names.index(DEFAULT_INPUTS["insert_material"]),
                                   key="w_insert")
    insert_recommendations(insert_material)

    section("Machining parameters")
    c1, c2 = st.columns(2)
    rpm = c1.number_input("Spindle speed [rpm]", 10.0, 100000.0, DEFAULT_INPUTS["rpm"], 50.0,
                          key="w_rpm")
    depth = c2.number_input("Depth of cut [mm]", 0.001, 50.0, DEFAULT_INPUTS["depth_mm"], 0.05,
                            format="%.3f", key="w_depth")
    c3, c4 = st.columns(2)
    overhang = c3.number_input("Tool overhang L [mm]", 5.0, 2000.0,
                               DEFAULT_INPUTS["overhang_mm"], 5.0, key="w_L")
    diameter = c4.number_input("Tool diameter D [mm]", 1.0, 200.0,
                               DEFAULT_INPUTS["diameter_mm"], 1.0, key="w_D")
    ld = overhang / diameter
    st.markdown(f'<div class="small">L/D = L / D = {overhang:g} / {diameter:g} = '
                f'<b>{ld:.2f}</b></div>', unsafe_allow_html=True)
    if not (PROJECT_LD_RANGE[0] <= ld <= PROJECT_LD_RANGE[1]):
        st.caption("Outside the project L/D range 4 to 8: values are extrapolated.")
    guidance_messages(overhang_guidance(material, overhang, diameter))

    unit = FEED_UNITS[process]
    feed = st.number_input(f"Feed rate [{unit}]", 0.001, 5.0, DEFAULT_FEED[process], 0.01,
                           format="%.3f", key=f"w_feed_{process}")
    st.caption("Feed enters the material removal rate only; it does not change the "
               "stability calculation.")
    st.markdown('<div class="small"><b>Check against insert recommendations</b> '
                '(guidance only)</div>', unsafe_allow_html=True)
    guidance_messages(msg for _, _, msg in insert_guidance(
        INSERT_MATERIALS[insert_material], process, diameter, rpm, feed, depth))

    current = dict(process=process, tool_type=tool_type, rpm=float(rpm), depth_mm=float(depth),
                   overhang_mm=float(overhang), diameter_mm=float(diameter),
                   tool_material=material, insert_material=insert_material, feed=float(feed))

    run = st.button("Run Analysis", type="primary", width="stretch",
                    disabled=missing_msg is not None)
    b1, b2 = st.columns(2)
    b1.button("Reset", on_click=reset_all, width="stretch")
    export_slot = b2.empty()

if run and missing_msg is None:
    st.session_state.inputs = dict(current)

# results of an earlier run are not shown under a material that cannot be analysed
inputs = st.session_state.inputs if missing_msg is None else None
result, error = None, None
if inputs is not None:
    try:
        with st.spinner("Solving the model ..."):
            result = cached_analysis(tuple(sorted(inputs.items())), settings_items,
                                     view["compare"], view["extra_ld"])
    except Exception as exc:  # noqa: BLE001
        error = str(exc)

# ---------------------------------------------------------------------------
# LEFT: results
# ---------------------------------------------------------------------------
with left:
    section("Results")
    if missing_msg:
        st.warning(missing_msg)
    elif error:
        st.error(f"Analysis failed: {error}")
    elif result is None:
        st.caption("Set the parameters and press Run Analysis.")
    else:
        if current != inputs:
            st.caption("Inputs have changed since the last run. Press Run Analysis to update.")
        results_table(result, FEED_UNITS[result.inputs["process"]])
        for n in result.notes:
            st.caption(n)

# export
if result is not None:
    export_slot.download_button("Export Results", build_export_zip(result, settings.to_dict()),
                                "chatter_results.zip",
                                "application/zip", width="stretch")
else:
    export_slot.button("Export Results", disabled=True, width="stretch")

# ---------------------------------------------------------------------------
# RIGHT: SLD
# ---------------------------------------------------------------------------
with right:
    section("SLD - Stability lobe diagram")
    if missing_msg:
        st.caption(f"Not available for {material}: required material data missing.")
    elif result is None:
        st.caption("The stability lobe diagram is computed from the model after Run Analysis.")
    else:
        sel_key = f"{result.inputs['tool_type']} tool, L/D = {result.tool.L_over_D:.2f}"
        disp_curves = display_curves(result.sld_curves)       # labels without tool type
        disp_key = display_curve_label(sel_key)
        t1, t2, t3 = st.tabs(["Stability lobes", "Eigenvalue map (check)", "Optimisation"])
        with t1:
            verdict = "stable" if result.stable else "unstable (chatter)"
            lim = ("above the depth cap" if result.b_lim_capped
                   else f"{result.b_lim * 1e3:.3f} mm")
            st.caption(f"Boundary b_lim(N) where the dominant eigenvalue has Re(λ) = 0. "
                       f"At {result.inputs['rpm']:g} rpm the limit is {lim}; the selected "
                       f"depth {result.inputs['depth_mm']:g} mm is {verdict}.")
            logy = st.checkbox("Logarithmic depth axis", False, key="w_logy")
            fig = sld_figure(result.sld_rpm, disp_curves, disp_key,
                             result.inputs["rpm"], result.inputs["depth_mm"], result.stable,
                             settings.sld_depth_cap_mm,
                             best=(result.best_rpm, result.best_blim), log_y=logy, height=PLOT_H)
            st.plotly_chart(fig, width="stretch", key="fig_sld")
        with t2:
            st.caption("Independent check: growth rate Re(λ) of the dominant eigenvalue on a "
                       "speed-depth grid. The boundary line must follow the blue/red border.")
            g1, g2, g3 = st.columns(3)
            n_rpm = g1.number_input("Speed points", 10, 120, 30, 5, key="w_gr")
            n_b = g2.number_input("Depth points", 5, 80, 20, 5, key="w_gb")
            bl_sel = result.sld_curves[sel_key][0] * 1e3
            bmax = g3.number_input("Max depth [mm]", 0.001, 50.0,
                                   float(np.round(max(np.nanmax(bl_sel) * 1.3, 1e-3), 4)),
                                   key="w_gmax", format="%.4f")
            if st.button("Compute eigenvalue map", key="w_gbtn"):
                st.session_state.gm_req = (int(n_rpm), int(n_b), float(bmax))
            if st.session_state.get("gm_req"):
                nr, nb, bm = st.session_state.gm_req
                with st.spinner("Computing eigenvalues on the grid ..."):
                    rr, bb, sig, rl, bl = cached_growth_map(tuple(sorted(inputs.items())),
                                                            settings_items, nr, nb, bm)
                st.plotly_chart(growth_map_figure(rr, bb, sig, rl, bl, height=PLOT_H),
                                width="stretch", key="fig_gm")
        with t3:
            unit = FEED_UNITS[result.inputs["process"]]
            st.caption("Highest material removal rate at 80 % of the stability limit, searched "
                       "along the SLD below each speed cap. "
                       + (f"MRR = a_e · b · f_z · N_t · N with f_z = {result.inputs['feed']:g} {unit}."
                          if result.inputs["process"] == "Milling" else
                          f"MRR scaled from the paper's cut (13 cm³/min at 1000 rpm, 0.8 mm, "
                          f"0.2 mm/rev); feed used: {result.inputs['feed']:g} {unit}."))
            rows = [{"Speed cap [rpm]": int(cap), "Best speed [rpm]": round(v[0]),
                     "Safe depth 0.8·b_lim [mm]": round(v[1], 3),
                     "MRR [cm³/min]": round(v[2], 1)} for cap, v in result.mrr_opt.items()]
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption(f"MRR at the selected operating point: {result.mrr_now:.2f} cm³/min "
                       "(meaningful only if the point is stable). Tool life and spindle power "
                       "are not modelled.")

# ---------------------------------------------------------------------------
# RIGHT: DISPLACEMENT-TIME / VIBRATION ANALYSIS
# ---------------------------------------------------------------------------
with right:
    section("Displacement-time / vibration analysis")
    if missing_msg:
        st.caption(f"Not available for {material}: required material data missing.")
    elif result is None:
        st.caption("The tool-tip response and its spectrum are simulated after Run Analysis.")
    else:
        sim = result.sim
        fmax = min(4 * result.tool.fn, 0.45 / sim.h)
        kind = "dominant" if result.stable else "chatter"
        markers = {f"f_n {result.tool.fn:.0f} Hz": (result.tool.fn, "natural"),
                   f"eigenvalue {result.eig.freq_hz:.0f} Hz": (result.eig.freq_hz, kind)}
        ftp = 1.0 / result.system.T
        label_tp = "tooth passing" if result.inputs["process"] == "Milling" else "spindle"
        if ftp < fmax:
            markers[f"{label_tp} {ftp:.1f} Hz and harmonics"] = (ftp, "tooth")
            for h in range(2, min(int(fmax / ftp), 8) + 1):
                markers[f"_h{h}"] = (h * ftp, "tooth")
        t1, t2, t3, t4 = st.tabs(["Displacement-time", "Frequency spectrum (accelerometer)",
                                  "Frequency spectrum (displacement)", "Method cross-check"])
        with t1:
            period_ms = 1e3 / result.eig.freq_hz if result.eig.freq_hz > 0 else float("nan")
            trend = "decays (stable)" if result.stable else "grows (chatter)"
            st.caption(f"Simulated tool-tip displacement x(t). The vibration {trend}: growth rate "
                       f"{result.eig.growth_rate:.3g} 1/s, oscillation period {period_ms:.3g} ms "
                       f"({result.eig.freq_hz:.1f} Hz). Initial disturbance "
                       f"{settings.x0_um:g} µm, time step {sim.h * 1e6:.2f} µs.")
            st.plotly_chart(displacement_figure(sim.t, sim.x, result.stable, result.system.T,
                                                height=PLOT_H),
                            width="stretch", key="fig_disp")
        with t2:
            st.caption("FFT (Hann window) of the simulated tool-tip acceleration x''(t) "
                       "(virtual accelerometer). The largest peak is the dominant / chatter "
                       f"frequency; spindle or tooth-passing harmonics are dotted.")
            st.plotly_chart(fft_figure(result.fft_f, result.fft_acc_amp, markers,
                                       "Acceleration amplitude [m/s²]", "", fmax, height=PLOT_H),
                            width="stretch", key="fig_ffta")
        with t3:
            st.caption("FFT (Hann window) of the simulated tool-tip displacement x(t).")
            st.plotly_chart(fft_figure(result.fft_f, result.fft_amp * 1e6, markers,
                                       "Displacement amplitude [µm]", "", fmax, height=PLOT_H),
                            width="stretch", key="fig_fftx")
        with t4:
            sdm_r = result.sdm
            spec = result.eig_other if result.eig.lam == sdm_r.lam else result.eig
            rows = [
                ("Growth rate Re(λ) [1/s]", sdm_r.growth_rate, spec.growth_rate,
                 result.sim_growth),
                ("Frequency Im(λ)/2π [Hz]", sdm_r.freq_hz, spec.freq_hz, result.sim_freq),
                ("Floquet multiplier |μ|", sdm_r.mu_max,
                 float(np.exp(spec.growth_rate * result.system.T)), float("nan")),
            ]
            st.dataframe(pd.DataFrame(rows, columns=["Quantity", "Semi-discretization",
                                                     "Spectral + Newton", "Time simulation"]),
                         hide_index=True, width="stretch")
            st.caption(f"Semi-discretization: delay T = {result.system.T * 1e3:.3g} ms divided into "
                       f"n = {sdm_r.n:,} steps of {sdm_r.dt * 1e6:.3g} µs; |μ| < 1 stable, "
                       f"|μ| > 1 chatter. Primary method: {settings.eigen_method}. "
                       "Stability limit by D-subdivision: "
                       + ("above cap" if result.b_lim_capped else f"{result.b_lim * 1e3:.4f} mm")
                       + f"; agrees with the eigenvalue verdict: {result.boundary_agrees}.")
            if result.milling_info:
                mi = result.milling_info
                st.caption(f"Milling: averaged force factor N_t/(4π)·|α| = "
                           f"{mi['force_factor']:.4f} ({mi['direction']}), tooth-passing "
                           f"frequency {mi['tooth_passing_hz']:.1f} Hz.")

# ---------------------------------------------------------------------------
# SECONDARY: 3-D view, material table, parameter sources
# ---------------------------------------------------------------------------
with st.expander("Tool working - 3D view"):
    c1, c2, c3 = st.columns([2, 1, 2])
    exag = c1.slider("Deflection exaggeration (tip deflection as fraction of D)",
                     0.0, 0.6, 0.25, 0.05, key="w_exag")
    anim = c2.checkbox("Vibration animation", False, key="w_anim")
    cad_file = c3.file_uploader("Optional CAD model (STL or OBJ), display only",
                                type=["stl", "obj", "step", "stp", "iges", "igs"], key="w_cad")
    src = inputs or current          # geometry only; no material property is needed here
    inp = {k: src[k] for k in ("process", "overhang_mm", "diameter_mm", "depth_mm")}
    t_sim = result.sim.t if result is not None else None
    x_sim = result.sim.x if result is not None else None
    fig3d, cad_msg = None, None
    if cad_file is not None:
        try:
            v, f = load_mesh(cad_file.name, cad_file.getvalue())
            fig3d = cad_figure(v, f, cad_file.name, height=380)
        except CADError as exc:
            cad_msg = f"CAD file not shown: {exc} The generated tool model is shown instead."
        except Exception as exc:  # noqa: BLE001
            cad_msg = f"CAD file not shown (unexpected error: {exc})."
    if fig3d is None:
        try:
            fig3d = tool_scene(inp["process"], inp["overhang_mm"], inp["diameter_mm"],
                               inp["depth_mm"], t_sim, x_sim, exaggeration=exag,
                               animate=anim, height=380)
        except Exception:  # noqa: BLE001 - animation fallback -> static
            fig3d = tool_scene(inp["process"], inp["overhang_mm"], inp["diameter_mm"],
                               inp["depth_mm"], t_sim, x_sim, exaggeration=exag,
                               animate=False, height=380)
    if cad_msg:
        st.caption(cad_msg)
    st.plotly_chart(fig3d, width="stretch", key="fig3d")

with st.expander("Material property table"):
    material_table()

with st.expander("Tool bar and insert reference data"):
    reference_data_tables()

with st.expander("Parameters and sources"):
    parameters_table(settings, inputs or current)
    st.caption("Sources for these values are listed under References below and in README.md.")

with st.expander("References"):
    references_list()
