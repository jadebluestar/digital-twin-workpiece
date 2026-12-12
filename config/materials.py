"""
config/materials.py
===================

Central material database: the ONLY place where material properties are
defined.  Every other module (model, GUI, export, tests) reads them from here.

Units: density [kg/m^3], Young's modulus [GPa] (E_pa gives Pa for the
calculation engine), Poisson's ratio [-].

How the tool-bar material enters the model (see core/tool_model.py):
  * density   -> modal mass        m   = 0.2504 * rho * A * L
  * E and rho -> natural frequency f_n = f_n,ANSYS(L/D, D) * sqrt((E/rho) / (E/rho)_AISI4340)
                 (beam scaling relative to the AISI 4340 bar the project's ANSYS
                 frequencies were computed for; factor = 1 for AISI 4340)
  * m, f_n    -> stiffness         k   = m * w_n^2
  * then      -> damping c_s = 2 zeta sqrt(k m), dynamic stiffness, eigenvalues,
                 stability limit, SLD, time response, FFT
Poisson's ratio is stored and exported but no equation of the model uses it.

Damping is kept separate from density and E: each material names the
damping-ratio data set of the project it uses (config/parameters.py,
PROJECT_ZETA).  Measured damping ratios exist only for the project's AISI 4340
bars, so every bar uses the project's existing configuration (the damped /
modified bar table, DAMPING_DATA_SET); no material-specific damping ratios
are invented.  zeta stays configurable in Advanced Model Settings.

A property that is not known is stored as None.  A bar without density or
Young's modulus cannot be analysed: the application says so and shows no
numbers.  Values are never copied from another material to fill a gap.
"""
from __future__ import annotations

from dataclasses import dataclass, field

VERIFY = "SOURCE VALUE REQUIRES VERIFICATION"
NOT_USED = "MATERIAL PROPERTY NOT CURRENTLY USED BY SOURCE MODEL"
NOT_AVAILABLE = "Not available in supplied reference"

# Project damping-ratio data set used by the bars (= config.parameters.INTERNAL_TOOL_TYPE;
# a test checks the two agree).
DAMPING_DATA_SET = "Modified"

PAPER = "Base paper, Table I"
SUPPLIED = "Supplied material table"

# Properties the chatter model requires, and why
REQUIRED_PROPERTIES = {
    "density": "modal mass and natural frequency",
    "Young's modulus": "natural frequency and stiffness",
}


@dataclass(frozen=True)
class Material:
    name: str
    density: float | None           # [kg/m^3]   None = not available
    youngs_modulus: float | None    # [GPa]      None = not available
    poisson: float | None           # [-]        stored / exported only
    damping: str | None             # project damping-ratio data set (PROJECT_ZETA key)
    description: str                # material description or grade
    sources: dict = field(default_factory=dict)   # property -> source
    role: str = ""                  # use in the base paper ("Use in paper" column)
    flag: str = ""                  # VERIFY / NOT_USED / data notes

    @property
    def E_pa(self) -> float:
        if self.youngs_modulus is None:
            raise ValueError(f"Young's modulus of {self.name} is not available")
        return self.youngs_modulus * 1e9

    @property
    def source(self) -> str:
        return "; ".join(f"{k}: {v}" for k, v in self.sources.items())

    def missing_properties(self) -> tuple[str, ...]:
        """Model-required properties that are not available (empty if complete)."""
        values = {"density": self.density, "Young's modulus": self.youngs_modulus}
        return tuple(k for k in REQUIRED_PROPERTIES if values[k] is None)

    @property
    def model_ready(self) -> bool:
        return not self.missing_properties() and self.damping is not None


