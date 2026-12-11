"""
core/chatter_model.py
=====================

The regenerative chatter model of the project:

    m x''(t) + c x'(t) + (k + Lambda) x(t) - Lambda x(t - T) = 0        (PROJECT)

    m       modal mass of the tool                   [kg]     (core/tool_model.py)
    c       c_s + c_p(N[, b]): structural + process damping [N s/m]
    k       static tip stiffness of the tool         [N/m]
    Lambda  cutting-process stiffness = K_eff * b    [N/m]
    T       regeneration delay                       [s]
    b       depth of cut                             [m]

Origin of the equation: dynamic chip thickness h = h0 + x(t-T) - x(t), cutting
force F = K_f b h.  Moving the x(t) part to the left-hand side gives (k+Lambda)x,
the delayed part gives -Lambda x(t-T).

Process-specific relations
--------------------------
BORING (single-point tool, one cutting edge)
    T      = 60 / N   ("T is the time of one revolution" [PDF p.2])   [s]
    Lambda = K_eff * b ("grows in direct proportion to the depth")    [N/m]
    K_eff  = cutting coefficient x force ratio: CALIBRATED to the PDF table

MILLING (N_t teeth; "we average it over one tooth period" [PDF p.3];
         averaged zeroth-order force of Altintas-Budak, STANDARD)
    T      = 60 / (N * N_t)          (tooth-passing period) [s]
    Lambda = K_t * b * (N_t / (4 pi)) * |alpha_dir|        [N/m]
             (K_t CALIBRATED to the PDF's 0.08 mm milling limit; K_r UNVERIFIED)
    alpha_xx = 1/2 [ cos2phi - 2 K_r phi + K_r sin2phi ]  phi_st..phi_ex
    alpha_yy = 1/2 [-cos2phi - 2 K_r phi - K_r sin2phi ]  phi_st..phi_ex
    The direction (x or y) whose alpha is most negative (regenerative sign of
    the project equation) is used for the SDOF tool mode.
    For full slotting: Lambda = K_t * b * N_t * K_r / 4.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from config.parameters import ModelSettings
from core.tool_model import ToolProperties
from core.process_damping import cutting_speed, process_damping_terms


@dataclass(frozen=True)
class ChatterSystem:
    """All coefficients of the project DDE at one spindle speed (SI units)."""
    process: str
    m: float          # [kg]
    k: float          # [N/m]
    c_s: float        # [N s/m]  structural damping
    K_eff: float      # [N/m^2]  Lambda = K_eff * b
    T: float          # [s]      delay
    V: float          # [m/s]    cutting speed
    c_p0: float       # [N s/m]  speed-dependent process damping (project form)
    pd_slope: float   # [N s/m^2] dc_p/db (literature form; 0 otherwise)
    rpm: float
    n_teeth: int

    def Lambda(self, b: float) -> float:
        """Cutting-process stiffness Lambda = K_eff * b   [N/m]."""
        return self.K_eff * b

    @property
    def c0(self) -> float:
        """Depth-independent damping c_s + c_p0  [N s/m]."""
        return self.c_s + self.c_p0

    def c(self, b: float) -> float:
        """Total damping c(b) = c_s + c_p0 + (dc_p/db) b   [N s/m]."""
        return self.c_s + self.c_p0 + self.pd_slope * b


# ---------------------------------------------------------------------------
def immersion_angles(radial_immersion: float, mode: str) -> tuple[float, float]:
    """Entry/exit angles phi_st, phi_ex [rad] from a_e/D and milling mode."""
    r = min(max(radial_immersion, 1e-6), 1.0)
    if mode == "Slotting" or r >= 1.0:
        return 0.0, math.pi
    phi = math.acos(1.0 - 2.0 * r)
    if mode == "Up-milling":
        return 0.0, phi
    return math.pi - phi, math.pi                     # Down-milling


def milling_directional_factors(Kr: float, phi_st: float, phi_ex: float):
    """Averaged directional coefficients alpha_xx, alpha_yy (Altintas)."""
    def axx(p):
        return 0.5 * (math.cos(2 * p) - 2 * Kr * p + Kr * math.sin(2 * p))

    def ayy(p):
        return 0.5 * (-math.cos(2 * p) - 2 * Kr * p - Kr * math.sin(2 * p))
    return axx(phi_ex) - axx(phi_st), ayy(phi_ex) - ayy(phi_st)


def milling_force_factor(s: ModelSettings) -> tuple[float, str, str]:
    """Return (N_t/(4 pi)*|alpha|, chosen direction, warning text)."""
    phi_st, phi_ex = immersion_angles(s.radial_immersion, s.milling_mode)
    a_xx, a_yy = milling_directional_factors(s.Kr, phi_st, phi_ex)
    warn = ""
    # regenerative sign of the project equation requires alpha < 0
    cand = [(a_xx, "x (feed)"), (a_yy, "y (normal)")]
    neg = [c for c in cand if c[0] < 0]
    if neg:
        alpha, direction = min(neg, key=lambda t: t[0])
    else:
        alpha, direction = max(cand, key=lambda t: abs(t[0]))
        warn = ("Both averaged directional factors are non-negative for this immersion; "
                "|alpha| used. SDOF averaged model is questionable here.")
    return s.n_teeth / (4.0 * math.pi) * abs(alpha), direction, warn


def build_system(process: str, tool: ToolProperties, rpm: float,
                 s: ModelSettings) -> ChatterSystem:
    """Assemble the DDE coefficients for the chosen process and spindle speed."""
    if rpm <= 0:
        raise ValueError("Spindle speed must be positive.")
    if process == "Milling":
        factor, _, _ = milling_force_factor(s)
        K_eff = s.Kt_milling * 1e6 * factor           # N/mm^2 -> N/m^2
        n_t = int(s.n_teeth)
        T = 60.0 / (rpm * n_t)                        # tooth-passing period
    else:
        K_eff = s.Keff_boring * 1e6
        n_t = 1
        T = 60.0 / rpm                                # one revolution
    V = cutting_speed(tool.D, rpm)
    c_p0, slope = process_damping_terms(s, rpm, V)
    return ChatterSystem(process=process, m=tool.m, k=tool.k, c_s=tool.c_s,
                         K_eff=K_eff, T=T, V=V, c_p0=c_p0, pd_slope=slope,
                         rpm=rpm, n_teeth=n_t)
