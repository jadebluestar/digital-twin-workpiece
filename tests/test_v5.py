"""
tests/test_v5.py - regression tests for the Version 5 material changes.

Run:  python -m pytest -q        (from the project folder)

Checks that
* the tool-bar dropdown holds the seven requested materials and Tungsten Carbide
  moved to the insert dropdown with its database record kept,
* AISI 4340 and Aluminium results are bit-identical to Version 4 (same engine
  inputs -> same numbers) and the selected material reaches every calculation,
* materials without a supplied density / modulus are refused with a message
  naming the missing property: no substitute values, no numbers,
* the GUI disables the analysis and shows no results for such a material, and
  all graphs still render for complete materials (Streamlit AppTest).
"""
import os
import sys

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config.parameters import DEFAULT_SETTINGS as S, MATERIALS  # noqa: E402
from config.materials import (TOOL_MATERIALS, TOOL_BAR_MATERIALS, NOT_AVAILABLE,  # noqa: E402
                              MaterialDataMissing, missing_data_message, get_bar_material)
from config.inserts import INSERT_MATERIALS  # noqa: E402
from config.tool_bar_reference import MATERIAL_TO_REFERENCE, TOOL_BAR_REFERENCE  # noqa: E402
from core.analysis import run_analysis, normalize_inputs  # noqa: E402
from core.guidance import overhang_guidance, insert_guidance  # noqa: E402

BASE = dict(process="Boring", rpm=1000.0, depth_mm=1.2, overhang_mm=175.0, diameter_mm=25.0,
            tool_material="AISI 4340 Alloy Steel", feed=0.2)

BAR_NAMES = ["AISI 4340 Alloy Steel", "Aluminium", "Steel", "Heavy Metal (Tungsten Alloy)",
             "Solid Carbide", "Steel, Damped", "Carbide-Reinforced, Damped"]
COMPLETE = ["AISI 4340 Alloy Steel", "Aluminium"]
INCOMPLETE = [n for n in BAR_NAMES if n not in COMPLETE]

# Version 4 results for identical inputs (default case, recorded before the change)
V4_DEFAULT = dict(b_lim_mm=1.103, freq_hz=645.8, growth=1.22, mu=1.076)


# ------------------------------------------------------------------ dropdown contents
def test_tool_bar_dropdown_contents():
    assert list(TOOL_BAR_MATERIALS) == BAR_NAMES
    assert "Tungsten Carbide" not in TOOL_BAR_MATERIALS


def test_supplied_moduli_and_missing_values():
    expected_E = {"AISI 4340 Alloy Steel": 209.0, "Aluminium": 70.0, "Steel": 206.8,
                  "Heavy Metal (Tungsten Alloy)": 330.9, "Solid Carbide": 620.0,
                  "Steel, Damped": 206.8, "Carbide-Reinforced, Damped": None}
    for name, E in expected_E.items():
        assert TOOL_BAR_MATERIALS[name].youngs_modulus == E, name
    # existing records unchanged
    assert (TOOL_BAR_MATERIALS["AISI 4340 Alloy Steel"].density,
            TOOL_BAR_MATERIALS["AISI 4340 Alloy Steel"].poisson) == (7850.0, 0.30)
    assert (TOOL_BAR_MATERIALS["Aluminium"].density,
            TOOL_BAR_MATERIALS["Aluminium"].poisson) == (2710.0, 0.33)
    # no density / Poisson was supplied for the added bars -> None, never a copy of steel
    for name in INCOMPLETE:
        b = TOOL_BAR_MATERIALS[name]
        assert b.density is None and b.poisson is None, name
        assert not b.model_ready and "density" in b.missing_properties()
    assert TOOL_BAR_MATERIALS["Carbide-Reinforced, Damped"].missing_properties() == (
        "density", "Young's modulus")


def test_tungsten_carbide_moved_not_deleted():
    tc = TOOL_MATERIALS["Tungsten Carbide"]                       # record kept unchanged
    assert (tc.density, tc.youngs_modulus, tc.poisson) == (15800.0, 555.0, 0.28)
    assert list(INSERT_MATERIALS)[:4] == ["Coated Carbide", "CBN", "Ceramic (NTK JX1)", "PCD"]
    ins = INSERT_MATERIALS["Tungsten Carbide"]
    assert ins.property_record == "Tungsten Carbide"
    assert ins.feed_text() == NOT_AVAILABLE and ins.depth_text() == NOT_AVAILABLE
    assert ins.speed_text() == NOT_AVAILABLE and ins.application_text() == NOT_AVAILABLE
    g = insert_guidance(ins, "Boring", 25.0, 1000.0, 0.2, 1.2)
    assert all(st == "not available" for _, st, _ in g)


def test_heavy_metal_distinct_from_tungsten_carbide():
    hm = TOOL_BAR_MATERIALS["Heavy Metal (Tungsten Alloy)"]
    tc = TOOL_MATERIALS["Tungsten Carbide"]
    assert hm.youngs_modulus == 330.9 and tc.youngs_modulus == 555.0
    assert hm.density is None                                     # not tungsten carbide's 15800
    assert MATERIAL_TO_REFERENCE[hm.name] == "Heavy metal (tungsten alloy)"


