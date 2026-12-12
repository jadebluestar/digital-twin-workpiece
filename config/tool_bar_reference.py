"""
config/tool_bar_reference.py
============================

Tool-bar REFERENCE guidance (Version 4): recommended maximum overhang and
starting cutting speed by bar type, as supplied with the Version 4
requirements.

This table is deliberately SEPARATE from the selectable tool-bar material
database (config/materials.py):

* config/materials.py  -> density, Young's modulus, Poisson's ratio that ENTER
                          the chatter calculation (TOOL_BAR_MATERIALS is the
                          GUI dropdown, Version 5).
* this module           -> catalogue guidance, used only for warnings and
                          display.

The overhang values are reference recommendations, not universal operating
limits.  The application never blocks an input because of them; it shows a
guidance message instead (core/guidance.py).
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class BarReference:
    bar_type: str
    youngs_modulus_gpa: float | None    # None -> not available
    modulus_text: str
    max_overhang_ratio: float | None    # L/D guidance; None -> not available
    overhang_text: str
    speed_text: str
    reference_ids: tuple[str, ...]
    verification: str


TOOL_BAR_REFERENCE: dict[str, BarReference] = {
    "Steel": BarReference(
        "Steel", 206.8, "206.8", 4.0, "4 × bar diameter for turning",
        "90 m/min for long steel bars; 120 m/min for short steel bars with inserts",
        ("SANDVIK_TOOL_SETUP", "SANDVIK_BORING", "KENNAMETAL_DEFLECTION", "HAAS_BARS"),
        "Overhang and speeds confirmed (Sandvik Coromant). 206.8 GPa = 30 × 10^6 psi "
        "(Kennametal). Haas gives 3 × shank diameter for steel bars."),
    "Heavy metal (tungsten alloy)": BarReference(
        "Heavy metal (tungsten alloy)", 330.9, "330.9", 6.0, "About 6:1",
        "No separate value supplied",
        ("KENNAMETAL_DEFLECTION", "CTEMAG"),
        "330.9 GPa = 48 × 10^6 psi (Kennametal). About 6:1: value requires verification."),
    "Solid carbide": BarReference(
        "Solid carbide", 620.0, "About 620", 6.0, "6 × bar diameter",
        "60 m/min for solid carbide bars with ground geometry",
        ("SANDVIK_TOOL_SETUP", "SANDVIK_BORING", "KENNAMETAL_DEFLECTION", "HAAS_BARS"),
        "Overhang and speed confirmed (Sandvik Coromant). About 620 GPa: value requires "
        "verification (a Kennametal page lists 80 × 10^6 psi ≈ 552 GPa). Haas gives "
        "5 × shank diameter for carbide bars."),
    "Steel, damped": BarReference(
        "Steel, damped", None, "Same as steel", 10.0,
        "Overhangs up to 10 × bar diameter are commonly addressed with damped boring bars",
        "No separate value supplied",
        ("SANDVIK_TURNING_SILENT", "SANDVIK_LONG_OVERHANGS"),
        "10 × bar diameter confirmed (Sandvik Coromant Silent Tools; one Sandvik table "
        "gives 7–10 ×)."),
    "Carbide-reinforced, damped": BarReference(
        "Carbide-reinforced, damped", None, "Not available", 14.0, "14 × bar diameter",
        "No separate value supplied",
        ("SANDVIK_TURNING_SILENT",),
        "14 × bar diameter confirmed (Sandvik Coromant Silent Tools)."),
}

# Which reference row describes each tool-bar material (None = no row).
# Tungsten Carbide is kept so the engine-level material still gets guidance.
MATERIAL_TO_REFERENCE: dict[str, str | None] = {
    "AISI 4340 Alloy Steel": "Steel",
    "Aluminium": None,
    "Steel": "Steel",
    "Heavy Metal (Tungsten Alloy)": "Heavy metal (tungsten alloy)",
    "Solid Carbide": "Solid carbide",
    "Steel, Damped": "Steel, damped",
    "Carbide-Reinforced, Damped": "Carbide-reinforced, damped",
    "Tungsten Carbide": "Solid carbide",
}

# Reference row for a damped bar of the same base material (the project's tool
# is a steel bar fitted with a damper).  None: no damped row, or already damped.
DAMPED_REFERENCE: dict[str, str | None] = {
    "AISI 4340 Alloy Steel": "Steel, damped",
    "Aluminium": None,
    "Steel": "Steel, damped",
    "Heavy Metal (Tungsten Alloy)": None,
    "Solid Carbide": "Carbide-reinforced, damped",
    "Steel, Damped": None,
    "Carbide-Reinforced, Damped": None,
    "Tungsten Carbide": "Carbide-reinforced, damped",
}
