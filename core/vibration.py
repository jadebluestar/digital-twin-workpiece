"""
core/vibration.py
=================

TIME-DOMAIN response and VIRTUAL ACCELEROMETER / FFT (PROJECT concepts).

The project DDE is integrated directly:

    x'' = [ -c x' - (k + Lambda) x + Lambda x(t - T) ] / m

with
  * history x(t) = 0 for t < 0 (previous pass left a smooth surface),
  * initial disturbance x(0) = x0, x'(0) = 0  (x0 is an UNVERIFIED value; the model
    is linear, so x0 scales the amplitude but never changes stability),
  * classical 4th-order Runge-Kutta with step h = T / n (n integer so the delay
    falls on the time grid); the delayed value at the half-step is linearly
    interpolated.

Virtual accelerometer: a(t) = x''(t) evaluated from the equation of motion.
Spectrum: one-sided amplitude FFT with a Hann window.

The response is LINEAR: an unstable case grows exponentially (no tool-leaves-cut
nonlinearity is part of the project equation). Integration stops when the
amplitude exceeds 1e4 * x0 to keep numbers finite.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import numpy as np

from core.chatter_model import ChatterSystem


@dataclass
class SimResult:
    t: np.ndarray        # [s]
    x: np.ndarray        # [m]
    v: np.ndarray        # [m/s]
    a: np.ndarray        # [m/s^2]  virtual accelerometer
    h: float             # time step [s]
    stopped_early: bool


def simulate(sys: ChatterSystem, b: float, x0: float, wn: float,
             max_duration: float = 1.0, pts_per_period: int = 40,
             max_steps: int = 250_000) -> SimResult:
    """Integrate the project DDE for depth b [m]."""
    m, k, T = sys.m, sys.k, sys.T
    c = sys.c(b)
    Lam = sys.Lambda(b)
    h_max = (2 * math.pi / wn) / pts_per_period
    n = max(int(math.ceil(T / h_max)), 4)                  # steps per delay
    h = T / n
    # duration: at least 25 delays and 60 vibration periods, within limits
    duration = max(25 * T, 60 * 2 * math.pi / wn)
    duration = min(duration, max_duration, max_steps * h)
    steps = max(int(duration / h), 10)

    x = np.zeros(steps + 1)
    v = np.zeros(steps + 1)
    x[0] = x0
    limit = 1e4 * abs(x0)
    km = (k + Lam) / m
    cm = c / m
    lm = Lam / m

    def xd(i):          # x at grid index i (history = 0 for i < 0)
        return x[i] if i >= 0 else 0.0

    stopped = False
    xi, vi = x0, 0.0
    for i in range(steps):
        d0 = xd(i - n)
        d1 = xd(i + 1 - n)
        dh = 0.5 * (d0 + d1)
        # RK4 on [x, v]
        k1x = vi
        k1v = -cm * vi - km * xi + lm * d0
        k2x = vi + 0.5 * h * k1v
        k2v = -cm * k2x - km * (xi + 0.5 * h * k1x) + lm * dh
        k3x = vi + 0.5 * h * k2v
        k3v = -cm * k3x - km * (xi + 0.5 * h * k2x) + lm * dh
        k4x = vi + h * k3v
        k4v = -cm * k4x - km * (xi + h * k3x) + lm * d1
        xi = xi + h / 6.0 * (k1x + 2 * k2x + 2 * k3x + k4x)
        vi = vi + h / 6.0 * (k1v + 2 * k2v + 2 * k3v + k4v)
        x[i + 1] = xi
        v[i + 1] = vi
        if abs(xi) > limit:
            steps = i + 1
            stopped = True
            break
    x = x[:steps + 1]
    v = v[:steps + 1]
    t = np.arange(steps + 1) * h
    xdel = np.concatenate([np.zeros(min(n, steps + 1)), x[:max(steps + 1 - n, 0)]])
    a = -cm * v - km * x + lm * xdel
    return SimResult(t=t, x=x, v=v, a=a, h=h, stopped_early=stopped)


def spectrum(signal: np.ndarray, dt: float):
    """One-sided amplitude spectrum (Hann window). Returns f [Hz], |X|."""
    nsig = signal.size
    if nsig < 8:
        return np.array([0.0]), np.array([0.0])
    w = np.hanning(nsig)
    X = np.fft.rfft((signal - signal.mean()) * w)
    f = np.fft.rfftfreq(nsig, dt)
    amp = 2.0 * np.abs(X) / w.sum()
    return f, amp


def dominant_frequency(signal: np.ndarray, dt: float) -> float:
    """Frequency of the largest FFT peak [Hz] (parabolic interpolation)."""
    f, amp = spectrum(signal, dt)
    if amp.size < 3:
        return float("nan")
    i = int(np.argmax(amp[1:])) + 1
    if 1 <= i < amp.size - 1:
        y0, y1, y2 = np.log(amp[i - 1] + 1e-300), np.log(amp[i] + 1e-300), np.log(amp[i + 1] + 1e-300)
        den = y0 - 2 * y1 + y2
        p = 0.5 * (y0 - y2) / den if den != 0 else 0.0
        return float(f[i] + p * (f[1] - f[0]))
    return float(f[i])


def envelope_growth_rate(t: np.ndarray, x: np.ndarray, window: float,
                         skip_fraction: float = 0.3) -> float:
    """Growth rate [1/s] from a log-linear fit to max|x| in consecutive windows.

    window : window length [s]; use max(T, a few vibration periods) so that the
             beating of the closely spaced DDE eigenvalues is averaged out.
    Used to cross-check the simulation against Re(lambda) of the eigen-analysis.
    """
    if t.size < 10 or window <= 0:
        return float("nan")
    edges = np.arange(skip_fraction * t[-1], t[-1] + 1e-15, window)
    tc, lm = [], []
    for a0, a1 in zip(edges[:-1], edges[1:]):
        msk = (t >= a0) & (t < a1)
        if msk.any():
            mx = np.abs(x[msk]).max()
            if mx > 0:
                tc.append(0.5 * (a0 + a1)); lm.append(np.log(mx))
    if len(tc) < 3:
        return float("nan")
    return float(np.polyfit(tc, lm, 1)[0])
