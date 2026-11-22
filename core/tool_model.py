"""
core/tool_model.py
==================

Slender tool (end mill / boring bar) reduced to ONE bending mode at the tip:
mass m, stiffness k, damper c  [PDF p.1: "The tool is a mass, a spring and a
damper ... The mass comes from the tool size. The stiffness comes from the
ANSYS natural frequency. The damper comes from the damping ratio"].

    L/D = L / D                                                  (PROJECT)

Model A - "Project data (ANSYS f_n, k)"  (default)
    f_n(L/D) = 1760 Hz * (L/D / 4)^(-p) * (D_ref / D),
               p = ln(1760/449)/ln 2 = 1.971  -> 449 Hz at L/D 8   (PROJECT end points,
               power-law interpolation for L/D 5-7 is DERIVED)
    m        = mu * rho * (pi D^2 / 4) * L     ("mass from tool size")
               mu = 0.2504 DERIVED so that k(L/D 4) = 11.8 MN/m
    k        = m * (2 pi f_n)^2                ("stiffness from ANSYS f_n")
               -> 11.8 MN/m at L/D 4, 1.54 MN/m at L/D 8 (PDF: 1.5)

    TOOL MATERIAL (Version 3).  The ANSYS frequencies describe the project's
    AISI 4340 steel bar.  For another tool material the frequency is scaled with
    the standard Euler-Bernoulli result for an identical geometry,
        f_n  proportional to  sqrt(E / rho)
    so  f_n = f_n,ANSYS(L/D, D) * sqrt( (E/rho) / (E/rho)_AISI4340 ).
    For AISI 4340 the factor is exactly 1 -> the project values are unchanged.
    Density enters the modal mass m = mu * rho * A * L ("mass from tool size").
    Consequences: m ~ rho, f_n ~ sqrt(E/rho), k = m w_n^2 ~ E (as k = 3EI/L^3).

Model B - "Euler-Bernoulli beam" (any geometry; STANDARD)
    I = pi (D^4 - d_i^4)/64,  k = 3 E I / L^3,
    w_n = (1.8751)^2 sqrt(E I / (rho_l L^4)),  m = k / w_n^2

Damping (both models)
    zeta from the project table [PDF Fig. 1] (or custom), c_s = 2 zeta sqrt(k m)
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from config.parameters import (MATERIALS, REFERENCE_TOOL_MATERIAL, ModelSettings, PROJECT_FN, FN_EXPONENT,
                               PROJECT_ZETA, PROJECT_D_REF_MM, STIFFNESS_MODELS,
                               DAMPING_MODELS)

BETA1_L = 1.8751040687  # first root of 1 + cos(bL) cosh(bL) = 0 (cantilever)


@dataclass(frozen=True)
class ToolProperties:
    """Geometric + modal properties of the tool (SI units)."""
    tool_type: str
    L: float            # overhang [m]
    D: float            # outer diameter [m]
    d_i: float          # inner (bore) diameter [m]
    L_over_D: float     # [-]
    E: float            # [Pa]
    rho: float          # [kg/m^3]
    I: float            # [m^4]
    A: float            # [m^2]
    rho_l: float        # mass per length [kg/m]
    k: float            # static tip stiffness [N/m]
    wn: float           # natural frequency [rad/s]
    fn: float           # natural frequency [Hz]
    m: float            # modal mass [kg]
    zeta: float         # structural damping ratio [-]
    c_s: float          # structural damping coefficient [N s/m]


def ld_ratio(overhang_mm: float, diameter_mm: float) -> float:
    """L/D = tool overhang / tool diameter (standard definition)."""
    return overhang_mm / diameter_mm


def project_zeta(tool_type: str, LD: float) -> float:
    """Damping ratio from the project table [PDF Fig. 1].

    Integer L/D 4..8: table value. Between: linear interpolation (ASSUMPTION).
    Outside 4..8: clamped to the nearest end (ASSUMPTION).
    """
    tab = PROJECT_ZETA[tool_type]
    x = min(max(LD, 4.0), 8.0)
    lo = int(math.floor(x)); hi = min(lo + 1, 8)
    if lo == hi or abs(x - lo) < 1e-12:
        return tab[lo]
    return tab[lo] + (tab[hi] - tab[lo]) * (x - lo)


def project_natural_frequency(LD: float, D_mm: float) -> float:
    """f_n [Hz] from the PDF's ANSYS end points (power law, geometric scaling in D)."""
    return PROJECT_FN[4.0] * (LD / 4.0) ** (-FN_EXPONENT) * (PROJECT_D_REF_MM / D_mm)


