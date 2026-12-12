"""
core/guidance.py
================

Operating-point GUIDANCE from catalogue data (Version 4).

These functions compare the entered operating point with the insert-material
recommendations (config/inserts.py) and the tool-bar overhang guidance
(config/tool_bar_reference.py).  They return plain messages for display.

They never change an input and never feed into the chatter model: the
stability verdict, b_lim, eigenvalues and SLD do not depend on anything here.

Cutting speed for the comparison: V = pi * D * N / 1000  [m/min], with D the
tool diameter (core/process_damping.cutting_speed).  In boring the cutting
diameter is the bore diameter, which is slightly larger than D, so the value
is a close lower estimate.
"""
from __future__ import annotations

from config.inserts import InsertMaterial, NOT_AVAILABLE
from config.materials import resolve_material_name
from config.tool_bar_reference import TOOL_BAR_REFERENCE, MATERIAL_TO_REFERENCE, DAMPED_REFERENCE
from core.process_damping import cutting_speed


def cutting_speed_m_min(diameter_mm: float, rpm: float) -> float:
    """V = pi D N / 1000 [m/min] (same formula as core/process_damping.cutting_speed)."""
    return cutting_speed(diameter_mm * 1e-3, rpm) * 60.0


def _range_status(value: float, lo: float | None, hi: float) -> str:
    if lo is not None and value < lo:
        return "below"
    if value > hi:
        return "above"
    return "within"


def insert_guidance(insert: InsertMaterial, process: str, diameter_mm: float, rpm: float,
                    feed: float, depth_mm: float) -> list[tuple[str, str, str]]:
    """Compare the operating point with the insert recommendations.

    Returns a list of (quantity, status, message); status is one of
    "within", "below", "above", "reference", "not available", "not compared".
    """
    out: list[tuple[str, str, str]] = []
    V = cutting_speed_m_min(diameter_mm, rpm)

    # cutting speed
    env = insert.speed_envelope()
    if env is None:
        out.append(("Cutting speed", "not available",
                    f"Cutting speed {V:.0f} m/min (at D = {diameter_mm:g} mm). "
                    f"Recommended speed: {NOT_AVAILABLE}."))
    elif env[0] == env[1]:
        out.append(("Cutting speed", "reference",
                    f"Cutting speed {V:.0f} m/min (at D = {diameter_mm:g} mm). Reference value "
                    f"{env[0]:g} m/min (single value, not a range)."))
    else:
        st = _range_status(V, env[0], env[1])
        out.append(("Cutting speed", st,
                    f"Cutting speed {V:.0f} m/min (at D = {diameter_mm:g} mm) is {st} the "
                    f"reference range {env[0]:g}–{env[1]:g} m/min."))

    # feed: the recommendations are per revolution (turning / boring)
    if insert.feed_mm_rev is None:
        out.append(("Feed", "not available", f"Recommended feed: {NOT_AVAILABLE}."))
    elif process != "Boring":
        out.append(("Feed", "not compared",
                    "Insert feed recommendations are given in mm/rev for turning and boring; "
                    "they are not compared with a milling feed in mm/tooth."))
    else:
        lo, hi = insert.feed_mm_rev
        st = _range_status(feed, lo, hi)
        out.append(("Feed", st, f"Feed {feed:g} mm/rev is {st} the reference range "
                                f"{lo:g}–{hi:g} mm/rev."))

    # depth of cut
    if insert.depth_mm is None:
        out.append(("Depth of cut", "not available", f"Recommended depth of cut: {NOT_AVAILABLE}."))
    else:
        lo, hi = insert.depth_mm
        st = _range_status(depth_mm, lo, hi)
        rng = f"up to {hi:g} mm" if lo is None else f"{lo:g}–{hi:g} mm"
        out.append(("Depth of cut", st, f"Depth of cut {depth_mm:g} mm is {st} the reference "
                                        f"range ({rng})."))
    return out


def overhang_guidance(material: str, overhang_mm: float, diameter_mm: float) -> list[str]:
    """Guidance messages comparing L/D with the reference overhang for the bar material.

    Never a hard limit: the calculation runs for any positive L and D.
    """
    material = resolve_material_name(material)
    ld = overhang_mm / diameter_mm
    msgs: list[str] = []
    ref_name = MATERIAL_TO_REFERENCE.get(material)
    if ref_name is None:
        msgs.append(f"No overhang guidance for {material} bars in the supplied reference.")
        return msgs
    ref = TOOL_BAR_REFERENCE[ref_name]
    if ref.max_overhang_ratio is None:
        msgs.append(f"No reliable overhang guideline for {ref_name.lower()} bars "
                    f"({ref.overhang_text}).")
        return msgs
    if ref.max_overhang_ratio is not None and ld > ref.max_overhang_ratio:
        msg = (f"L/D = {ld:.2f} exceeds the reference guidance for {ref_name.lower()} bars "
               f"({ref.overhang_text}).")
        damped_name = DAMPED_REFERENCE.get(material)
        if damped_name:
            damped = TOOL_BAR_REFERENCE[damped_name]
            if damped.max_overhang_ratio is not None:
                within = ld <= damped.max_overhang_ratio
                msg += (f" Damped bars of this type are referenced up to "
                        f"{damped.max_overhang_ratio:g} × D"
                        + (" (this L/D is within that value)." if within
                           else " (this L/D also exceeds that value)."))
        msg += " This is guidance, not a calculation limit."
        msgs.append(msg)
    else:
        msgs.append(f"L/D = {ld:.2f} is within the reference guidance for {ref_name.lower()} "
                    f"bars ({ref.overhang_text}).")
    return msgs


def overhang_warning(material: str, overhang_mm: float, diameter_mm: float) -> str | None:
    """One short line for the dashboard when L/D exceeds the bar's guideline, else None."""
    material = resolve_material_name(material)
    ref_name = MATERIAL_TO_REFERENCE.get(material)
    if ref_name is None:
        return None
    ref = TOOL_BAR_REFERENCE[ref_name]
    ld = overhang_mm / diameter_mm
    if ref.max_overhang_ratio is None or ld <= ref.max_overhang_ratio:
        return None
    return (f"L/D {ld:.2f} exceeds the {ref_name.lower()} bar guideline of "
            f"{ref.max_overhang_ratio:g} × D (guidance only; the calculated stability "
            "limit governs).")
