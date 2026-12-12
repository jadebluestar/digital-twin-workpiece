"""
tests/test_v5.py - regression tests for the material database (final update).

Run:  python -m pytest -q        (from the project folder)

Checks that
* the tool-bar database holds the supplied values (one central definition),
  with a source for every property and damping kept separate,
* each material with supplied properties runs the whole model (mass, f_n, k,
  eigenvalues, verdict, SLD, time response, FFT) in boring and milling, and the
  material trend follows f_n ~ sqrt(E/rho) from the existing equations,
* Carbide-Reinforced, Damped is refused with a short message (no substitutes),
* insert materials carry no structural properties and do not change results,
* AISI 4340 benchmark results are unchanged,
* the GUI shows no property text under the dropdowns, recalculates when the
  bar material changes, and renders all graphs (Streamlit AppTest).
"""
import io
import json
import os
import sys
import zipfile

import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from config.parameters import DEFAULT_SETTINGS as S, MATERIALS, INTERNAL_TOOL_TYPE  # noqa: E402
from config.materials import (TOOL_MATERIALS, DAMPING_DATA_SET, MaterialDataMissing,  # noqa: E402
                              missing_data_message, get_tool_material, REFERENCE_TOOL_MATERIAL)
from config.inserts import INSERT_MATERIALS, InsertMaterial  # noqa: E402
from config.tool_bar_reference import MATERIAL_TO_REFERENCE, TOOL_BAR_REFERENCE  # noqa: E402
from core.analysis import run_analysis, normalize_inputs  # noqa: E402
from core.export import build_export_zip  # noqa: E402
from core.guidance import overhang_warning, insert_guidance  # noqa: E402

BASE = dict(process="Boring", rpm=1000.0, depth_mm=1.2, overhang_mm=175.0, diameter_mm=25.0,
            tool_material="AISI 4340 Steel", feed=0.2)

SUPPLIED = {   # name: (E [GPa], density [kg/m^3], Poisson)
    "AISI 4340 Steel": (209.0, 7850.0, 0.30),
    "Steel, Damped": (209.0, 7850.0, 0.30),
    "Solid Carbide (Tungsten Carbide)": (555.0, 15800.0, 0.28),
    "Heavy Metal (Tungsten Alloy)": (330.9, 17000.0, 0.28),
}
DROPDOWN = list(SUPPLIED) + ["Carbide-Reinforced, Damped", "Aluminium"]

# Version 4 / 5 result for the default case (AISI 4340, L/D 7, 1000 rpm, 1.2 mm)
V4_DEFAULT = dict(b_lim_mm=1.103, freq_hz=645.8, growth=1.22, mu=1.076)


# ------------------------------------------------------------------ database
def test_dropdown_order_and_values():
    assert list(TOOL_MATERIALS) == DROPDOWN
    for name, (E, rho, nu) in SUPPLIED.items():
        m = TOOL_MATERIALS[name]
        assert (m.youngs_modulus, m.density, m.poisson) == (E, rho, nu), name
        assert m.model_ready and m.E_pa == pytest.approx(E * 1e9)
        assert {"density", "Young's modulus", "Poisson's ratio"} <= set(m.sources), name
        assert m.description
    assert REFERENCE_TOOL_MATERIAL == "AISI 4340 Steel"


def test_single_definition_and_si_view():
    assert set(MATERIALS) == {n for n, m in TOOL_MATERIALS.items() if m.model_ready}
    for name in SUPPLIED:
        E_pa, rho = MATERIALS[name]
        assert E_pa == TOOL_MATERIALS[name].E_pa and rho == TOOL_MATERIALS[name].density


def test_carbide_is_paper_value_not_620():
    sc = TOOL_MATERIALS["Solid Carbide (Tungsten Carbide)"]
    assert sc.youngs_modulus == 555.0 and sc.density == 15800.0


def test_heavy_metal_distinct_from_tungsten_carbide():
    hm = TOOL_MATERIALS["Heavy Metal (Tungsten Alloy)"]
    sc = TOOL_MATERIALS["Solid Carbide (Tungsten Carbide)"]
    assert (hm.youngs_modulus, hm.density) != (sc.youngs_modulus, sc.density)


def test_damping_separate_and_unchanged():
    assert DAMPING_DATA_SET == INTERNAL_TOOL_TYPE == "Modified"
    for name in SUPPLIED:
        assert TOOL_MATERIALS[name].damping == DAMPING_DATA_SET
    assert TOOL_MATERIALS["Carbide-Reinforced, Damped"].damping is None


