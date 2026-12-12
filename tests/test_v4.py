"""
tests/test_v4.py - regression tests for the Version 4 changes.

Run:  python -m pytest -q        (from the project folder)

Checks that
* removing the Solid/Modified selector did not change the damping data set or
  any result (internal tool type = Version 3 default "Modified"),
* the tool-bar material database (density, E, Poisson) reaches the model,
* the insert material is stored and shown but does NOT change the chatter result,
* missing insert recommendations stay "Not available in supplied reference",
* the two GUI tables lost exactly the requested columns,
* the export works, and the GUI runs (Streamlit AppTest).
"""
import io
import json
import os
import re
import sys
import zipfile

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config.parameters import (DEFAULT_SETTINGS as S, DEFAULT_INPUTS, INTERNAL_TOOL_TYPE,  # noqa: E402
                               PROJECT_ZETA, FEED_UNITS, PARAMETER_REGISTER)
from config.materials import TOOL_MATERIALS  # noqa: E402
from config.inserts import INSERT_MATERIALS, NOT_AVAILABLE  # noqa: E402
from config.tool_bar_reference import TOOL_BAR_REFERENCE  # noqa: E402
from config.references import REFERENCES  # noqa: E402
from core.analysis import run_analysis, normalize_inputs, display_curves  # noqa: E402
from core.guidance import insert_guidance, overhang_guidance, cutting_speed_m_min  # noqa: E402
from core.export import build_export_zip  # noqa: E402

BASE = dict(process="Boring", rpm=1000.0, depth_mm=1.2, overhang_mm=175.0, diameter_mm=25.0,
            tool_material="AISI 4340 Steel", feed=0.2)


def _numbers(r):
    """All chatter-model outputs that must not depend on the insert material."""
    sel = list(r.sld_curves.values())[0]
    return np.array([r.b_lim, r.eig.growth_rate, r.eig.freq_hz, r.sdm.mu_max, r.tool.fn,
                     r.tool.k, r.tool.m, r.tool.zeta, r.tool.c_s, r.c_p, r.k_oriented,
                     r.mrr_now, np.nansum(sel[0]), np.nansum(sel[1]), np.sum(r.sim.x),
                     np.sum(r.fft_acc_amp)] + [v[2] for v in r.mrr_opt.values()])


# ------------------------------------------------------------------ internal tool type
def test_internal_tool_type_is_version3_default():
    assert INTERNAL_TOOL_TYPE == "Modified"
    assert DEFAULT_INPUTS["tool_type"] == INTERNAL_TOOL_TYPE
    assert normalize_inputs(dict(BASE), S)["tool_type"] == INTERNAL_TOOL_TYPE


def test_gui_path_without_tool_type_equals_modified():
    a = run_analysis(dict(BASE), S, compare_tools=False)                      # GUI path
    b = run_analysis({**BASE, "tool_type": "Modified"}, S, compare_tools=False)
    assert np.array_equal(_numbers(a), _numbers(b))
    assert a.tool.zeta == PROJECT_ZETA["Modified"][7] == 0.067
    assert a.b_lim * 1e3 == pytest.approx(1.11, rel=0.02)                    # PDF table value


def test_solid_bar_still_available_in_engine():
    r = run_analysis({**BASE, "tool_type": "Solid"}, S, compare_tools=False)
    assert r.tool.zeta == PROJECT_ZETA["Solid"][7]


# ------------------------------------------------------------------ tool-bar materials
def test_tool_bar_material_database():
    # base-paper records (renamed in the final update; full dropdown list in test_v5.py)
    expected = {"AISI 4340 Steel": (7850.0, 209.0, 0.30),
                "Solid Carbide (Tungsten Carbide)": (15800.0, 555.0, 0.28),
                "Aluminium": (2710.0, 70.0, 0.33)}
    assert set(expected) <= set(TOOL_MATERIALS)
    for name, (rho, E, nu) in expected.items():
        m = TOOL_MATERIALS[name]
        assert (m.density, m.youngs_modulus, m.poisson) == (rho, E, nu)
        assert m.E_pa == pytest.approx(E * 1e9)


