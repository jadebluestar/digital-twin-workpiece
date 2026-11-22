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
# TOOL MATERIALS - selectable in the GUI (drive the tool's mass, f_n and k)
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
        flag="In the paper this is the insert material, not the bar. Used here as a "
             "hypothetical carbide bar; damping ratios for a carbide bar are "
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


def get_tool_material(name: str) -> Material:
    """Look up a tool material by name (raises KeyError with the valid names)."""
    try:
        return TOOL_MATERIALS[name]
    except KeyError as exc:
        raise KeyError(f"Unknown tool material '{name}'. Available: {list(TOOL_MATERIALS)}") from exc
