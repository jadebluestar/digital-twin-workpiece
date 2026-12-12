"""
config/parameters.py
====================

SINGLE PLACE for every numerical value the model uses, with its provenance.

Source document: "Chatter in Slender Tools: Project Progress in Simple Words"
(Group B31, KLSGIT Belagavi, guide Prof. Gourav Vivek Kulkarni) — referred to
below as [PDF p.N].  Benchmark: Gopalakrishna H D, Shraddha A, G. V. Kulkarni,
chatter resistance in deep-hole boring with a modified tool, L/D 4 to 8.

Provenance tags
---------------
PROJECT     value printed in the PDF (page given).
DERIVED     computed ONLY from PDF values (derivation given).
CALIBRATED  single effective constant fitted to the PDF result table because the
            PDF does not print its components (see validation/validate.py).
STANDARD    textbook relation / handbook value (not a project number).
UNVERIFIED  "INFORMATION MISSING FROM SOURCE" — chosen only so that the
            software runs; replace with the project report value.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict, replace

MISSING = "INFORMATION MISSING FROM SOURCE"

# ===========================================================================
# PROJECT DATA (from the PDF)
# ===========================================================================
# Natural frequency and stiffness of the tool (ANSYS) at the ends of the L/D range
# [PDF p.1]: "As L/D rises from 4 to 8, the natural frequency falls from 1760 Hz to
# 449 Hz and the stiffness falls from 11.8 to 1.5 MN/m."
PROJECT_FN = {4.0: 1760.0, 8.0: 449.0}          # [Hz]   PROJECT
PROJECT_K = {4.0: 11.8e6, 8.0: 1.5e6}           # [N/m]  PROJECT
# ANSYS f_n for L/D 5, 6, 7 is NOT printed -> power-law interpolation between the
# two printed points (DERIVED; exact ANSYS values are INFORMATION MISSING FROM SOURCE)
FN_EXPONENT = math.log(PROJECT_FN[4.0] / PROJECT_FN[8.0]) / math.log(8.0 / 4.0)   # ~1.971

# Structural damping ratios used in the project [PDF p.2, Figure 1 legends]
PROJECT_ZETA = {
    "Solid":    {4: 0.013, 5: 0.001, 6: 0.053, 7: 0.045, 8: 0.005},
    "Modified": {4: 0.020, 5: 0.048, 6: 0.083, 7: 0.067, 8: 0.070},
}
# [PDF p.3 note *]: L/D 5 solid 0.001 is the paper's printed value (kept, "open question").
# [PDF p.7]: L/D 8 modified 0.07 is inferred by the project (paper prints 0.007).

# Process damping [PDF p.2]: "about 59 N·s/m at 500 rpm and 15 at 2000 rpm"
#  -> c_p proportional to 1/N:  59*500 = 29 500, 15*2000 = 30 000  (DERIVED form)
PROJECT_CP_REF = 59.0        # [N s/m] PROJECT
PROJECT_CP_REF_RPM = 500.0   # [rpm]   PROJECT

# Benchmark cut [PDF p.3, p.5]: 1000 rpm, 0.8 mm
PAPER_CUT_RPM = 1000.0
PAPER_CUT_DEPTH_MM = 0.8

# Milling set-up assumed by the project [PDF p.4]
PROJECT_MILL_TEETH = 2           # flutes
PROJECT_MILL_FEED_MM = 0.05      # mm/tooth (informational; enters only via K_t)
PROJECT_MILL_DIAMETER_MM = 25.0  # mm cutter, "same bending dynamics as the boring bar"

# Tool diameter of the project bar: 25 mm, AISI 4340 steel, 300 mm long
# (benchmark paper p.2: S25T SCLCR 09 T3).  Consistent with m = k/w_n^2 at
# L/D 4 and 8 being 0.25 x beam mass for D = 25 mm.
PROJECT_D_REF_MM = 25.0

# Boring cutting parameters of the benchmark tests (paper Table III):
# 1000 rpm, feed 0.2 mm/rev, depth 0.8 mm.  K_eff below was calibrated at this feed.
PROJECT_BORING_FEED_MM_REV = 0.2

# ---------------------------------------------------------------------------
# Tool materials: see config/materials.py (paper Table I).  MATERIALS keeps the
# (E [Pa], rho [kg/m^3]) view used by the beam formulas.
# ---------------------------------------------------------------------------
from config.materials import TOOL_MATERIALS, REFERENCE_TOOL_MATERIAL  # noqa: E402

MATERIALS = {name: (mat.E_pa, mat.density) for name, mat in TOOL_MATERIALS.items()}
# Version 5: tool-bar dropdown entries with BOTH density and E also enter the
# model table (none of the added catalogue bars have a supplied density yet, so
# this adds nothing today; incomplete entries are never given substitute values).
from config.materials import TOOL_BAR_MATERIALS  # noqa: E402
MATERIALS.update({name: (b.youngs_modulus * 1e9, b.density)
                  for name, b in TOOL_BAR_MATERIALS.items()
                  if b.model_ready and name not in MATERIALS})

STIFFNESS_MODELS = ["Project data (ANSYS f_n, k)", "Euler-Bernoulli beam"]
DAMPING_MODELS = ["Project zeta table (Fig. 1)", "Custom zeta"]
PD_MODELS = ["Project: c_p = c_ref*N_ref/N", "Literature: c_p = C_pd*b/V", "Off"]
EIGEN_METHODS = ["Semi-discretization (SDM)", "Spectral + Newton"]


@dataclass(frozen=True)
class ModelSettings:
    """All model constants (GUI units: mm, N/mm^2, rpm; converted to SI in core/)."""

    # ---- tool geometry ------------------------------------------------------------
    # Default diameter, used only when inputs give L/D instead of L and D.
    tool_diameter_mm: float = PROJECT_D_REF_MM

    # ---- tool dynamics ----------------------------------------------------------
    stiffness_model: str = STIFFNESS_MODELS[0]
    # Tool material: chosen in the GUI (inputs["tool_material"]); this is the default.
    material: str = REFERENCE_TOOL_MATERIAL
    # modal mass m = mass_coeff * rho * A * L.
    # DERIVED: 0.2504 reproduces k = 11.8 MN/m at L/D 4 (D = 25 mm, f_n = 1760 Hz).
    mass_coeff: float = 0.2504

    damping_model: str = DAMPING_MODELS[0]
    zeta_solid: float = 0.02             # [-] UNVERIFIED, only used with "Custom zeta"
    zeta_modified: float = 0.06          # [-] UNVERIFIED, only used with "Custom zeta"
    # Modified tool geometry: the PDF does not describe the modification. Its
    # results are reproduced with the SAME m, k as the solid tool and the higher
    # zeta of Fig. 1, so the default is "same section" (bore ratio 0).
    modified_bore_ratio: float = 0.0     # [-] UNVERIFIED (Euler-Bernoulli model only)
    modified_core_density: float = 0.0   # [kg/m^3] UNVERIFIED (Euler-Bernoulli model only)

    # ---- cutting process: Lambda = K_eff * b ------------------------------------------
    # CALIBRATED: least-squares fit of the 10 limits in the PDF table (1000 rpm,
    # L/D 4-8, solid+modified).  The PDF does not print the cutting coefficient
    # and force ratio separately (both MISSING); only their product matters here.
    Keff_boring: float = 411.1           # [N/mm^2] CALIBRATED (10 limits reproduced within 3.3 %)

    # milling: averaged (zeroth-order) tooth-by-tooth force, Lambda = K_t*b*N_t/(4 pi)*|alpha|
    n_teeth: int = PROJECT_MILL_TEETH    # PROJECT
    Kr: float = 0.30                     # [-] UNVERIFIED (force ratio not printed)
    # CALIBRATED: slotting, L/D 4 solid, no process damping -> 0.08 mm [PDF p.4]
    Kt_milling: float = 25900.0          # [N/mm^2] CALIBRATED (with Kr above)
    radial_immersion: float = 1.0        # [-] slotting (PROJECT shows slotting & half immersion)
    milling_mode: str = "Slotting"       # "Slotting" | "Up-milling" | "Down-milling"

    # ---- process damping ----------------------------------------------------
    pd_model: str = PD_MODELS[0]
    c_p_ref: float = PROJECT_CP_REF          # [N s/m] PROJECT
    c_p_ref_rpm: float = PROJECT_CP_REF_RPM  # [rpm]   PROJECT
    C_pd: float = 1.0e5                      # [N/m] UNVERIFIED (literature model only)

    # ---- eigenvalue method --------------------------------------------------------
    eigen_method: str = EIGEN_METHODS[0]     # primary method; the other is shown as a check

    # ---- simulation -------------------------------------------------------------
    x0_um: float = 10.0                  # [um] UNVERIFIED: initial disturbance (linear model: scale only)
    sim_max_duration: float = 1.0        # [s]
    sim_points_per_period: int = 40

    # ---- SLD ranges (PDF figures: boring 500-2500 rpm, milling 800-4000 rpm) -------
    sld_rpm_min: float = 500.0
    sld_rpm_max: float = 2500.0
    sld_mill_rpm_min: float = 800.0
    sld_mill_rpm_max: float = 4000.0
    sld_points: int = 900
    sld_depth_cap_mm: float = 10.0

    def with_updates(self, **kw) -> "ModelSettings":
        return replace(self, **kw)

    def to_dict(self) -> dict:
        return asdict(self)

    # convenience used by older call sites / tests
    @property
    def process_damping(self) -> bool:
        return self.pd_model != "Off"


DEFAULT_SETTINGS = ModelSettings()

# ---------------------------------------------------------------------------
# USER INPUTS of the Digital Twin (the only values entered in the GUI):
#   machining process, depth of cut, spindle speed, tool condition, overhang (L/D).
# Everything else in ModelSettings is an assumed / project constant.
# Default operating point = the PDF's virtual-accelerometer case [PDF p.4]:
# L/D 7 modified, 1000 rpm, 1.2 mm  (eigenvalue 646 Hz, FFT 645.5 Hz)
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# INTERNAL TOOL TYPE (Version 4)
# The Solid / Modified selector is no longer shown in the GUI.  The tool type is
# still used internally because it selects the damping-ratio row of PROJECT_ZETA
# (and the bore of the Euler-Bernoulli model).  The internal default is the
# project's modified (damped) boring bar, which was the Version 3 default
# operating point, so all default results are unchanged.  The engine
# (core/analysis.run_analysis, core/tool_model.build_tool) still accepts
# tool_type="Solid", so the project's published solid-bar results remain
# reproducible in tests/ and validation/.
# ---------------------------------------------------------------------------
INTERNAL_TOOL_TYPE = "Modified"
INTERNAL_TOOL_DESCRIPTION = "Damped (modified) boring bar, project damping table"

from config.inserts import DEFAULT_INSERT_MATERIAL  # noqa: E402

DEFAULT_INPUTS = dict(
    process="Boring",                    # "Boring" | "Milling"
    tool_type=INTERNAL_TOOL_TYPE,        # internal only (damping-ratio data set)
    rpm=1000.0,                          # spindle speed [rpm]
    depth_mm=1.2,                        # depth of cut [mm]
    overhang_mm=175.0,                   # tool overhang L [mm]   (L/D = L / D = 7)
    diameter_mm=25.0,                    # tool diameter D [mm]
    tool_material=REFERENCE_TOOL_MATERIAL,
    insert_material=DEFAULT_INSERT_MATERIAL,   # guidance only; not used by the chatter model
    feed=0.2,                            # boring: mm/rev (paper Table III); milling: mm/tooth
)
FEED_UNITS = {"Boring": "mm/rev", "Milling": "mm/tooth"}
DEFAULT_FEED = {"Boring": PROJECT_BORING_FEED_MM_REV, "Milling": PROJECT_MILL_FEED_MM}
PROJECT_LD_RANGE = (4.0, 8.0)   # L/D range covered by the project data

# ---------------------------------------------------------------------------
# Register shown in the GUI and README
# ---------------------------------------------------------------------------
PARAMETER_REGISTER = [
    ("tool_material", "Tool bar material (density, E)", "-",
     "PROJECT (paper Table I) | supplied tool-bar reference table",
     "User input. Density -> modal mass; E/density -> f_n scaling relative to AISI 4340. "
     "Materials without a supplied density or modulus are not analysed."),
    ("insert_material", "Insert material (tool tip)", "-", "PROJECT (supplied catalogue data)",
     "User input. Recommendations shown as guidance. Not currently included in the "
     "calculation (no insert-specific cutting coefficients available)."),
    ("tool_type", "Damping-ratio data set", "-", "PROJECT",
     "Internal setting (not selectable): " + INTERNAL_TOOL_DESCRIPTION + "."),
    ("stiffness_model", "f_n for L/D 5, 6, 7", "Hz", "DERIVED",
     "Power law through the PDF's 1760 Hz (L/D 4) and 449 Hz (L/D 8); exact ANSYS values: " + MISSING),
    ("mass_coeff", "Modal mass coefficient m/(rho A L)", "-", "DERIVED",
     "Reproduces k = 11.8 MN/m at L/D 4 and 1.54 MN/m at L/D 8 (PDF: 1.5)."),
    ("feed", "Feed rate", "mm/rev | mm/tooth", "PROJECT",
     "User input. Enters material removal rate. Cutting gain calibrated at 0.2 mm/rev "
     "(boring) / 0.05 mm/tooth (milling); feed dependence of K: " + MISSING),
    ("damping_model", "Damping ratio zeta per L/D", "-", "PROJECT",
     "Fig. 1 legends; non-integer L/D: linear interpolation (UNVERIFIED)."),
    ("modified_bore_ratio", "Tool bore ratio d_i/D (Euler-Bernoulli model)", "-", "UNVERIFIED",
     "Not described in the PDF; same m, k as solid reproduces the PDF table. " + MISSING),
    ("Keff_boring", "Effective cutting gain Lambda/b (boring)", "N/mm^2", "CALIBRATED",
     "Cutting coefficient and force ratio not printed separately. " + MISSING),
    ("c_p_ref", "Process damping c_p = 59 N s/m at 500 rpm, ~1/N", "N s/m", "PROJECT",
     "15 N s/m at 2000 rpm also from PDF; depth dependence not stated."),
    ("Kr", "Milling force ratio K_r", "-", "UNVERIFIED", MISSING),
    ("Kt_milling", "Milling tangential coefficient K_t", "N/mm^2", "CALIBRATED",
     "Fitted to 0.08 mm (L/D 4, slotting, no PD). Project milling force formula: " + MISSING),
    ("n_teeth", "Milling flutes", "-", "PROJECT", "2 flutes, 0.05 mm/tooth, 25 mm cutter."),
    ("x0_um", "Initial disturbance (time simulation)", "um", "UNVERIFIED",
     "Linear model: scales amplitude only, never changes stability."),
    ("C_pd", "Literature process damping coefficient", "N/m", "UNVERIFIED",
     "Only used if the literature process-damping form is selected. " + MISSING),
]

# Values from the PDF used for validation (validation/validate.py and tests)
PROJECT_LIMITS_1000RPM_MM = {   # [PDF p.3] Main results (at 1000 rpm)
    ("Solid", 4): 1.59, ("Modified", 4): 2.02,
    ("Solid", 5): 0.56, ("Modified", 5): 2.08,
    ("Solid", 6): 1.39, ("Modified", 6): 2.01,
    ("Solid", 7): 0.82, ("Modified", 7): 1.11,
    ("Solid", 8): 0.25, ("Modified", 8): 0.80,
}
PROJECT_FIT_A_C = {             # [PDF p.3] Fig. 2: b = a + c/(N/1000), 500-2500 rpm
    ("Modified", 4): (1.20, 0.83), ("Solid", 4): (0.79, 0.81),
    ("Modified", 5): (1.52, 0.57), ("Solid", 5): (0.09, 0.49),
    ("Modified", 6): (1.59, 0.42), ("Solid", 6): (1.00, 0.40),
    ("Modified", 7): (0.81, 0.30), ("Solid", 7): (0.55, 0.28),
    ("Modified", 8): (0.58, 0.23), ("Solid", 8): (0.09, 0.18),
}
PROJECT_CHATTER_CASE = dict(ld=7, tool="Modified", rpm=1000.0, depth_mm=1.2,
                            f_eig_hz=646.0, f_fft_hz=645.5)       # [PDF p.4]
PROJECT_NO_PD_LD4 = dict(boring_mm=0.75, milling_mm=0.08)          # [PDF p.4]
PROJECT_MRR_CAP1500 = {        # [PDF p.5] best safe MRR [cm^3/min], speed cap 1500 rpm
    ("Solid", 4): 25.9, ("Modified", 4): 34.7, ("Solid", 5): 8.6, ("Modified", 5): 38.2,
    ("Solid", 6): 24.6, ("Modified", 6): 37.1, ("Solid", 7): 14.3, ("Modified", 7): 19.8,
    ("Solid", 8): 4.3, ("Modified", 8): 14.0,
}
