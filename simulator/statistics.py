"""
statistics.py: simple linear regression and the statistics shown in the simulator.

    Y = β₀ + β₁X + ε                      (least squares)
    r = Σ(x−x̄)(y−ȳ) / √[Σ(x−x̄)² Σ(y−ȳ)²]  (Pearson correlation)
    t = r√(n−2) / √(1−r²),  df = n − 2     (two-sided p-value)
    β₁ = r · s_Y / s_X

Ported from fit(), loocv(), mean() and sd() in the HTML <script> block.
The HTML computed the p-value with its own incomplete beta function; here
scipy.stats.t gives the same two-sided p-value.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Sequence

import numpy as np
from scipy import stats as sps


def mean(a: Sequence[float]) -> float:
    """Arithmetic mean."""
    return float(np.mean(np.asarray(a, dtype=float)))


def sd(a: Sequence[float]) -> float:
    """Sample standard deviation (divides by n − 1, like the HTML)."""
    return float(np.std(np.asarray(a, dtype=float), ddof=1))


@dataclass
class Fit:
    """Result of a simple linear regression of y on x."""
    n: int        # number of points
    mx: float     # mean of x
    my: float     # mean of y
    sxx: float    # Σ(x − x̄)²
    b0: float     # intercept β₀
    b1: float     # slope β₁
    r: float      # Pearson correlation
    rss: float    # residual sum of squares
    p: float      # two-sided p-value of r (df = n − 2)
    R2: float     # r²
    s: float      # residual standard error √(RSS / df)
    sx: float     # sample SD of x

    @property
    def df(self) -> int:
        return self.n - 2

    def predict(self, x: float | np.ndarray) -> float | np.ndarray:
        """Fitted line β₀ + β₁x."""
        return self.b0 + self.b1 * x

    def confidence_halfwidth(self, x: float, t_crit: float = 2.776) -> float:
        """Half-width of the 95% confidence band of the mean line (t₀.₉₇₅,₄ = 2.776)."""
        return t_crit * self.s * math.sqrt(1 / self.n + (x - self.mx) ** 2 / self.sxx)

    def prediction_halfwidth(self, x: float, t_crit: float = 2.132) -> float:
        """Half-width of the 90% prediction band for a single year (t₀.₉₅,₄ = 2.132).
        Used by the cause-and-effect charts (light blue band)."""
        return t_crit * self.s * math.sqrt(1 + 1 / self.n + (x - self.mx) ** 2 / self.sxx)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["df"] = self.df
        return d


def fit(x: Sequence[float], y: Sequence[float]) -> Fit:
    """Least-squares fit of y = b0 + b1·x with Pearson r and its p-value."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    if n != len(y):
        raise ValueError("x and y must have the same length")
    if n < 3:
        raise ValueError("need at least 3 points to fit a line")

    mx, my = x.mean(), y.mean()
    dx, dy = x - mx, y - my
    sxx = float(np.sum(dx * dx))
    sxy = float(np.sum(dx * dy))
    syy = float(np.sum(dy * dy))
    if sxx == 0:
        raise ValueError("all x values are the same; the slope cannot be estimated")
    if syy == 0:
        raise ValueError("all y values are the same; the correlation is undefined")

    b1 = sxy / sxx
    b0 = my - b1 * mx
    r = sxy / math.sqrt(sxx * syy)
    rss = float(np.sum((y - b0 - b1 * x) ** 2))

    df = n - 2
    t = r * math.sqrt(df / max(1 - r * r, 1e-12))
    p = float(2 * sps.t.sf(abs(t), df))

    return Fit(
        n=n, mx=float(mx), my=float(my), sxx=sxx, b0=float(b0), b1=float(b1),
        r=float(r), rss=rss, p=p, R2=float(r * r),
        s=math.sqrt(rss / df), sx=math.sqrt(sxx / (n - 1)),
    )


@dataclass
class LoocvResult:
    """Leave-one-out cross-validation of a simple regression."""
    rmse: float   # root mean squared error of the held-out predictions
    mape: float   # mean absolute percentage error (%)
    r2: float     # out-of-sample R² (negative = worse than guessing the mean)

    def to_dict(self) -> dict:
        return asdict(self)


def loocv(x: Sequence[float], y: Sequence[float]) -> LoocvResult:
    """Fit on n − 1 years, predict the year left out, repeat for every year."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(x)
    my = y.mean()
    se = ap = ss = 0.0
    for i in range(n):
        keep = np.arange(n) != i
        f = fit(x[keep], y[keep])
        pred = f.b0 + f.b1 * x[i]
        se += (y[i] - pred) ** 2
        ap += abs(y[i] - pred) / y[i]
        ss += (y[i] - my) ** 2
    return LoocvResult(rmse=float(math.sqrt(se / n)), mape=float(100 * ap / n), r2=float(1 - se / ss))
