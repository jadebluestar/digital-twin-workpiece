"""
gui/components.py
=================
Plain building blocks for the Version 3 GUI (no decoration, one accent colour).
"""
from __future__ import annotations

import html
import math

import streamlit as st

from config.parameters import (ModelSettings, DEFAULT_SETTINGS, PARAMETER_REGISTER, MISSING,
                               STIFFNESS_MODELS, DAMPING_MODELS, PD_MODELS, PROJECT_ZETA,
                               EIGEN_METHODS, INTERNAL_TOOL_TYPE, INTERNAL_TOOL_DESCRIPTION)
from config.materials import (TOOL_MATERIALS, REFERENCE_ONLY, TOOL_BAR_MATERIALS, NOT_AVAILABLE,
                              missing_data_message)
from config.inserts import INSERT_MATERIALS, SHORT_BAR_NOTE
from config.tool_bar_reference import TOOL_BAR_REFERENCE
from config.references import REFERENCES

# Custom-zeta field of ModelSettings that the internal tool type uses
_ZETA_FIELD = "zeta_modified" if INTERNAL_TOOL_TYPE == "Modified" else "zeta_solid"

FONT = ("-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', "
        "Arial, sans-serif")

CSS = f"""
<style>
html, body, [class*="css"], .stApp, .stMarkdown, button, input, select, textarea,
[data-testid="stWidgetLabel"], [data-baseweb] {{ font-family: {FONT} !important; }}
.block-container {{ padding-top: 2.6rem; padding-bottom: 1.5rem; max-width: 1500px; }}
h1, h2, h3 {{ font-weight: 600 !important; letter-spacing: 0 !important; }}
.app-title {{ font-size: 1.35rem; font-weight: 600; color: #1a1a1a; margin: 0; }}
.app-sub {{ font-size: 0.85rem; color: #555; margin: 0.15rem 0 0.6rem 0;
            border-bottom: 1px solid #d0d0d0; padding-bottom: 0.5rem; }}
.sec {{ font-size: 0.80rem; font-weight: 600; color: #1a1a1a; text-transform: uppercase;
        letter-spacing: 0.04em; border-bottom: 1px solid #d0d0d0; padding-bottom: 3px;
        margin: 0.5rem 0 0.4rem 0; }}
.prop {{ font-size: 0.84rem; color: #333; margin: -0.3rem 0 0.5rem 0; }}
.prop td {{ padding: 1px 10px 1px 0; border: none; }}
.small {{ font-size: 0.80rem; color: #555; }}
table.res {{ border-collapse: collapse; width: 100%; font-size: 0.85rem; border: none; }}
table.res tr, table.res td {{ border: none !important; }}
table.res td {{ border-bottom: 1px solid #e3e3e3 !important; padding: 3px 4px; vertical-align: top; }}
.prop, .prop tr, .prop td {{ border: none !important; }}
table.res td.v {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
table.res td.u {{ color: #666; width: 4.5rem; }}
.st-ok {{ color: #2e7d32; font-weight: 600; }}
.st-bad {{ color: #b3261e; font-weight: 600; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius: 2px !important; }}
.stButton > button, .stDownloadButton > button {{ border-radius: 2px !important; }}
div[data-baseweb="select"] > div, .stNumberInput input {{ border-radius: 2px !important; }}
[data-testid="stExpander"] details {{ border-radius: 2px !important; }}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


def section(text: str):
    st.markdown(f'<div class="sec">{html.escape(text)}</div>', unsafe_allow_html=True)


def fmt(v, nd=4):
    """Format with nd significant figures."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "-"
    return f"{v:,.{nd}g}"


def _prop_table(rows) -> str:
    body = "".join(f"<tr><td>{html.escape(a)}</td><td><b>{html.escape(b)}</b></td></tr>"
                   for a, b in rows)
    return f'<table class="prop">{body}</table>'


def _value(v, fmt_spec: str, unit: str) -> str:
    return NOT_AVAILABLE if v is None else f"{v:{fmt_spec}}{unit}"


def material_properties(name: str):
    """Show the automatically retrieved properties of the selected tool-bar material."""
    m = TOOL_BAR_MATERIALS[name]
    poisson = _value(m.poisson, "g", "")
    if m.poisson is not None:
        poisson += " (displayed only; not used in the calculation)"
    st.markdown(_prop_table([
        ("Density", _value(m.density, ",.0f", " kg/m³")),
        ("Young's modulus", _value(m.youngs_modulus, "g", " GPa")),
        ("Poisson's ratio", poisson),
    ]), unsafe_allow_html=True)
    for text in (m.note, missing_data_message(name)):
        if text:
            st.caption(text)


