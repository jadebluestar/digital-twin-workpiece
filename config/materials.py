"""
config/materials.py
===================

Material-property database (single source for density and Young's modulus).

Source: Gopalakrishna H D, Shraddha A, G. V. Kulkarni, "Enhancing Chatter
Resistance in Deep Hole Boring ... Length-to-Diameter (L/D) Ratio" (RVCE),
TABLE I "Material Properties" (page 2).  The table gives Young's modulus in MPa
and density in kg/mm^3; they are stored here in SI-friendly units:
    density [kg/m^3]   = table value [kg/mm^3] * 1e9
    E [GPa]            = table value [MPa] / 1000

Values are copied exactly. Nothing has been "corrected". A value that looks
inconsistent is marked with  SOURCE VALUE REQUIRES VERIFICATION.

How the tool material enters the model (see core/tool_model.py):
  * density  -> modal mass  m = 0.2504 * rho * A * L
  * E and rho -> natural frequency, by the standard beam scaling
                 f_n ~ sqrt(E / rho) relative to the AISI 4340 bar the project's
                 ANSYS frequencies were computed for (ratio = 1 for AISI 4340)
  * then      -> stiffness k = m * w_n^2, dynamic stiffness, damping c_s,
                 stability limit, SLD, time response, FFT
"""
from __future__ import annotations

from dataclasses import dataclass

VERIFY = "SOURCE VALUE REQUIRES VERIFICATION"
NOT_USED = "MATERIAL PROPERTY NOT CURRENTLY USED BY SOURCE MODEL"


@dataclass(frozen=True)
class Material:
    name: str
    density: float          # [kg/m^3]
    youngs_modulus: float   # [GPa]
    poisson: float          # [-]
    role: str               # where the material appears in the paper
    source: str
    flag: str = ""          # VERIFY / NOT_USED notes

    @property
    def E_pa(self) -> float:
        return self.youngs_modulus * 1e9


# ---------------------------------------------------------------------------
# TOOL MATERIALS - complete property records that the model can evaluate
# (drive the tool's mass, f_n and k).  Version 5: the GUI tool-bar dropdown is
# TOOL_BAR_MATERIALS below; Tungsten Carbide is selected as insert material.
# ---------------------------------------------------------------------------
TOOL_MATERIALS: dict[str, Material] = {
    "AISI 4340 Alloy Steel": Material(
        "AISI 4340 Alloy Steel", density=7850.0, youngs_modulus=209.0, poisson=0.30,
        role="Boring-bar body (solid and modified tool, S25T SCLCR 09 T3)",
        source="Paper Table I: 2.09E+05 MPa, 7.85E-06 kg/mm^3"),
    "Tungsten Carbide": Material(
        "Tungsten Carbide", density=15800.0, youngs_modulus=555.0, poisson=0.28,
        role="Cutting insert in the paper (CTC 2135, CCMT 09T304)",
        source="Paper Table I: 5.55E+05 MPa, 1.58E-05 kg/mm^3",
        flag="In the paper this is the insert material, not the bar. Version 5 selects it "
             "in the insert configuration (config/inserts.py); the record is kept here "
             "unchanged so its properties are not lost and the engine can still evaluate "
             "it (Version 3 regression tests). Damping ratios for a carbide bar are "
             "INFORMATION MISSING FROM SOURCE (steel-tool values are reused)."),
    "Aluminium": Material(
        "Aluminium", density=2710.0, youngs_modulus=70.0, poisson=0.33,
        role="Damper rod of the modified tool in the paper",
        source="Paper Table I: 7.00E+04 MPa, 2.71E-06 kg/mm^3",
        flag="In the paper this is the damper rod, not the bar. Used here as a "
             "hypothetical aluminium tool; damping ratios for it are "
             "INFORMATION MISSING FROM SOURCE (steel-tool values are reused)."),
}

# Reference material whose bar the project's ANSYS natural frequencies describe
REFERENCE_TOOL_MATERIAL = "AISI 4340 Alloy Steel"

# ---------------------------------------------------------------------------
# OTHER MATERIALS IN THE PAPER - reference only (not selectable as tool material)
# ---------------------------------------------------------------------------
REFERENCE_ONLY: dict[str, Material] = {
    "PU Rubber": Material(
        "PU Rubber", density=31.9, youngs_modulus=0.049e-3, poisson=0.279,
        role="Damper tube of the modified tool",
        source="Paper Table I: 0.049 MPa, 3.19E-08 kg/mm^3",
        flag=VERIFY + ": 3.19E-08 kg/mm^3 = 31.9 kg/m^3 is far below typical solid "
             "polyurethane. " + NOT_USED + " (the damper's effect enters through the "
             "measured damping ratio of the modified tool)."),
    "Silicone oil (1000 cSt)": Material(
        "Silicone oil (1000 cSt)", density=971.0, youngs_modulus=float("nan"), poisson=float("nan"),
        role="Damper fluid of the modified tool",
        source="Paper text p.2: viscosity 1000 cSt, density 971 kg/m^3",
        flag=NOT_USED + " (enters through the measured damping ratio)."),
}