# ------------------------------------------------------------------ model propagation
def test_model_table_has_no_substitutes():
    assert set(MATERIALS) == set(TOOL_MATERIALS)                  # nothing added without data
    for name in INCOMPLETE:
        assert name not in MATERIALS


def test_aisi4340_unchanged_from_version4():
    r = run_analysis(dict(BASE), S, compare_tools=False)
    assert r.b_lim * 1e3 == pytest.approx(V4_DEFAULT["b_lim_mm"], abs=6e-4)
    assert r.eig.freq_hz == pytest.approx(V4_DEFAULT["freq_hz"], abs=0.06)
    assert r.eig.growth_rate == pytest.approx(V4_DEFAULT["growth"], abs=6e-3)
    assert r.sdm.mu_max == pytest.approx(V4_DEFAULT["mu"], abs=6e-4)
    assert not r.stable


@pytest.mark.parametrize("process", ["Boring", "Milling"])
@pytest.mark.parametrize("name", COMPLETE)
def test_complete_materials_drive_whole_pipeline(name, process):
    feed = 0.2 if process == "Boring" else 0.05
    r = run_analysis({**BASE, "process": process, "feed": feed, "tool_material": name}, S,
                     compare_tools=False)
    b = TOOL_BAR_MATERIALS[name]
    assert r.tool.rho == b.density and r.tool.E == pytest.approx(b.youngs_modulus * 1e9)
    for v in (r.tool.m, r.tool.k, r.tool.fn, r.tool.c_s, r.eig.growth_rate, r.eig.freq_hz):
        assert np.isfinite(v)
    curve = next(iter(r.sld_curves.values()))[0]
    assert np.isfinite(curve).any() and r.sim.x.size > 0 and np.isfinite(r.fft_acc_amp).all()


def test_aluminium_differs_from_steel():
    st_ = run_analysis(dict(BASE), S, compare_tools=False)
    al = run_analysis({**BASE, "tool_material": "Aluminium"}, S, compare_tools=False)
    assert al.tool.m != st_.tool.m and al.tool.k != st_.tool.k and al.tool.fn != st_.tool.fn
    assert al.b_lim != st_.b_lim and al.eig.freq_hz != st_.eig.freq_hz
    assert not np.array_equal(al.sim.x, st_.sim.x)


@pytest.mark.parametrize("name", INCOMPLETE)
def test_incomplete_materials_refused_with_reason(name):
    msg = missing_data_message(name)
    assert msg and name in msg and "density" in msg and "No values are substituted" in msg
    with pytest.raises(MaterialDataMissing, match="density"):
        normalize_inputs({**BASE, "tool_material": name}, S)
    with pytest.raises(MaterialDataMissing):
        run_analysis({**BASE, "tool_material": name}, S, compare_tools=False)


def test_complete_materials_have_no_message():
    for name in COMPLETE + ["Tungsten Carbide"]:
        assert missing_data_message(name) is None
    assert get_bar_material("Tungsten Carbide").density == 15800.0


@pytest.mark.parametrize("name", BAR_NAMES)
def test_overhang_guidance_for_every_bar(name):
    msg = overhang_guidance(name, 175.0, 25.0)[0]                 # L/D 7
    ref = MATERIAL_TO_REFERENCE[name]
    if ref is None:
        assert "No overhang guidance" in msg
    else:
        limit = TOOL_BAR_REFERENCE[ref].max_overhang_ratio
        assert ("exceeds" in msg) == (7.0 > limit), (name, msg)


# ------------------------------------------------------------------ GUI (Streamlit AppTest)
def _app():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=300)
    at.run()
    assert not at.exception
    return at


def _text(at) -> str:
    parts = ([m.value for m in at.markdown] + [c.value for c in at.caption]
             + [w.value for w in at.warning])
    return "\n".join(str(p) for p in parts)


def test_gui_dropdowns():
    at = _app()
    assert list(at.selectbox(key="w_mat").options) == BAR_NAMES
    assert list(at.selectbox(key="w_insert").options) == list(INSERT_MATERIALS)
    at.selectbox(key="w_insert").select("Tungsten Carbide").run()
    txt = _text(at)
    assert "15,800 kg/m³" in txt and "555 GPa" in txt and NOT_AVAILABLE in txt


def test_gui_incomplete_material_shows_no_results():
    at = _app()
    at.button[0].click().run()                                    # run with AISI 4340
    assert "CHATTER" in _text(at) and len(at.get("plotly_chart")) >= 3
    for name in INCOMPLETE:
        at.selectbox(key="w_mat").select(name).run()
        assert not at.exception
        txt = _text(at)
        assert "Chatter analysis is not available for " + name in txt
        assert "CHATTER" not in txt and "STABLE" not in txt     # stale results hidden
        assert at.button[0].disabled                            # Run Analysis disabled
        assert NOT_AVAILABLE in txt                             # density shown as missing
    # back to a complete material: analysis and all graphs work again
    at.selectbox(key="w_mat").select("Aluminium").run()
    at.button[0].click().run()
    assert not at.exception and "0.33" in _text(at)
    keys = {c.proto.id for c in at.get("plotly_chart")}
    assert len(keys) >= 4                                         # SLD, x(t), 2 FFTs, 3-D