def insert_recommendations(name: str):
    """Show the catalogue recommendations of the selected insert material."""
    ins = INSERT_MATERIALS[name]
    rows = [("Application", ins.application_text()),
            ("Cutting speed", ins.speed_text()),
            ("Feed", ins.feed_text()),
            ("Depth of cut", ins.depth_text())]
    if ins.property_record:
        m = TOOL_MATERIALS[ins.property_record]
        rows += [("Density", f"{m.density:,.0f} kg/m³"),
                 ("Young's modulus", f"{m.youngs_modulus:g} GPa"),
                 ("Poisson's ratio", f"{m.poisson:g}")]
    st.markdown(_prop_table(rows), unsafe_allow_html=True)
    st.caption("Reference values for input guidance. The insert material is not currently "
               "included in the chatter calculation. " + SHORT_BAR_NOTE)


def guidance_messages(messages):
    """Plain guidance lines (no hard limits)."""
    for msg in messages:
        st.caption(msg)


def material_table_rows() -> list[dict]:
    """Rows of the material property table (Version 4: no Selectable / Note columns).

    Version 5 adds the catalogue tool-bar materials; missing values are shown as
    NOT_AVAILABLE.
    """
    rows = []
    for m in list(TOOL_MATERIALS.values()) + list(REFERENCE_ONLY.values()):
        rows.append({"Material": m.name,
                     "Density [kg/m³]": f"{m.density:,.1f}",
                     "Young's modulus [GPa]": "-" if math.isnan(m.youngs_modulus)
                     else f"{m.youngs_modulus:g}",
                     "Poisson's ratio": "-" if math.isnan(m.poisson) else f"{m.poisson:g}",
                     "Use in paper": m.role})
    for b in TOOL_BAR_MATERIALS.values():
        if b.name in TOOL_MATERIALS:
            continue
        rows.append({"Material": b.name,
                     "Density [kg/m³]": _value(b.density, ",.1f", ""),
                     "Young's modulus [GPa]": _value(b.youngs_modulus, "g", ""),
                     "Poisson's ratio": _value(b.poisson, "g", ""),
                     "Use in paper": "Not in the paper (tool-bar reference table)"})
    return rows


def material_table():
    st.dataframe(material_table_rows(), hide_index=True, width="stretch")
    st.caption("Tool-bar dropdown: " + ", ".join(TOOL_BAR_MATERIALS) + ". Tungsten Carbide is "
               "selected as insert material. Sources: see References.")


def tool_bar_reference_rows() -> list[dict]:
    return [{"Bar material": r.bar_type,
             "Young's modulus [GPa]": r.modulus_text,
             "Maximum overhang guidance": r.overhang_text,
             "Starting cutting speed": r.speed_text} for r in TOOL_BAR_REFERENCE.values()]


def insert_reference_rows() -> list[dict]:
    return [{"Insert material": i.name,
             "Application": i.application_text(),
             "Cutting speed": i.speed_text(),
             "Feed": i.feed_text(),
             "Depth of cut": i.depth_text()} for i in INSERT_MATERIALS.values()]


def reference_data_tables():
    st.markdown("**Tool-bar guidance**")
    st.dataframe(tool_bar_reference_rows(), hide_index=True, width="stretch")
    st.caption("Reference recommendations, not universal operating limits. These bars are "
               "selectable as tool-bar material; the chatter analysis runs only where density "
               "and Young's modulus are available.")
    st.markdown("**Insert materials**")
    st.dataframe(insert_reference_rows(), hide_index=True, width="stretch")
    st.caption(SHORT_BAR_NOTE)


def references_list():
    lines = []
    for r in REFERENCES:
        link = f" <{r['url']}>" if r["url"] else ""
        lines.append(f"- **{r['organisation']}**: {r['title']}.{link}  \n"
                     f"  Supports: {r['supports']}. Status: {r['status']}.")
    st.markdown("\n".join(lines))


