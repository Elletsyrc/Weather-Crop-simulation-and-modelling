"""
test_monte_carlo.py: checks simulator/monte_carlo.py (and the model built on it).

1. The random numbers are identical to the original HTML page (mulberry32 +
   Box–Muller + Float32, seed 2026), so Python and the browser version give
   the same charts and percentages.
2. The baseline chance of a low year matches the paper.
3. Scenario results match the original HTML exactly (reference values were
   taken from the HTML page running in a browser).
4. Basic properties: reproducible, right shape, sensible histogram.

Run from the project folder:
    pytest -v
"""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from simulator import model, yield_calc  # noqa: E402
from simulator.data import COL_PALAY, PAPER_STATS, V, column, paper_copy  # noqa: E402
from simulator.monte_carlo import (  # noqa: E402
    DEFAULT_SEED, HIST_BINS, K, RandomDraws, _mulberry32, generate_draws, histogram,
    low_year_line, percentiles, shortfall_probability, sim,
)
from simulator.statistics import fit  # noqa: E402

DRIVER_IDS = [v.key for v in V]


@pytest.fixture(scope="module")
def draws():
    return generate_draws(DEFAULT_SEED, K)


@pytest.fixture(scope="module")
def palay():
    return column(paper_copy(), COL_PALAY)


@pytest.fixture(scope="module")
def y_star(palay):
    return low_year_line(palay)[2]


def driver_fit(i):
    d = paper_copy()
    return fit(column(d, V[i].col), column(d, COL_PALAY))


@pytest.fixture(autouse=True, scope="module")
def built_model():
    """Fresh model with the paper data and seed 2026 for the scenario tests."""
    model.build(seed=DEFAULT_SEED, draws=K, data=paper_copy())
    yield


# ---------------------------------------------------------------------------
# Same random numbers as the HTML
# ---------------------------------------------------------------------------
def test_mulberry32_matches_javascript():
    # first four values of the HTML's rnd() with seed 2026 (computed with Node.js)
    js = [0.455407699337229, 0.308496145997196, 0.661157449241728, 0.618475218303502]
    assert _mulberry32(2026, 4) == pytest.approx(js, abs=1e-15)


def test_first_draw_matches_html_page(draws):
    # Z[0..6] read from the original HTML page in a browser
    html = [-0.4506779611110687, 1.1704758405685425, -0.6690672039985657, -0.6163405179977417,
            0.34144625067710876, 1.9098381996154785, 0.2772558033466339]
    assert draws.z[0] == pytest.approx(html, abs=1e-12)


def test_draws_shape_and_type(draws):
    assert draws.z.shape == (K, 7)
    assert draws.seed == DEFAULT_SEED
    assert np.isfinite(draws.z).all()


def test_same_seed_same_numbers():
    assert np.array_equal(generate_draws(123, 500).z, generate_draws(123, 500).z)


def test_different_seed_different_numbers():
    assert not np.array_equal(generate_draws(1, 500).z, generate_draws(2, 500).z)


def test_draws_are_standard_normal(draws):
    z = draws.z.ravel()
    assert abs(z.mean()) < 0.02
    assert z.std() == pytest.approx(1.0, abs=0.02)


# ---------------------------------------------------------------------------
# Against the paper
# ---------------------------------------------------------------------------
def test_low_year_line(palay):
    ym, ys, y_star = low_year_line(palay)
    assert ym == pytest.approx(103201.67, abs=0.01)
    assert y_star == pytest.approx(ym - ys)
    assert round(y_star) == 91076                     # shown as 91,100 MT on the page


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_baseline_low_year_matches_paper(i, draws, y_star):
    f = driver_fit(i)
    base = sim(f, f.mx, draws)
    assert shortfall_probability(base, y_star) * 100 == pytest.approx(PAPER_STATS[i]["bp"], abs=1.5)