def test_carbide_reinforced_has_no_substitutes():
    m = TOOL_MATERIALS["Carbide-Reinforced, Damped"]
    assert m.density is None and m.youngs_modulus is None and m.poisson is None
    assert "Carbide-Reinforced, Damped" not in MATERIALS
    msg = missing_data_message(m.name)
    assert msg and "must be specified before analysis" in msg and len(msg) < 160
    with pytest.raises(MaterialDataMissing):
        normalize_inputs({**BASE, "tool_material": m.name}, S)
    for name in SUPPLIED:                       # does not affect the other materials
        assert missing_data_message(name) is None


def test_old_names_still_accepted():
    assert get_tool_material("AISI 4340 Alloy Steel").name == "AISI 4340 Steel"
    assert get_tool_material("Tungsten Carbide").name == "Solid Carbide (Tungsten Carbide)"


# ------------------------------------------------------------------ model propagation
def test_aisi4340_benchmark_unchanged():
    r = run_analysis(dict(BASE), S, compare_tools=False)
    assert r.b_lim * 1e3 == pytest.approx(V4_DEFAULT["b_lim_mm"], abs=6e-4)
    assert r.eig.freq_hz == pytest.approx(V4_DEFAULT["freq_hz"], abs=0.06)
    assert r.eig.growth_rate == pytest.approx(V4_DEFAULT["growth"], abs=6e-3)
    assert r.sdm.mu_max == pytest.approx(V4_DEFAULT["mu"], abs=6e-4)
    assert r.inputs["tool_type"] == "Modified" and not r.stable


@pytest.mark.parametrize("process", ["Boring", "Milling"])
@pytest.mark.parametrize("name", list(SUPPLIED))
def test_material_runs_whole_pipeline(name, process):
    feed = 0.2 if process == "Boring" else 0.05
    r = run_analysis({**BASE, "process": process, "feed": feed, "tool_material": name}, S,
                     compare_tools=False)
    m = TOOL_MATERIALS[name]
    assert r.tool.rho == m.density and r.tool.E == pytest.approx(m.E_pa)
    for v in (r.tool.m, r.tool.fn, r.tool.k, r.tool.c_s, r.eig.growth_rate, r.eig.freq_hz,
              r.sdm.mu_max):
        assert np.isfinite(v) and v != 0
    assert isinstance(r.stable, bool)
    curve = next(iter(r.sld_curves.values()))[0]
    assert np.isfinite(curve).any()
    assert r.sim.x.size > 0 and np.isfinite(r.sim.x).all() and np.isfinite(r.fft_acc_amp).all()


@pytest.mark.parametrize("name", ["Solid Carbide (Tungsten Carbide)",
                                  "Heavy Metal (Tungsten Alloy)"])
def test_existing_equations_give_material_trend(name):
    """m ~ rho, f_n ~ sqrt(E/rho), k = m w_n^2: ratios follow from the data alone."""
    ref = run_analysis(dict(BASE), S, compare_tools=False)
    r = run_analysis({**BASE, "tool_material": name}, S, compare_tools=False)
    E, rho, _ = SUPPLIED[name]
    E0, rho0, _ = SUPPLIED["AISI 4340 Steel"]
    assert r.tool.m / ref.tool.m == pytest.approx(rho / rho0, rel=1e-12)
    assert r.tool.fn / ref.tool.fn == pytest.approx(np.sqrt((E / rho) / (E0 / rho0)), rel=1e-12)
    assert r.tool.k / ref.tool.k == pytest.approx(E / E0, rel=1e-12)
    assert r.b_lim != ref.b_lim and r.eig.freq_hz != ref.eig.freq_hz
    assert not np.array_equal(next(iter(r.sld_curves.values()))[0],
                              next(iter(ref.sld_curves.values()))[0])
    assert not np.array_equal(r.sim.x, ref.sim.x)
    if name.startswith("Heavy"):
        assert r.tool.fn < ref.tool.fn          # heavier relative to stiffness
    else:
        assert r.tool.fn > ref.tool.fn


def test_steel_damped_equals_aisi4340_structure():
    a = run_analysis(dict(BASE), S, compare_tools=False)
    b = run_analysis({**BASE, "tool_material": "Steel, Damped"}, S, compare_tools=False)
    assert (a.tool.m, a.tool.k, a.tool.fn, a.tool.zeta) == (b.tool.m, b.tool.k, b.tool.fn,
                                                            b.tool.zeta)
    assert a.b_lim == b.b_lim