@pytest.mark.parametrize("name", [n for n, m in TOOL_MATERIALS.items() if m.model_ready])
def test_tool_bar_material_reaches_model(name):
    r = run_analysis({**BASE, "tool_material": name}, S, compare_tools=False)
    m = TOOL_MATERIALS[name]
    assert r.tool.rho == m.density and r.tool.E == pytest.approx(m.E_pa)
    ref = run_analysis(dict(BASE), S, compare_tools=False)
    steel = TOOL_MATERIALS["AISI 4340 Steel"]
    if (m.density, m.youngs_modulus) != (steel.density, steel.youngs_modulus):
        assert r.tool.k != ref.tool.k and r.b_lim != ref.b_lim
        assert not np.array_equal(r.sld_curves[next(iter(r.sld_curves))][0],
                                  ref.sld_curves[next(iter(ref.sld_curves))][0])


def test_reference_table_holds_no_material_properties():
    # final update: overhang guidance only; material properties live in config/materials.py
    assert "Heavy metal (tungsten alloy)" in TOOL_BAR_REFERENCE
    for row in TOOL_BAR_REFERENCE.values():
        assert not hasattr(row, "youngs_modulus_gpa") and not hasattr(row, "density")


# ------------------------------------------------------------------ insert materials
def test_insert_database_and_missing_values():
    # Version 5 appends Tungsten Carbide (moved from the tool-bar dropdown); the four
    # Version 4 inserts and their values are unchanged.
    assert list(INSERT_MATERIALS) == ["Coated Carbide", "CBN", "Ceramic (NTK JX1)", "PCD",
                                      "Tungsten Carbide"]
    pcd = INSERT_MATERIALS["PCD"]
    assert pcd.feed_mm_rev is None and pcd.depth_mm is None and pcd.speed_envelope() is None
    assert pcd.feed_text() == NOT_AVAILABLE and pcd.depth_text() == NOT_AVAILABLE
    assert pcd.speed_text().startswith(NOT_AVAILABLE)
    cc = INSERT_MATERIALS["Coated Carbide"]
    # final update: coated carbide for boring steel 80–140 m/min, 0.1–5 mm depth
    assert cc.feed_mm_rev == (0.1, 0.4) and cc.depth_mm == (0.1, 5.0)
    assert cc.speed_envelope() == (80.0, 140.0)
    assert INSERT_MATERIALS["CBN"].speed_envelope() == (170.0, 170.0)
    assert INSERT_MATERIALS["CBN"].depth_mm == (0.05, 0.3)
    ce = INSERT_MATERIALS["Ceramic (NTK JX1)"]
    assert ce.speed_envelope() == (180.0, 480.0) and ce.feed_mm_rev == (0.15, 0.30)
    assert ce.depth_mm == (1.0, 2.5)


@pytest.mark.parametrize("process", ["Boring", "Milling"])
def test_insert_material_does_not_change_chatter_result(process):
    base = {**BASE, "process": process, "feed": 0.2 if process == "Boring" else 0.05}
    ref = _numbers(run_analysis({**base, "insert_material": "Coated Carbide"}, S,
                                compare_tools=False))
    for name in list(INSERT_MATERIALS)[1:]:
        r = run_analysis({**base, "insert_material": name}, S, compare_tools=False)
        assert r.inputs["insert_material"] == name
        assert np.array_equal(_numbers(r), ref, equal_nan=True), name


def test_unknown_insert_rejected():
    with pytest.raises(KeyError):
        normalize_inputs({**BASE, "insert_material": "Diamond-X"}, S)