@pytest.mark.parametrize("i", range(4), ids=DRIVER_IDS)
def test_baseline_mean_is_close_to_average_palay(i, draws, palay):
    f = driver_fit(i)
    assert sim(f, f.mx, draws).mean() == pytest.approx(np.mean(palay), rel=0.01)


# ---------------------------------------------------------------------------
# Same results as the original HTML (values read from the page in a browser)
# ---------------------------------------------------------------------------
def test_rainfall_4800mm_matches_html(draws, y_star):
    out = sim(driver_fit(0), 4800, draws)
    p5, p95 = percentiles(out)
    assert out.mean() == pytest.approx(94070.91490999283, abs=1e-6)
    assert p5 == pytest.approx(76008.48098437517, abs=1e-6)
    assert p95 == pytest.approx(112344.06023409888, abs=1e-6)
    assert shortfall_probability(out, y_star) == pytest.approx(0.3708)


def test_temperature_28c_matches_html(draws, y_star):
    out = sim(driver_fit(1), 28.0, draws)
    p5, p95 = percentiles(out)
    assert out.mean() == pytest.approx(96788.02821964912, abs=1e-6)
    assert p5 == pytest.approx(72308.31065703873, abs=1e-6)
    assert p95 == pytest.approx(121523.79999269069, abs=1e-6)
    assert shortfall_probability(out, y_star) == pytest.approx(0.3259)


def test_harvest_header_matches_html():
    """Rainfall 4,800 mm, 5 ha, 4 t/ha → 20.00 MT expected, 18.22 MT resulted (as on the HTML page)."""
    avg = model.averages()
    out = model.simulate([4800] + avg[1:], selected=0)
    h = yield_calc.header(out, 5, 4)
    assert h["valid"]
    assert h["expected_mt"] == pytest.approx(20.0)
    assert round(h["resulted_mt"], 2) == 18.22
    assert round(h["difference_mt"], 2) == -1.78
    assert h["cls"] == "decrease"
    assert [round(v, 2) for v in h["range_mt"]] == [14.73, 21.77]


# ---------------------------------------------------------------------------
# Behaviour
# ---------------------------------------------------------------------------
def test_more_rain_means_less_palay_and_more_low_years(draws, y_star):
    f = driver_fit(0)
    dry, wet = sim(f, 3800, draws), sim(f, 4800, draws)
    assert wet.mean() < dry.mean()
    assert shortfall_probability(wet, y_star) > shortfall_probability(dry, y_star)


def test_sim_is_deterministic(draws):
    f = driver_fit(0)
    assert np.array_equal(sim(f, 4500, draws), sim(f, 4500, draws))


def test_sim_needs_six_years(draws):
    f = fit([1, 2, 3, 4, 5], [5, 3, 4, 1, 2])           # n = 5 → df = 3
    with pytest.raises(ValueError):
        sim(f, 3, draws)


def test_fast_draws_are_a_subset(draws):
    """The lighter 2,000-draw set used while dragging uses the first rows of the full set."""
    f = driver_fit(0)
    small = RandomDraws(seed=draws.seed, k=2000, z=draws.z[:2000])
    assert np.array_equal(sim(f, 4500, small), sim(f, 4500, draws)[:2000])


def test_shortfall_probability_edges():
    a = np.array([1.0, 2.0, 3.0, 4.0])
    assert shortfall_probability(a, 0) == 0
    assert shortfall_probability(a, 10) == 1
    assert shortfall_probability(a, 2.5) == 0.5


def test_percentiles_pick_from_sorted_draws():
    a = np.arange(100, dtype=float)[::-1]                # unsorted on purpose
    assert percentiles(a) == (5.0, 95.0)


def test_histogram(draws):
    f = driver_fit(0)
    h = histogram(sim(f, f.mx, draws))
    assert len(h) == HIST_BINS
    assert all(v >= 0 for v in h)
    assert 0.99 <= sum(h) <= 1.0                          # almost all draws fall in 50,000–160,000 MT