# ---------------------------------------------------------------------------
# TOOL-BAR MATERIALS - the "Tool bar material" dropdown, in display order
# ---------------------------------------------------------------------------
TOOL_MATERIALS: dict[str, Material] = {
    "AISI 4340 Steel": Material(
        "AISI 4340 Steel", density=7850.0, youngs_modulus=209.0, poisson=0.30,
        damping=DAMPING_DATA_SET,
        description="AISI 4340 alloy steel boring-bar body",
        sources={"density": PAPER + " (7.85E-06 kg/mm^3)",
                 "Young's modulus": PAPER + " (2.09E+05 MPa)",
                 "Poisson's ratio": SUPPLIED + " (" + PAPER + ")"},
        role="Boring-bar body (solid and modified tool, S25T SCLCR 09 T3)"),
    "Steel, Damped": Material(
        "Steel, Damped", density=7850.0, youngs_modulus=209.0, poisson=0.30,
        damping=DAMPING_DATA_SET,
        description="Damped boring bar: AISI 4340 steel body with the project's damper "
                    "(PU-rubber tube, silicone oil, aluminium rod)",
        sources={"density": SUPPLIED + ": same steel body as AISI 4340 (" + PAPER + ")",
                 "Young's modulus": SUPPLIED + ": same steel body as AISI 4340 (" + PAPER + ")",
                 "Poisson's ratio": SUPPLIED + ": same steel body as AISI 4340",
                 "damping": "Project damping table for the modified (damped) bar"},
        role="Modified (damped) tool of the project"),
    "Solid Carbide (Tungsten Carbide)": Material(
        "Solid Carbide (Tungsten Carbide)", density=15800.0, youngs_modulus=555.0, poisson=0.28,
        damping=DAMPING_DATA_SET,
        description="Cemented tungsten carbide (WC) bar. Not the same material as heavy "
                    "tungsten alloy.",
        sources={"density": PAPER + " (1.58E-05 kg/mm^3)",
                 "Young's modulus": PAPER + " (5.55E+05 MPa)",
                 "Poisson's ratio": SUPPLIED + " (" + PAPER + ")",
                 "damping": "No measured damping for a carbide bar; project damping table "
                            "reused"},
        role="Cutting-insert material in the paper (CTC 2135, CCMT 09T304)",
        flag="Damping ratios for a carbide bar are INFORMATION MISSING FROM SOURCE "
             "(steel-tool values are reused)."),
    "Heavy Metal (Tungsten Alloy)": Material(
        "Heavy Metal (Tungsten Alloy)", density=17000.0, youngs_modulus=330.9, poisson=0.28,
        damping=DAMPING_DATA_SET,
        description="Tungsten heavy alloy bar. Not the same material as tungsten carbide.",
        sources={"density": SUPPLIED + ": tungsten heavy-alloy data sheet",
                 "Young's modulus": SUPPLIED + ": Kennametal boring-bar data "
                                    "(48 × 10^6 psi = 330.9 GPa)",
                 "Poisson's ratio": SUPPLIED + ": approximate value",
                 "damping": "No measured damping for a heavy-metal bar; project damping "
                            "table reused"},
        role="Not in the paper",
        flag="Poisson's ratio approximate (not used by the model). Damping ratios for a "
             "heavy-metal bar are INFORMATION MISSING FROM SOURCE."),
    "Carbide-Reinforced, Damped": Material(
        "Carbide-Reinforced, Damped", density=None, youngs_modulus=None, poisson=None,
        damping=None,
        description="Steel body with a carbide core. Effective properties depend on the "
                    "geometry, proportions and construction of the bar.",
        sources={"all properties": "No verified single set of properties; must be specified "
                                   "for the actual bar"},
        role="Not in the paper"),
    "Aluminium": Material(
        "Aluminium", density=2710.0, youngs_modulus=70.0, poisson=0.33,
        damping=DAMPING_DATA_SET,
        description="Aluminium bar (hypothetical as a boring bar)",
        sources={"density": PAPER + " (2.71E-06 kg/mm^3)",
                 "Young's modulus": PAPER + " (7.00E+04 MPa)",
                 "Poisson's ratio": "Project material database"},
        role="Damper rod of the modified tool in the paper",
        flag="Damping ratios for an aluminium tool are INFORMATION MISSING FROM SOURCE "
             "(steel-tool values are reused)."),
}

# Reference material whose bar the project's ANSYS natural frequencies describe
REFERENCE_TOOL_MATERIAL = "AISI 4340 Steel"

# Names used by earlier versions (exported settings, old scripts) -> current name
MATERIAL_ALIASES = {
    "AISI 4340 Alloy Steel": "AISI 4340 Steel",
    "Tungsten Carbide": "Solid Carbide (Tungsten Carbide)",
}

# ---------------------------------------------------------------------------
# OTHER MATERIALS IN THE PAPER - damper components, reference only (not bars)
# ---------------------------------------------------------------------------
REFERENCE_ONLY: dict[str, Material] = {
    "PU Rubber": Material(
        "PU Rubber", density=31.9, youngs_modulus=0.049e-3, poisson=0.279, damping=None,
        description="Polyurethane rubber damper tube",
        sources={"all properties": "Paper Table I: 0.049 MPa, 3.19E-08 kg/mm^3"},
        role="Damper tube of the modified tool",
        flag=VERIFY + ": 3.19E-08 kg/mm^3 = 31.9 kg/m^3 is far below typical solid "
             "polyurethane. " + NOT_USED + " (the damper's effect enters through the "
             "measured damping ratio of the modified tool)."),
    "Silicone oil (1000 cSt)": Material(
        "Silicone oil (1000 cSt)", density=971.0, youngs_modulus=None, poisson=None,
        damping=None, description="Damper fluid, viscosity 1000 cSt",
        sources={"density": "Paper text p.2: viscosity 1000 cSt, density 971 kg/m^3"},
        role="Damper fluid of the modified tool",
        flag=NOT_USED + " (enters through the measured damping ratio)."),
}


def resolve_material_name(name: str) -> str:
    return MATERIAL_ALIASES.get(name, name)


def get_tool_material(name: str) -> Material:
    """Look up a tool-bar material by name (raises KeyError with the valid names)."""
    try:
        return TOOL_MATERIALS[resolve_material_name(name)]
    except KeyError as exc:
        raise KeyError(f"Unknown tool material '{name}'. Available: {list(TOOL_MATERIALS)}") from exc


def missing_data_message(name: str) -> str | None:
    """Short explanation when the chatter analysis cannot run for a material, else None."""
    m = get_tool_material(name)
    if m.model_ready:
        return None
    missing = ", ".join(m.missing_properties()) or "damping configuration"
    return (f"{m.name}: structural properties must be specified before analysis "
            f"({missing} not available).")


class MaterialDataMissing(ValueError):
    """Raised when the model is asked to evaluate a material with missing properties."""


def require_model_data(name: str) -> None:
    msg = missing_data_message(name)
    if msg:
        raise MaterialDataMissing(msg)