# ---------------------------------------------------------------------------
# TOOL-BAR MATERIAL SELECTION (Version 5) - the GUI "Tool bar material" dropdown
# ---------------------------------------------------------------------------
# Values for the added bar materials are the ones supplied with the tool-bar
# reference table (config/tool_bar_reference.py, references in
# config/references.py).  That table gives Young's modulus only.  Density and
# Poisson's ratio are NOT given there, so they are stored as None and shown as
# NOT_AVAILABLE.  Nothing is copied from steel or any other material.
#
# The chatter model needs density (modal mass m = 0.2504 rho A L) and Young's
# modulus (f_n ~ sqrt(E / rho), k = m w_n^2).  A material without both cannot
# be analysed; the application says which property is missing and shows no
# numbers.  Adding a sourced density here makes the material computable with
# no other change (config/parameters.py builds the model table from this).
NOT_AVAILABLE = "Not available in supplied reference"

# Properties the chatter model requires, and why
REQUIRED_PROPERTIES = {
    "density": "modal mass m = 0.2504 ρ A L, natural frequency f_n ∝ √(E/ρ) and "
               "stiffness k = m ω_n²",
    "Young's modulus": "natural frequency f_n ∝ √(E/ρ) and stiffness k = m ω_n²",
}


@dataclass(frozen=True)
class BarMaterial:
    """One entry of the tool-bar dropdown.  None = not available in the source."""
    name: str
    density: float | None          # [kg/m^3]
    youngs_modulus: float | None   # [GPa]
    poisson: float | None          # [-] displayed only
    source: str
    note: str = ""

    def missing_properties(self) -> tuple[str, ...]:
        """Model-required properties that are not available (empty if complete)."""
        values = {"density": self.density, "Young's modulus": self.youngs_modulus}
        return tuple(k for k in REQUIRED_PROPERTIES if values[k] is None)

    @property
    def model_ready(self) -> bool:
        return not self.missing_properties()


def _from_database(name: str) -> BarMaterial:
    m = TOOL_MATERIALS[name]
    return BarMaterial(m.name, m.density, m.youngs_modulus, m.poisson, m.source, m.flag)


_SUPPLIED = "Supplied tool-bar reference table"
TOOL_BAR_MATERIALS: dict[str, BarMaterial] = {
    "AISI 4340 Alloy Steel": _from_database("AISI 4340 Alloy Steel"),
    "Aluminium": _from_database("Aluminium"),
    "Steel": BarMaterial(
        "Steel", density=None, youngs_modulus=206.8, poisson=None,
        source=_SUPPLIED + ": 206.8 GPa (Kennametal, 30 × 10^6 psi)"),
    "Heavy Metal (Tungsten Alloy)": BarMaterial(
        "Heavy Metal (Tungsten Alloy)", density=None, youngs_modulus=330.9, poisson=None,
        source=_SUPPLIED + ": 330.9 GPa (Kennametal, 48 × 10^6 psi)",
        note="Tungsten heavy alloy bar. Not the same material as Tungsten Carbide "
             "(the insert material)."),
    "Solid Carbide": BarMaterial(
        "Solid Carbide", density=None, youngs_modulus=620.0, poisson=None,
        source=_SUPPLIED + ": about 620 GPa",
        note="About 620 GPa: value requires verification (a Kennametal page lists "
             "80 × 10^6 psi ≈ 552 GPa)."),
    "Steel, Damped": BarMaterial(
        "Steel, Damped", density=None, youngs_modulus=206.8, poisson=None,
        source=_SUPPLIED + ": modulus same as steel (206.8 GPa)"),
    "Carbide-Reinforced, Damped": BarMaterial(
        "Carbide-Reinforced, Damped", density=None, youngs_modulus=None, poisson=None,
        source=_SUPPLIED + ": modulus not available"),
}


def get_bar_material(name: str) -> BarMaterial:
    """Tool-bar dropdown entry, or a complete database record (e.g. Tungsten Carbide)."""
    if name in TOOL_BAR_MATERIALS:
        return TOOL_BAR_MATERIALS[name]
    if name in TOOL_MATERIALS:
        return _from_database(name)
    raise KeyError(f"Unknown tool material '{name}'. Available: {list(TOOL_BAR_MATERIALS)}")


def missing_data_message(name: str) -> str | None:
    """Plain explanation when the chatter analysis cannot run for a material, else None."""
    missing = get_bar_material(name).missing_properties()
    if not missing:
        return None
    parts = "; ".join(f"{p} (needed for {REQUIRED_PROPERTIES[p]})" for p in missing)
    return (f"Chatter analysis is not available for {name}: {parts} "
            f"{'is' if len(missing) == 1 else 'are'} not available in the supplied reference. "
            "No values are substituted from other materials, so no results are shown.")


class MaterialDataMissing(ValueError):
    """Raised when the model is asked to evaluate a material with missing properties."""


def require_model_data(name: str) -> None:
    msg = missing_data_message(name)
    if msg:
        raise MaterialDataMissing(msg)


def get_tool_material(name: str) -> Material:
    """Look up a tool material by name (raises KeyError with the valid names)."""
    try:
        return TOOL_MATERIALS[name]
    except KeyError as exc:
        raise KeyError(f"Unknown tool material '{name}'. Available: {list(TOOL_MATERIALS)}") from exc