def test_insert_guidance_messages():
    cc = INSERT_MATERIALS["Coated Carbide"]
    V = cutting_speed_m_min(25.0, 1000.0)
    assert V == pytest.approx(78.54, rel=1e-3)
    g = {q: st for q, st, _ in insert_guidance(cc, "Boring", 25.0, 1000.0, 0.2, 1.2)}
    assert g == {"Cutting speed": "below", "Feed": "within", "Depth of cut": "within"}
    g = {q: st for q, st, _ in insert_guidance(cc, "Boring", 25.0, 1500.0, 0.5, 6.0)}
    assert g == {"Cutting speed": "within", "Feed": "above", "Depth of cut": "above"}
    g = {q: st for q, st, _ in insert_guidance(cc, "Milling", 25.0, 1500.0, 0.05, 1.0)}
    assert g["Feed"] == "not compared"
    g = insert_guidance(INSERT_MATERIALS["PCD"], "Boring", 25.0, 1000.0, 0.2, 1.2)
    assert all(st == "not available" for _, st, _ in g)
    assert all(NOT_AVAILABLE in msg for _, _, msg in g)
    g = {q: st for q, st, _ in insert_guidance(INSERT_MATERIALS["CBN"], "Boring",
                                               25.0, 1000.0, 0.1, 0.1)}
    assert g["Cutting speed"] == "reference"


def test_overhang_guidance_is_message_not_limit():
    assert "within" in overhang_guidance("AISI 4340 Steel", 75.0, 25.0)[0]
    msg = overhang_guidance("AISI 4340 Steel", 175.0, 25.0)[0]
    assert "exceeds" in msg and "10" in msg and "not a calculation limit" in msg
    assert "exceeds" in overhang_guidance("Tungsten Carbide", 175.0, 25.0)[0]
    assert "within" in overhang_guidance("Tungsten Carbide", 125.0, 25.0)[0]
    assert "No overhang guidance" in overhang_guidance("Aluminium", 175.0, 25.0)[0]
    # an L/D far beyond every guidance value still runs the calculation
    r = run_analysis({**BASE, "overhang_mm": 300.0}, S, compare_tools=False)
    assert np.isfinite(r.eig.growth_rate)


# ------------------------------------------------------------------ feed, SLD
def test_feed_units_follow_process():
    assert FEED_UNITS == {"Boring": "mm/rev", "Milling": "mm/tooth"}


def test_sld_responds_to_inputs():
    ref = run_analysis(dict(BASE), S, compare_tools=False)
    curve = lambda r: next(iter(r.sld_curves.values()))[0]          # noqa: E731
    longer = run_analysis({**BASE, "overhang_mm": 150.0}, S, compare_tools=False)
    assert not np.array_equal(curve(longer), curve(ref))
    deeper = run_analysis({**BASE, "depth_mm": 0.5}, S, compare_tools=False)
    assert np.array_equal(curve(deeper), curve(ref))                 # depth: marker only
    assert deeper.stable and not ref.stable                          # ... but verdict changes
    faster = run_analysis({**BASE, "rpm": 1500.0}, S, compare_tools=False)
    assert faster.b_lim != ref.b_lim
    milling = run_analysis({**BASE, "process": "Milling", "feed": 0.05}, S, compare_tools=False)
    assert milling.system.T == pytest.approx(60.0 / (1000.0 * S.n_teeth))


def test_display_labels_hide_tool_type():
    r = run_analysis(dict(BASE), S, compare_tools=False, extra_ld=(5.0,))
    labels = list(display_curves(r.sld_curves))
    assert labels == ["L/D = 7.00", "L/D = 5.00"]


# ------------------------------------------------------------------ GUI tables and wording
def test_material_table_columns():
    from gui.components import material_table_rows
    rows = material_table_rows()
    assert list(rows[0]) == ["Material", "Density [kg/m³]", "Young's modulus [GPa]",
                             "Poisson's ratio", "Use in paper"]
    alu = next(r for r in rows if r["Material"] == "Aluminium")
    assert alu["Young's modulus [GPa]"] == "70" and alu["Density [kg/m³]"] == "2,710.0"


