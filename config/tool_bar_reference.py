"""
config/tool_bar_reference.py
============================

Tool-bar REFERENCE guidance (Version 4): recommended maximum overhang and
starting cutting speed by bar type, as supplied with the Version 4
requirements.

This table is deliberately SEPARATE from the selectable tool-bar material
database (config/materials.py):

* config/materials.py  -> density, Young's modulus, Poisson's ratio that ENTER
                          the chatter calculation (the only place they are
                          defined; this module holds no material properties).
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
    max_overhang_ratio: float | None    # L/D guideline for warnings; None -> no warning
    overhang_text: str
    speed_text: str
    reference_ids: tuple[str, ...]
    verification: str


TOOL_BAR_REFERENCE: dict[str, BarReference] = {
    "Steel": BarReference(
        "Steel", 4.0, "4 × bar diameter for turning",
        "90 m/min for long steel bars; 120 m/min for short steel bars with inserts",
        ("SANDVIK_TOOL_SETUP", "SANDVIK_BORING", "KENNAMETAL_DEFLECTION", "HAAS_BARS"),
        "Overhang and speeds confirmed (Sandvik Coromant). Haas gives 3 × shank diameter "
        "for steel bars."),
    "Heavy metal (tungsten alloy)": BarReference(
        "Heavy metal (tungsten alloy)", None,
        "About 6:1 (value requires verification; not used for warnings)",
        "No separate value supplied",
        ("KENNAMETAL_DEFLECTION", "CTEMAG"),
        "About 6:1: value requires verification, so no overhang warning is given for "
        "heavy-metal bars."),
    "Solid carbide": BarReference(
        "Solid carbide", 6.0, "About 5–6 × bar diameter",
        "60 m/min for solid carbide bars with ground geometry",
        ("SANDVIK_TOOL_SETUP", "SANDVIK_BORING", "KENNAMETAL_DEFLECTION", "HAAS_BARS"),
        "6 × D and 60 m/min confirmed (Sandvik Coromant); Haas gives 5 × shank diameter "
        "for carbide bars. Warning above 6 × D."),
    "Steel, damped": BarReference(
        "Steel, damped", 10.0,
        "Overhangs up to 10 × bar diameter are commonly addressed with damped boring bars",
        "No separate value supplied",
        ("SANDVIK_TURNING_SILENT", "SANDVIK_LONG_OVERHANGS"),
        "10 × bar diameter confirmed (Sandvik Coromant Silent Tools; one Sandvik table "
        "gives 7–10 ×)."),
    "Carbide-reinforced, damped": BarReference(
        "Carbide-reinforced, damped", 14.0, "14 × bar diameter",
        "No separate value supplied",
        ("SANDVIK_TURNING_SILENT",),
        "14 × bar diameter confirmed (Sandvik Coromant Silent Tools)."),
}

# Which reference row describes each tool-bar material (None = no row).
MATERIAL_TO_REFERENCE: dict[str, str | None] = {
    "AISI 4340 Steel": "Steel",
    "Steel, Damped": "Steel, damped",
    "Solid Carbide (Tungsten Carbide)": "Solid carbide",
    "Heavy Metal (Tungsten Alloy)": "Heavy metal (tungsten alloy)",
    "Carbide-Reinforced, Damped": "Carbide-reinforced, damped",
    "Aluminium": None,
}

# Reference row for a damped bar of the same base material (None: no damped
# row, or the bar is already damped).
DAMPED_REFERENCE: dict[str, str | None] = {
    "AISI 4340 Steel": "Steel, damped",
    "Steel, Damped": None,
    "Solid Carbide (Tungsten Carbide)": "Carbide-reinforced, damped",
    "Heavy Metal (Tungsten Alloy)": None,
    "Carbide-Reinforced, Damped": None,
    "Aluminium": None,
}
