"""
test_statistics.py: checks that simulator/statistics.py reproduces the paper.

For each of the four drivers (rainfall, mean temperature, cyclone wind speed,
cyclone frequency) regressed on annual palay, 2020–2025:
    Pearson r, p-value, slope β₁, and out-of-sample (LOOCV) R²
must match the values reported in the paper (simulator/data.py → PAPER_STATS).

Run from the project folder:
    pytest -v
"""

import math
import os
import sys

import numpy as np
import pytest

# Make "import simulator" work when pytest is run from the project folder or from tests/
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from simulator.data import COL_PALAY, PAPER, PAPER_STATS, V, column, paper_copy  # noqa: E402
from simulator.statistics import fit, loocv, mean, sd  # noqa: E402

DRIVER_IDS = [v.key for v in V]


def driver_xy(i):
    d = paper_copy()
    return column(d, V[i].col), column(d, COL_PALAY)


# ---------------------------------------------------------------------------
# Against the paper (tolerances are the same as the "Check against the paper" table)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_pearson_r_matches_paper(i):
    x, y = driver_xy(i)
    assert fit(x, y).r == pytest.approx(PAPER_STATS[i]["r"], abs=0.0015)


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_p_value_matches_paper(i):
    x, y = driver_xy(i)
    assert fit(x, y).p == pytest.approx(PAPER_STATS[i]["p"], abs=0.0015)


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_slope_matches_paper(i):
    x, y = driver_xy(i)
    b = PAPER_STATS[i]["b"]
    assert fit(x, y).b1 == pytest.approx(b, abs=abs(b) * 0.01)        # within 1%


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_loocv_r2_matches_paper(i):
    x, y = driver_xy(i)
    assert loocv(x, y).r2 == pytest.approx(PAPER_STATS[i]["cv"], abs=0.02)


def test_only_rainfall_is_significant():
    """The paper's main finding: only rainfall has p < 0.05."""
    sig = [fit(*driver_xy(i)).p < 0.05 for i in range(4)]
    assert sig == [True, False, False, False]


def test_rainfall_explains_70_percent():
    x, y = driver_xy(0)
    assert fit(x, y).R2 == pytest.approx(0.70, abs=0.01)


# ---------------------------------------------------------------------------
# Formulas
# ---------------------------------------------------------------------------
def test_mean_and_sample_sd():
    y = column(PAPER, COL_PALAY)
    assert mean(y) == pytest.approx(103201.67, abs=0.01)
    assert sd(y) == pytest.approx(np.std(y, ddof=1))                   # n − 1, not n


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_slope_equals_r_times_sy_over_sx(i):
    """β₁ = r · s_Y / s_X."""
    x, y = driver_xy(i)
    f = fit(x, y)
    assert f.b1 == pytest.approx(f.r * sd(y) / sd(x))


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_p_value_from_t_statistic(i):
    """t = r√(n−2)/√(1−r²), two-sided, df = n − 2 = 4."""
    from scipy import stats
    x, y = driver_xy(i)
    f = fit(x, y)
    t = f.r * math.sqrt(4) / math.sqrt(1 - f.r ** 2)
    assert f.df == 4
    assert f.p == pytest.approx(2 * stats.t.sf(abs(t), 4))


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_agrees_with_numpy_polyfit(i):
    x, y = driver_xy(i)
    f = fit(x, y)
    b1, b0 = np.polyfit(x, y, 1)
    assert f.b1 == pytest.approx(b1)
    assert f.b0 == pytest.approx(b0)
    assert f.r == pytest.approx(np.corrcoef(x, y)[0, 1])


def test_line_passes_through_the_means():
    x, y = driver_xy(0)
    f = fit(x, y)
    assert f.predict(f.mx) == pytest.approx(f.my)


def test_prediction_band_is_wider_than_confidence_band():
    x, y = driver_xy(0)
    f = fit(x, y)
    for xv in (min(x), f.mx, max(x)):
        assert f.prediction_halfwidth(xv) > f.confidence_halfwidth(xv, t_crit=2.132)


def test_perfect_line():
    x = [1, 2, 3, 4, 5, 6]
    y = [10 + 2 * v for v in x]
    f = fit(x, y)
    assert f.r == pytest.approx(1.0)
    assert f.b1 == pytest.approx(2.0) and f.b0 == pytest.approx(10.0)
    assert f.rss == pytest.approx(0.0, abs=1e-9)
    assert loocv(x, y).r2 == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Bad input
# ---------------------------------------------------------------------------
def test_all_x_equal_is_rejected():
    with pytest.raises(ValueError):
        fit([5, 5, 5, 5], [1, 2, 3, 4])


def test_all_y_equal_is_rejected():
    with pytest.raises(ValueError):
        fit([1, 2, 3, 4], [7, 7, 7, 7])


def test_length_mismatch_is_rejected():
    with pytest.raises(ValueError):
        fit([1, 2, 3], [1, 2])


def test_too_few_points_is_rejected():
    with pytest.raises(ValueError):
        fit([1, 2], [3, 4])
