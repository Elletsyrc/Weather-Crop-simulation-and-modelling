"""
monte_carlo.py: the Monte Carlo step of the paper (Eq. 7 and 8).

For each of K = 10,000 draws:
    σ² = RSS / χ²(n − 2)
    (β₀, β₁) ~ N(β̂, σ² (XᵀX)⁻¹)
    Y = β₀ + β₁·x_s + ε,   ε ~ N(0, σ²)

Low-year line:          Y* = mean − 1 SD of the six production values
Shortfall probability:  share of draws below Y*

The random numbers reproduce the HTML exactly: the same mulberry32 generator,
the same Box–Muller transform and the same Float32 storage, so seed 2026 gives
the same charts and percentages as the original page. The numbers are fixed
(seeded) so results move smoothly when a slider moves.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np

from .statistics import Fit, mean, sd

K = 10_000            # number of simulated years
DEFAULT_SEED = 2026   # same seed as the HTML
COLS = 7              # normals per draw: 4 for χ²(4), 2 for the coefficients, 1 for ε

# Histogram layout used by the "10,000 simulated years" chart
HIST_START = 50_000   # first bin starts at 50,000 MT
HIST_WIDTH = 2_000    # each bin is 2,000 MT wide
HIST_BINS = 55        # 50,000 … 160,000 MT

_MASK = np.uint64(0xFFFFFFFF)


def _mulberry32(seed: int, count: int) -> np.ndarray:
    """Vectorised port of the JS mulberry32 generator: `count` uniforms in [0, 1)."""
    k = np.arange(1, count + 1, dtype=np.uint64)
    a = (np.uint64(seed & 0xFFFFFFFF) + k * np.uint64(0x6D2B79F5)) & _MASK
    t = a
    # t = Math.imul(t ^ t >>> 15, t | 1)
    t = ((t ^ (t >> np.uint64(15))) * (t | np.uint64(1))) & _MASK
    # t ^= t + Math.imul(t ^ t >>> 7, t | 61)
    t = t ^ ((t + (((t ^ (t >> np.uint64(7))) * (t | np.uint64(61))) & _MASK)) & _MASK)
    # ((t ^ t >>> 14) >>> 0) / 4294967296
    return ((t ^ (t >> np.uint64(14))) & _MASK).astype(np.float64) / 4294967296.0


@dataclass
class RandomDraws:
    """K × 7 standard normal numbers shared by every simulation (the HTML's Z)."""
    seed: int
    k: int
    z: np.ndarray   # shape (k, 7)


def generate_draws(seed: int = DEFAULT_SEED, k: int = K) -> RandomDraws:
    """Same numbers as gen() in the HTML: mulberry32 → Box–Muller → Float32."""
    total = k * COLS
    pairs = (total + 1) // 2
    u_all = _mulberry32(seed, pairs * 2)
    u = u_all[0::2]
    v = u_all[1::2]
    u = np.where(u == 0, 1e-9, u)                  # u = rnd() || 1e-9
    m = np.sqrt(-2.0 * np.log(u))
    z = np.empty(pairs * 2, dtype=np.float64)
    z[0::2] = m * np.cos(6.283185307179586 * v)
    z[1::2] = m * np.sin(6.283185307179586 * v)
    z = z[:total].astype(np.float32).astype(np.float64)   # Float32Array storage
    return RandomDraws(seed=seed, k=k, z=z.reshape(k, COLS))


def sim(f: Fit, xs: float, draws: RandomDraws) -> np.ndarray:
    """Simulate annual palay (MT) at driver value `xs` for every draw.

    Uses the Cholesky factor of (XᵀX)⁻¹ so the intercept and slope are
    drawn with the right correlation.
    """
    if f.df != 4:
        # The 7-column layout gives exactly 4 squared normals for χ²(4), matching n = 6 years.
        raise ValueError(f"sim() expects n = 6 years (df = 4); got n = {f.n}")
    z = draws.z
    c00 = 1 / f.n + f.mx * f.mx / f.sxx
    a = math.sqrt(c00)
    b = -f.mx / f.sxx / a
    d = math.sqrt(1 / (f.n * f.sxx * c00))

    chi = z[:, 0] ** 2 + z[:, 1] ** 2 + z[:, 2] ** 2 + z[:, 3] ** 2
    sg = np.sqrt(f.rss / chi)
    beta0 = f.b0 + sg * a * z[:, 4]
    beta1 = f.b1 + sg * (b * z[:, 4] + d * z[:, 5])
    return beta0 + beta1 * xs + sg * z[:, 6]


def shortfall_probability(out: np.ndarray, y_star: float) -> float:
    """Share of simulated years below the low-year line Y*."""
    return float(np.count_nonzero(out < y_star) / len(out))


def low_year_line(production: list[float]) -> tuple[float, float, float]:
    """Return (mean, SD, Y*) of the production values, with Y* = mean − 1 SD."""
    ym, ys = mean(production), sd(production)
    return ym, ys, ym - ys


def percentiles(out: np.ndarray, lo: float = 0.05, hi: float = 0.95) -> tuple[float, float]:
    """5th and 95th percentile, picked from the sorted draws exactly like the HTML."""
    s = np.sort(out)
    n = len(s)
    return float(s[int(math.floor(lo * n))]), float(s[int(math.floor(hi * n))])


def histogram(out: np.ndarray) -> list[float]:
    """Share of simulated years in each 2,000 MT bin from 50,000 MT (55 bins)."""
    idx = np.floor((out - HIST_START) / HIST_WIDTH).astype(int)
    idx = idx[(idx >= 0) & (idx < HIST_BINS)]
    counts = np.bincount(idx, minlength=HIST_BINS)
    return (counts / len(out)).tolist()


def random_seed() -> int:
    """New seed for the 'Re-roll random draws' button."""
    return random.randint(0, 999_999_999)