# ------------------------------------------------------------------ inserts
def test_insert_list_and_no_structural_properties():
    assert list(INSERT_MATERIALS) == ["Coated Carbide", "CBN", "Ceramic (NTK JX1)", "PCD",
                                      "Tungsten Carbide"]
    fields = set(InsertMaterial.__dataclass_fields__)
    assert not fields & {"density", "youngs_modulus", "poisson", "property_record"}
    cc = INSERT_MATERIALS["Coated Carbide"]
    assert cc.speed_envelope() == (80.0, 140.0) and cc.feed_mm_rev == (0.1, 0.4)
    assert cc.depth_mm == (0.1, 5.0) and "0.2 mm/rev" in cc.starting_point
    g = {q: st for q, st, _ in insert_guidance(cc, "Boring", 25.0, 1400.0, 0.2, 1.0)}
    assert g == {"Cutting speed": "within", "Feed": "within", "Depth of cut": "within"}


@pytest.mark.parametrize("bar", ["AISI 4340 Steel", "Heavy Metal (Tungsten Alloy)"])
def test_insert_independent_of_bar(bar):
    ref = run_analysis({**BASE, "tool_material": bar}, S, compare_tools=False)
    for ins in INSERT_MATERIALS:
        r = run_analysis({**BASE, "tool_material": bar, "insert_material": ins}, S,
                         compare_tools=False)
        assert (r.tool.m, r.tool.k, r.b_lim, r.eig.growth_rate) == (
            ref.tool.m, ref.tool.k, ref.b_lim, ref.eig.growth_rate)


# ------------------------------------------------------------------ overhang guidance
def test_overhang_warnings():
    assert "4 × D" in overhang_warning("AISI 4340 Steel", 175.0, 25.0)            # L/D 7
    assert overhang_warning("Steel, Damped", 175.0, 25.0) is None                  # 10 × D
    assert overhang_warning("Solid Carbide (Tungsten Carbide)", 125.0, 25.0) is None
    assert "6 × D" in overhang_warning("Solid Carbide (Tungsten Carbide)", 175.0, 25.0)
    assert overhang_warning("Heavy Metal (Tungsten Alloy)", 400.0, 25.0) is None   # no data
    assert TOOL_BAR_REFERENCE[MATERIAL_TO_REFERENCE["Heavy Metal (Tungsten Alloy)"]] \
        .max_overhang_ratio is None
    assert overhang_warning("Aluminium", 400.0, 25.0) is None


# ------------------------------------------------------------------ export
def test_export_for_new_material():
    r = run_analysis({**BASE, "tool_material": "Heavy Metal (Tungsten Alloy)"}, S,
                     compare_tools=False)
    z = zipfile.ZipFile(io.BytesIO(build_export_zip(r, S.to_dict())))
    summ = json.loads(z.read("results_summary.json"))
    assert summ["tool_bar_material"] == "Heavy Metal (Tungsten Alloy)"
    assert summ["tool_bar_density_kg_m3"] == 17000.0
    assert summ["tool_bar_youngs_modulus_GPa"] == pytest.approx(330.9)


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


def _charts(at) -> int:
    return len(at.get("plotly_chart"))


def test_gui_dropdowns_clean():
    at = _app()
    assert list(at.selectbox(key="w_mat").options) == DROPDOWN
    assert list(at.selectbox(key="w_insert").options) == list(INSERT_MATERIALS)
    left = at.columns[0]                                          # input column
    txt = "\n".join(str(e.value) for e in list(left.markdown) + list(left.caption))
    assert "Tool bar configuration".upper() in txt.upper()        # really the input column
    for word in ("Density", "Poisson", "Young's modulus", "Application", "m/min"):
        assert word not in txt, word


def test_gui_each_material_recalculates_and_renders():
    at = _app()
    at.button[0].click().run()                                    # AISI 4340
    assert "CHATTER" in _text(at) and _charts(at) >= 5            # SLD, x(t), 2 FFT, 3-D
    seen = set()
    for name in DROPDOWN[1:4]:
        at.selectbox(key="w_mat").select(name).run()              # no Run click needed
        assert not at.exception
        txt = _text(at)
        assert "Inputs have changed" not in txt
        assert "CHATTER" in txt or "STABLE" in txt
        assert _charts(at) >= 5
        seen.add(txt)
    assert len(seen) == 3          # Steel, Damped / carbide / heavy metal give different pages
    at.selectbox(key="w_mat").select("Carbide-Reinforced, Damped").run()
    txt = _text(at)
    assert "must be specified before analysis" in txt
    assert "CHATTER" not in txt and "STABLE" not in txt and at.button[0].disabled
