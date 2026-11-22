"""
core/eigenvalue_analysis.py
===========================

EIGENVALUE FORMULATION (PROJECT).

Substituting x(t) = X e^{lambda t} into the project equation

    m x'' + c x' + (k + Lambda) x - Lambda x(t - T) = 0

gives the characteristic (quasi-polynomial) equation

    h(lambda) = m lambda^2 + c lambda + k + Lambda (1 - e^{-lambda T}) = 0

Because of the delay there are infinitely many eigenvalues lambda = sigma + i w.
The RIGHTMOST eigenvalue decides the behaviour (PROJECT):

    sigma = Re(lambda)       growth rate [1/s]  ( < 0 stable / decaying,
                                                  > 0 chatter / growing )
    f_c   = Im(lambda)/2pi   chatter (vibration) frequency [Hz]

Numerical method (two independent estimates, then Newton refinement)
--------------------------------------------------------------------
1. Spectral (Chebyshev pseudospectral) discretisation of the infinitesimal
   generator of the DDE (Breda, Maset & Vermiglio 2005).  State y = [x, x'],
       y'(t) = A0 y(t) + A1 y(t - T)
       A0 = [[0, 1], [-(k+Lambda)/m, -c/m]],   A1 = [[0, 0], [Lambda/m, 0]]
   The eigenvalues of the discretised generator approximate the rightmost
   characteristic roots.
2. A dense set of starting points along the imaginary axis (spacing pi/(2T)),
   needed when T is long (low spindle speed) and the spectrum is dense.
3. All candidates are refined by Newton's method on h(lambda):
       lambda <- lambda - h(lambda)/h'(lambda),
       h'(lambda) = 2 m lambda + c + Lambda T e^{-lambda T}
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from core.chatter_model import ChatterSystem


@dataclass(frozen=True)
class EigenResult:
    lam: complex              # rightmost eigenvalue [1/s]
    growth_rate: float        # Re(lam) [1/s]
    freq_hz: float            # Im(lam) / 2pi [Hz]
    stable: bool
    residual: float           # |h(lam)| / (k + Lambda)
    spectrum: np.ndarray      # refined distinct roots (Im >= 0), sorted by Re desc


def char_eq(lam, m, c, k, Lam, T):
    """h(lambda) = m lambda^2 + c lambda + k + Lambda (1 - e^{-lambda T})."""
    return m * lam**2 + c * lam + k + Lam * (1.0 - np.exp(-lam * T))


def char_eq_deriv(lam, m, c, k, Lam, T):
    """dh/dlambda = 2 m lambda + c + Lambda T e^{-lambda T}."""
    return 2.0 * m * lam + c + Lam * T * np.exp(-lam * T)


def cheb(N: int):
    """Chebyshev differentiation matrix and nodes on [-1, 1] (Trefethen)."""
    x = np.cos(np.pi * np.arange(N + 1) / N)
    cc = np.ones(N + 1); cc[0] = 2; cc[-1] = 2
    cc = cc * (-1) ** np.arange(N + 1)
    X = np.tile(x, (N + 1, 1)).T
    dX = X - X.T
    Dm = np.outer(cc, 1 / cc) / (dX + np.eye(N + 1))
    Dm = Dm - np.diag(Dm.sum(axis=1))
    return Dm, x


def spectral_roots(m, c, k, Lam, T, N: int = 40) -> np.ndarray:
    """Eigenvalues of the Chebyshev-discretised infinitesimal generator."""
    Dm, _ = cheb(N)
    Dm = Dm * (2.0 / T)                       # map [-1,1] -> [-T,0]
    n = 2
    A = np.zeros(((N + 1) * n, (N + 1) * n))
    A0 = np.array([[0.0, 1.0], [-(k + Lam) / m, -c / m]])
    A1 = np.array([[0.0, 0.0], [Lam / m, 0.0]])
    # row block 0 (theta = 0): the DDE itself; node N is theta = -T
    A[0:n, 0:n] = A0
    A[0:n, N * n:(N + 1) * n] += A1
    # remaining rows: d/dtheta of the history segment
    A[n:, :] = np.kron(Dm[1:, :], np.eye(n))
    return np.linalg.eigvals(A)


def newton_refine(z0, m, c, k, Lam, T, iters: int = 60):
    """Vectorised Newton iteration on h(lambda)."""
    z = np.asarray(z0, dtype=complex).copy()
    scale = k + abs(Lam)
    with np.errstate(all="ignore"):
        for _ in range(iters):
            hz = char_eq(z, m, c, k, Lam, T)
            dz = char_eq_deriv(z, m, c, k, Lam, T)
            step = hz / dz
            z = z - step
            if np.all(~np.isfinite(z) | (np.abs(step) < 1e-10 * (1 + np.abs(z)))):
                break
        res = np.abs(char_eq(z, m, c, k, Lam, T)) / scale
    ok = np.isfinite(z) & np.isfinite(res) & (res < 1e-7)
    return z[ok], res[ok]


def rightmost_eigenvalue(sys: ChatterSystem, b: float,
                         n_cheb: int | None = None) -> EigenResult:
    """Rightmost root of h(lambda) for depth b [m] at the system's spindle speed."""
    m, k, T = sys.m, sys.k, sys.T
    c = sys.c(b)
    Lam = sys.Lambda(b)
    wn = np.sqrt((k + Lam) / m)

    # (1) spectral estimate
    if n_cheb is None:
        n_cheb = int(np.clip(10 + 1.5 * wn * T / np.pi, 16, 90))
    seeds = [spectral_roots(m, c, k, Lam, T, n_cheb)]
    # (2) seeds along / near the imaginary axis covering 0 .. 3 wn
    w_hi = 3.0 * wn
    spacing = np.pi / (2.0 * T)
    n_seed = int(min(max(w_hi / spacing, 40), 6000))
    w_seed = np.linspace(0.05 * wn, w_hi, n_seed)
    zeta_n = c / (2 * np.sqrt((k + Lam) * m))
    seeds.append(1j * w_seed)
    seeds.append(-zeta_n * wn + 1j * w_seed[:: max(1, n_seed // 400)])
    seeds.append(np.array([-zeta_n * wn + 1j * wn]))
    z0 = np.concatenate(seeds)
    z0 = z0[np.isfinite(z0)]
    z0 = np.where(z0.imag < 0, np.conj(z0), z0)

    roots, res = newton_refine(z0, m, c, k, Lam, T)
    roots = np.where(roots.imag < 0, np.conj(roots), roots)
    if roots.size == 0:
        raise RuntimeError("Eigenvalue solver did not converge.")
    # remove duplicates
    order = np.argsort(-roots.real)
    roots, res = roots[order], res[order]
    uniq, ures = [], []
    for r, e in zip(roots, res):
        if not any(abs(r - u) < 1e-6 * (1 + abs(u)) for u in uniq[-50:]):
            uniq.append(r); ures.append(e)
        if len(uniq) >= 200:
            break
    spectrum = np.array(uniq)
    lam = spectrum[0]
    return EigenResult(lam=complex(lam), growth_rate=float(lam.real),
                       freq_hz=float(abs(lam.imag) / (2 * np.pi)),
                       stable=bool(lam.real < 0), residual=float(ures[0]),
                       spectrum=spectrum)
