"""
simulator package: all the math of the Camarines Norte Climate–Palay Simulator,
ported from the <script> block of the original HTML file.

Modules
-------
data         PAPER dataset (2020–2025), historical table H, drivers V, map tiles
statistics   mean, sd, fit() (least squares + Pearson r + p-value), loocv()
monte_carlo  seeded random draws, sim(), shortfall probability, low-year line Y*
model        builds the four driver models and computes results   (separate file)
yield_calc   expected vs resulted harvest in MT                     (separate file)
history      historical tab calculations                           (separate file)
weather      Open-Meteo fetch and comparison                       (separate file)
"""

from .data import (
    PAPER,
    PAPER_STATS,
    H,
    V,
    TILES,
    DAET,
    Driver,
    paper_copy,
    column,
)
from .statistics import Fit, LoocvResult, mean, sd, fit, loocv
from .monte_carlo import (
    K,
    DEFAULT_SEED,
    RandomDraws,
    generate_draws,
    sim,
    shortfall_probability,
    low_year_line,
    percentiles,
    histogram,
    random_seed,
)

__all__ = [
    # data
    "PAPER", "PAPER_STATS", "H", "V", "TILES", "DAET", "Driver", "paper_copy", "column",
    # statistics
    "Fit", "LoocvResult", "mean", "sd", "fit", "loocv",
    # monte carlo
    "K", "DEFAULT_SEED", "RandomDraws", "generate_draws", "sim",
    "shortfall_probability", "low_year_line", "percentiles", "histogram", "random_seed",
]