def test_parameter_table_columns_and_provenance_kept():
    from gui.components import parameter_table_rows
    rows = parameter_table_rows(S, dict(DEFAULT_INPUTS))
    assert all(list(r) == ["Parameter", "Value used", "Unit"] for r in rows)
    assert len(rows) == len(PARAMETER_REGISTER)
    assert all(len(entry) == 5 and entry[3] for entry in PARAMETER_REGISTER)  # source kept
    values = {r["Parameter"]: r["Value used"] for r in rows}
    assert values["Insert material (tool tip)"] == "Coated Carbide"
    assert "Modified" not in values["Damping-ratio data set"]


def test_no_assumption_wording_in_user_facing_text():
    pat = re.compile(r"\bassum(ption|ed)\b", re.IGNORECASE)
    for rel in ("app.py", "gui/components.py", "README.md", "config/inserts.py",
                "config/tool_bar_reference.py", "config/references.py", "core/guidance.py"):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            text = fh.read()
        assert not pat.search(text), rel
    for entry in PARAMETER_REGISTER:
        assert not pat.search(" ".join(map(str, entry)))


def test_references_complete():
    for r in REFERENCES:
        assert set(r) == {"id", "organisation", "title", "url", "supports", "status"}
        assert r["url"] == "" or r["url"].startswith("https://")
    ids = {r["id"] for r in REFERENCES}
    for ins in INSERT_MATERIALS.values():
        assert set(ins.reference_ids) <= ids
    for bar in TOOL_BAR_REFERENCE.values():
        assert set(bar.reference_ids) <= ids


# ------------------------------------------------------------------ export
def test_export_zip():
    r = run_analysis({**BASE, "insert_material": "PCD"}, S, compare_tools=False)
    data = build_export_zip(r, S.to_dict())
    z = zipfile.ZipFile(io.BytesIO(data))
    assert sorted(z.namelist()) == ["results_summary.json", "sld.csv", "time_response.csv"]
    summ = json.loads(z.read("results_summary.json"))
    assert summ["insert_material (not used in calculation)"] == "PCD"
    assert summ["insert_recommendations"]["feed"] == NOT_AVAILABLE
    assert summ["tool_bar_poisson_ratio (not used in calculation)"] == 0.30
    assert summ["stability"] == "CHATTER" and summ["feed_unit"] == "mm/rev"
    header = z.read("sld.csv").decode().splitlines()[0]
    assert "L/D = 7.00" in header and "Modified" not in header
    assert len(z.read("time_response.csv").decode().splitlines()) == r.sim.t.size + 1
    assert not re.search(r"assumption", z.read("results_summary.json").decode(), re.I)


# ------------------------------------------------------------------ GUI (Streamlit AppTest)
def _app():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=300)
    at.run()
    assert not at.exception
    return at


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption]
    return "\n".join(str(p) for p in parts)


def test_gui_inputs_and_run():
    at = _app()
    assert [r.label for r in at.radio] == ["Machining process"]          # no Solid/Modified
    labels = [s.label for s in at.selectbox]
    assert "Tool bar material" in labels and "Insert material / tool-tip material" in labels
    assert "Tool condition / type" not in _text(at)
    # final update: no property text under the dropdowns
    assert "Poisson" not in _text(at) and "Feed rate [mm/rev]" in [n.label for n in at.number_input]

    at.button[0].click().run()                                           # Run Analysis
    assert not at.exception
    txt = _text(at)
    assert "CHATTER" in txt and "Modified tool" not in txt

    at.selectbox(key="w_insert").select("PCD").run()
    assert NOT_AVAILABLE in _text(at)                    # operating-point check (reference data)
    at.selectbox(key="w_mat").select("Aluminium").run()  # material change -> recalculated
    assert not at.exception and "Inputs have changed" not in _text(at)
    assert "CHATTER" in _text(at) or "STABLE" in _text(at)
    at.radio(key="w_process").set_value("Milling").run()
    assert not at.exception
    assert "Feed rate [mm/tooth]" in [n.label for n in at.number_input]
    at.button[0].click().run()
    assert not at.exception