def results_table(r, feed_unit: str):
    """Main calculated results as a plain table (all values from the calculation engine)."""
    stable = r.stable
    status = ('<span class="st-ok">STABLE</span>' if stable
              else '<span class="st-bad">CHATTER (unstable)</span>')
    b_in = float(r.inputs["depth_mm"])
    if r.b_lim_capped:
        lim, margin = "above cap", "-"
    else:
        lim, margin = fmt(r.b_lim * 1e3, 4), fmt(r.b_lim * 1e3 / b_in, 3)
    rows = [
        ("Stability", status, ""),
        ("Growth rate Re(λ)", fmt(r.eig.growth_rate, 4), "1/s"),
        ("Floquet multiplier |μ| (SDM)", fmt(r.sdm.mu_max, 4), "-"),
        ("Chatter / vibration frequency", fmt(r.eig.freq_hz, 5), "Hz"),
        ("Stability limit b_lim at this speed", lim, "mm"),
        ("Margin b_lim / b", margin, "-"),
        ("Natural frequency f_n", fmt(r.tool.fn, 5), "Hz"),
        ("Static stiffness k", fmt(r.tool.k * 1e-6, 4), "N/µm"),
        ("Dynamic stiffness 2kζ(1+ζ)", fmt(r.k_oriented * 1e-6, 4), "N/µm"),
        ("Modal mass m", fmt(r.tool.m, 4), "kg"),
        ("Damping ratio ζ", fmt(r.tool.zeta, 3), "-"),
        ("Structural damping c_s", fmt(r.tool.c_s, 4), "N·s/m"),
        ("Process damping c_p", fmt(r.c_p, 4), "N·s/m"),
        ("Delay T", fmt(r.system.T * 1e3, 4), "ms"),
        ("Material removal rate", fmt(r.mrr_now, 3), "cm³/min"),
    ]
    body = "".join(f"<tr><td>{html.escape(a)}</td><td class='v'>{b}</td>"
                   f"<td class='u'>{html.escape(c)}</td></tr>" for a, b, c in rows)
    st.markdown(f'<table class="res">{body}</table>', unsafe_allow_html=True)


