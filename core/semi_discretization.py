"""
core/semi_discretization.py
===========================

SEMI-DISCRETIZATION METHOD (SDM) for the project equation
(zeroth-order SDM, Insperger & Stepan, 2002; "Semi-Discretization for Time-Delay
Systems", Springer 2011).

    m x'' + c x' + (k + Lambda) x - Lambda x(t - T) = 0

Idea in plain words
-------------------
The delay T (one revolution, or one tooth period in milling) is cut into n small
time steps  dt = T / n.  Inside each small step the "present" part of the
equation is solved EXACTLY, while the delayed term x(t - T) is frozen at the
average of the two stored past values.  The whole history of the last
revolution is then carried in one long state vector, and one step of the
equation becomes one matrix multiplication:

        z_{i+1} = D z_i

The eigenvalues of D tell us if the vibration grows or dies.

Step by step
------------
1. State-space form, y = [x, x']:
       y' = A y(t) + B y(t - T)
       A = [[0, 1], [-(k+Lambda)/m, -c/m]],   B = [[0, 0], [Lambda/m, 0]]
2. Time step:            dt = T / n
3. Exact step of the present part:
       P = e^{A dt}                         (2x2 matrix exponential)
       R = (P - I) A^{-1} [0, Lambda/m]^T    (effect of the delayed term)
4. Delayed term on the step (delay = n dt exactly -> weights 1/2, 1/2):
       x(t - T) ~ 0.5 x_{i-n+1} + 0.5 x_{i-n}
5. One step:
       y_{i+1} = P y_i + R (0.5 x_{i-n+1} + 0.5 x_{i-n})
6. Augmented state  z_i = [x_i, x'_i, x_{i-1}, x_{i-2}, ..., x_{i-n}]  (n+2 values)
   and the step matrix D:  z_{i+1} = D z_i
     rows 0-1 : [P | 0 ... 0.5R 0.5R]
     row 2    : x_i copied into the slot of x_{i-1}
     rows 3.. : every older value shifted down one slot
7. Results
     Floquet (transition) matrix over one revolution:  Phi = D^n
     Floquet multipliers mu = eig(Phi):   |mu| < 1 stable,  |mu| > 1 chatter
     Because the coefficients do not change in time (boring; averaged milling),
     each eigenvalue nu of D is nu = e^{lambda dt}, so the eigenvalues of the
     equation follow directly:
         lambda = ln(nu) / dt
         growth rate     sigma = Re(lambda) = ln|nu| / dt
         chatter freq.   f     = Im(lambda) / 2pi = arg(nu) / (2 pi dt)
     and |mu| = e^{sigma T}.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
from scipy.linalg import expm

from core.chatter_model import ChatterSystem


@dataclass
class SDMResult:
    lam: complex            # dominant eigenvalue [1/s] (extrapolated if requested)
    growth_rate: float      # Re(lambda) [1/s]
    freq_hz: float          # Im(lambda)/2pi [Hz]
    mu_max: float           # largest Floquet multiplier magnitude over one period
    stable: bool
    n: int                  # steps per delay
    dt: float               # step [s]
    P: np.ndarray           # e^{A dt}
    R: np.ndarray           # delayed-term vector
    spectrum: np.ndarray    # converged SDM eigenvalues lambda (Im >= 0), sorted


def sdm_matrices(m: float, c: float, k: float, Lam: float, T: float, n: int):
    """Build A, P, R and the one-step matrix D (size n+2)."""
    dt = T / n
    A = np.array([[0.0, 1.0], [-(k + Lam) / m, -c / m]])
    Bcol = np.array([0.0, Lam / m])
    P = expm(A * dt)
    R = (P - np.eye(2)) @ np.linalg.solve(A, Bcol)
    size = n + 2
    D = np.zeros((size, size))
    D[0:2, 0:2] = P

    def col(j):            # column index of x_{i-j}
        return 0 if j == 0 else 1 + j
    D[0:2, col(n - 1)] += 0.5 * R      # weight on x_{i-n+1}
    D[0:2, col(n)] += 0.5 * R          # weight on x_{i-n}
    D[2, 0] = 1.0                      # x_{i}   -> slot x_{i-1}
    for j in range(2, n + 1):          # x_{i-j+1} -> slot x_{i-j}
        D[1 + j, 1 + j - 1] = 1.0
    return A, P, R, D, dt


def sdm_eigen_matrix(sys: ChatterSystem, b: float, n: int) -> SDMResult:
    """SDM with the FULL (n+2)x(n+2) step matrix D (teaching / checking; slow for big n)."""
    m, k, T = sys.m, sys.k, sys.T
    _, P, R, D, dt = sdm_matrices(m, sys.c(b), k, sys.Lambda(b), T, n)
    nu = np.linalg.eigvals(D)
    nu = nu[np.abs(nu) > 1e-12]
    lam = np.log(nu.astype(complex)) / dt
    lam = np.where(lam.imag < 0, np.conj(lam), lam)
    lam = lam[np.argsort(-lam.real)]
    ld = lam[0]
    return SDMResult(lam=complex(ld), growth_rate=float(ld.real),
                     freq_hz=float(ld.imag / (2 * np.pi)), mu_max=float(np.exp(ld.real * T)),
                     stable=bool(ld.real < 0), n=n, dt=dt, P=P, R=R, spectrum=lam)


def sdm_char(lam, P, R, dt, T):
    """det(nu I - P - w R e1^T) with nu = e^{lambda dt}, w = 0.5 (nu+1) e^{-lambda T}."""
    nu = np.exp(lam * dt)
    w = 0.5 * (nu + 1.0) * np.exp(-lam * T)
    return (nu - P[0, 0] - w * R[0]) * (nu - P[1, 1]) - P[0, 1] * (P[1, 0] + w * R[1])


def sdm_steps(sys: ChatterSystem, wn: float, rad_per_step: float = 0.02) -> int:
    """Steps per delay so that w_n * dt <= rad_per_step."""
    return max(int(np.ceil(wn * sys.T / rad_per_step)), 50)


def sdm_eigen(sys: ChatterSystem, b: float, n: int | None = None) -> SDMResult:
    """Dominant eigenvalue by semi-discretization (2x2 determinant form of eig(D)).

    b : depth of cut [m];  n : steps per delay (auto if None).
    """
    m, k, T = sys.m, sys.k, sys.T
    c = sys.c(b)
    Lam = sys.Lambda(b)
    wn = np.sqrt((k + Lam) / m)
    if n is None:
        n = sdm_steps(sys, wn)
    dt = T / n
    A = np.array([[0.0, 1.0], [-(k + Lam) / m, -c / m]])
    P = expm(A * dt)
    R = (P - np.eye(2)) @ np.linalg.solve(A, np.array([0.0, Lam / m]))

    # starting points: along the frequency axis, spacing pi/(2T), 0.05..3 w_n
    zeta = c / (2 * np.sqrt((k + Lam) * m))
    n_seed = int(min(max(3 * wn / (np.pi / (2 * T)), 40), 6000))
    w0 = np.linspace(0.05 * wn, 3 * wn, n_seed)
    z = np.concatenate([1j * w0, -zeta * wn + 1j * w0[:: max(1, n_seed // 400)]]).astype(complex)
    scale = abs(sdm_char(np.array([1j * wn]), P, R, dt, T)[0]) + 1e-30
    h = 1e-6 * wn
    with np.errstate(all="ignore"):
        for _ in range(60):
            f = sdm_char(z, P, R, dt, T)
            df = (sdm_char(z + h, P, R, dt, T) - sdm_char(z - h, P, R, dt, T)) / (2 * h)
            step = f / df
            z = z - step
            if np.all(~np.isfinite(z) | (np.abs(step) < 1e-10 * (1 + np.abs(z)))):
                break
        res = np.abs(sdm_char(z, P, R, dt, T)) / scale
    ok = np.isfinite(z) & (res < 1e-8) & (np.abs(z.imag) * dt < np.pi)
    lam = z[ok]
    if lam.size == 0:
        raise RuntimeError("SDM eigenvalue search did not converge.")
    lam = np.where(lam.imag < 0, np.conj(lam), lam)
    lam = lam[np.argsort(-lam.real)]
    uniq = []
    for r in lam:
        if not any(abs(r - u) < 1e-6 * (1 + abs(u)) for u in uniq[-30:]):
            uniq.append(r)
        if len(uniq) >= 50:
            break
    ld = uniq[0]
    return SDMResult(lam=complex(ld), growth_rate=float(ld.real),
                     freq_hz=float(ld.imag / (2 * np.pi)),
                     mu_max=float(np.exp(ld.real * T)),      # |Floquet multiplier|
                     stable=bool(ld.real < 0), n=n, dt=dt, P=P, R=R,
                     spectrum=np.array(uniq))