def material_frequency_factor(material: str) -> float:
    """sqrt((E/rho) / (E/rho)_AISI4340): beam-theory scaling of f_n with tool material."""
    E, rho = MATERIALS[material]
    E0, rho0 = MATERIALS[REFERENCE_TOOL_MATERIAL]
    return math.sqrt((E / rho) / (E0 / rho0))


def build_tool(tool_type: str, overhang_mm: float, diameter_mm: float,
               s: ModelSettings, material: str | None = None) -> ToolProperties:
    """Return the SDOF modal model of a solid or modified slender tool.

    tool_type   : "Solid" or "Modified"
    overhang_mm : clamped length L [mm]
    diameter_mm : outer diameter D [mm]
    material    : tool material name (config/materials.py); default s.material
    """
    if overhang_mm <= 0 or diameter_mm <= 0:
        raise ValueError("Overhang and diameter must be positive.")
    material = material or s.material
    E, rho = MATERIALS[material]
    L = overhang_mm * 1e-3
    D = diameter_mm * 1e-3
    LD = L / D

    if s.stiffness_model == STIFFNESS_MODELS[0]:
        # ---- Model A: project data ------------------------------------------------
        d_i = 0.0                         # modified tool: same m, k (see config)
        A = math.pi * D**2 / 4.0
        I = math.pi * D**4 / 64.0
        rho_l = rho * A
        fn = project_natural_frequency(LD, diameter_mm) * material_frequency_factor(material)
        wn = 2 * math.pi * fn
        m = s.mass_coeff * rho * A * L
        k = m * wn**2
    else:
        # ---- Model B: Euler-Bernoulli cantilever ----------------------------------
        d_i = s.modified_bore_ratio * D if tool_type == "Modified" else 0.0
        core_rho = s.modified_core_density if tool_type == "Modified" else 0.0
        I = math.pi * (D**4 - d_i**4) / 64.0
        A = math.pi * (D**2 - d_i**2) / 4.0
        rho_l = rho * A + core_rho * math.pi * d_i**2 / 4.0
        k = 3.0 * E * I / L**3
        wn = BETA1_L**2 * math.sqrt(E * I / (rho_l * L**4))
        m = k / wn**2

    if s.damping_model == DAMPING_MODELS[0]:
        zeta = project_zeta(tool_type, LD)
    else:
        zeta = s.zeta_modified if tool_type == "Modified" else s.zeta_solid
    c_s = 2.0 * zeta * math.sqrt(k * m)

    return ToolProperties(tool_type=tool_type, L=L, D=D, d_i=d_i, L_over_D=LD,
                          E=E, rho=rho, I=I, A=A, rho_l=rho_l, k=k, wn=wn,
                          fn=wn / (2 * math.pi), m=m, zeta=zeta, c_s=c_s)


def first_mode_shape(xi):
    """Normalised first cantilever mode shape phi(xi), xi = s/L from the clamp.

    phi(1) = 1 at the free tip.  Used only for 3-D visualisation of deflection.
    """
    import numpy as np
    b = BETA1_L
    sigma = (math.cosh(b) + math.cos(b)) / (math.sinh(b) + math.sin(b))
    xi = np.asarray(xi, dtype=float)
    phi = (np.cosh(b * xi) - np.cos(b * xi)) - sigma * (np.sinh(b * xi) - np.sin(b * xi))
    tip = (math.cosh(b) - math.cos(b)) - sigma * (math.sinh(b) - math.sin(b))
    return phi / tip