def sidebar_settings() -> tuple[ModelSettings, dict]:
    """Advanced model settings (defaults from the project; normally unchanged)."""
    d = DEFAULT_SETTINGS
    sb = st.sidebar
    sb.markdown("**Model settings (advanced)**")
    sb.caption("Defaults come from the project PDF and the benchmark paper. Values marked "
               f"(requires verification) are {MISSING}. Normally leave these unchanged.")

    with sb.expander("Eigenvalue method"):
        eig_m = st.selectbox("Primary method", EIGEN_METHODS,
                             index=EIGEN_METHODS.index(d.eigen_method), key="s_eig")

    with sb.expander("Tool dynamics and damping"):
        stiff = st.selectbox("Natural-frequency model", STIFFNESS_MODELS,
                             index=STIFFNESS_MODELS.index(d.stiffness_model), key="s_stiff",
                             help="Project data: ANSYS f_n (1760 Hz at L/D 4, 449 Hz at L/D 8) "
                                  "for the AISI 4340 bar, scaled by sqrt(E/rho) for other "
                                  "materials. Euler-Bernoulli: beam formula from E, rho, D, L.")
        mu = st.number_input("Modal mass coefficient m/(ρAL) (derived)", 0.05, 1.0, d.mass_coeff,
                             0.005, format="%.4f", key="s_mu")
        damp = st.selectbox("Damping ratio source", DAMPING_MODELS,
                            index=DAMPING_MODELS.index(d.damping_model), key="s_damp")
        if damp == DAMPING_MODELS[0]:
            st.caption(f"ζ by L/D ({INTERNAL_TOOL_DESCRIPTION}): " + ", ".join(
                f"L/D {k}: {v}" for k, v in PROJECT_ZETA[INTERNAL_TOOL_TYPE].items()))
            zc = getattr(d, _ZETA_FIELD)
        else:
            zc = st.number_input("Custom ζ (requires verification)", 0.0005, 0.5,
                                 getattr(d, _ZETA_FIELD), 0.005, format="%.4f", key="s_zc")
        br = st.number_input("Tool bore ratio d_i/D, Euler-Bernoulli model only "
                             "(requires verification)", 0.0, 0.9,
                             d.modified_bore_ratio, 0.05, key="s_br")

    with sb.expander("Cutting process"):
        keff = st.number_input("Boring cutting gain Λ/b [N/mm²] (calibrated)", 10.0, 20000.0,
                               d.Keff_boring, 1.0, key="s_keff")
        nt = st.number_input("Milling flutes N_t", 1, 12, d.n_teeth, 1, key="s_nt")
        kt = st.number_input("Milling K_t [N/mm²] (calibrated)", 100.0, 200000.0, d.Kt_milling,
                             100.0, key="s_kt")
        kr = st.number_input("Force ratio K_r (requires verification)", 0.01, 2.0, d.Kr, 0.05, key="s_kr")
        modes = ["Slotting", "Up-milling", "Down-milling"]
        mode = st.selectbox("Milling mode", modes, index=modes.index(d.milling_mode), key="s_mode")
        ri = st.number_input("Radial immersion a_e/D", 0.05, 1.0, d.radial_immersion, 0.05,
                             key="s_ri")

    with sb.expander("Process damping"):
        pdm = st.selectbox("Model", PD_MODELS, index=PD_MODELS.index(d.pd_model), key="s_pdm")
        cref = st.number_input("c_p at reference speed [N·s/m]", 0.0, 10000.0, d.c_p_ref, 1.0,
                               key="s_cref")
        nref = st.number_input("Reference speed [rpm]", 1.0, 1e5, d.c_p_ref_rpm, 50.0, key="s_nref")
        cpd = st.number_input("Literature C_pd [N/m] (requires verification)", 0.0, 1e8, d.C_pd, 1e4,
                              format="%.3e", key="s_cpd")

    with sb.expander("SLD and simulation"):
        c1, c2 = st.columns(2)
        r0 = c1.number_input("Boring min [rpm]", 10.0, 1e5, d.sld_rpm_min, 50.0, key="s_r0")
        r1 = c2.number_input("Boring max [rpm]", 20.0, 2e5, d.sld_rpm_max, 100.0, key="s_r1")
        m0 = c1.number_input("Milling min [rpm]", 10.0, 1e5, d.sld_mill_rpm_min, 50.0, key="s_m0")
        m1 = c2.number_input("Milling max [rpm]", 20.0, 2e5, d.sld_mill_rpm_max, 100.0, key="s_m1")
        npts = st.slider("SLD resolution [points]", 100, 3000, d.sld_points, 50, key="s_np")
        cap = st.number_input("SLD depth cap [mm]", 0.1, 100.0, d.sld_depth_cap_mm, 0.5, key="s_cap")
        x0 = st.number_input("Initial disturbance x0 [µm] (requires verification)", 0.01, 1000.0, d.x0_um, 1.0,
                             key="s_x0")
        tmax = st.number_input("Maximum simulated time [s]", 0.05, 5.0, d.sim_max_duration, 0.05,
                               key="s_tmax")
        all_ld = st.checkbox("Add L/D 4 to 8 curves", False, key="s_allld")
        extra = st.text_input("Other L/D curves (comma-separated)", "", key="s_extra")

    try:
        extra_ld = {float(v) for v in extra.replace(";", ",").split(",") if v.strip()}
    except ValueError:
        sb.warning("Extra L/D list could not be read; ignored.")
        extra_ld = set()
    if all_ld:
        extra_ld |= {4.0, 5.0, 6.0, 7.0, 8.0}
    extra_ld = tuple(sorted(v for v in extra_ld if 1.0 <= v <= 30.0))[:6]

    zeta_kw = {_ZETA_FIELD: zc}
    s = ModelSettings(eigen_method=eig_m, stiffness_model=stiff, mass_coeff=mu,
                      damping_model=damp, **zeta_kw,
                      modified_bore_ratio=br, modified_core_density=d.modified_core_density,
                      Keff_boring=keff, n_teeth=int(nt), Kr=kr, Kt_milling=kt,
                      radial_immersion=ri, milling_mode=mode, pd_model=pdm,
                      c_p_ref=cref, c_p_ref_rpm=nref, C_pd=cpd, x0_um=x0,
                      sim_max_duration=tmax, sim_points_per_period=d.sim_points_per_period,
                      sld_rpm_min=min(r0, r1 - 10), sld_rpm_max=r1,
                      sld_mill_rpm_min=min(m0, m1 - 10), sld_mill_rpm_max=m1,
                      sld_points=int(npts), sld_depth_cap_mm=cap)
    # Version 4: the Solid/Modified comparison curve is not shown (tool type is internal)
    return s, dict(compare=False, extra_ld=extra_ld)


def parameter_table_rows(s: ModelSettings, inputs: dict | None = None) -> list[dict]:
    """Rows of the Parameters table (Version 4: no Source / Note columns).

    Provenance and notes stay in config.parameters.PARAMETER_REGISTER.
    """
    sd = s.to_dict()
    if inputs:
        sd.update(inputs)
    sd.setdefault("tool_type", INTERNAL_TOOL_TYPE)
    rows = []
    for key, label, unit, _status, _note in PARAMETER_REGISTER:
        value = sd.get(key, "")
        if key == "tool_type":
            value = INTERNAL_TOOL_DESCRIPTION
        rows.append({"Parameter": label, "Value used": str(value), "Unit": unit})
    return rows


def parameters_table(s: ModelSettings, inputs: dict | None = None):
    st.dataframe(parameter_table_rows(s, inputs), width="stretch", hide_index=True)
