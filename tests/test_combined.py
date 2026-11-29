"""
test_combined.py: checks the "All inputs combined" view and the tropical cyclone dropdown.

1. Every climate input changes the combined result (none is ignored).
2. Rainfall and temperature are not double counted when they move together.
3. Stronger tropical cyclones always lower palay more.
4. The single-driver views still match the paper (unchanged).

Run from the project folder:
    pytest -v
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from simulator import model, yield_calc  # noqa: E402
from simulator.data import TYPHOONS, paper_copy, typhoon  # noqa: E402
from simulator.monte_carlo import DEFAULT_SEED, K  # noqa: E402


@pytest.fixture(autouse=True, scope="module")
def built_model():
    model.build(seed=DEFAULT_SEED, draws=K, data=paper_copy())
    yield


def avg():
    return model.averages()


def pct(values, ty="none", linked=False):
    return model.simulate(values, typhoon=ty, linked=linked)["combined"]["pct"]


# ---------------------------------------------------------------------------
# Every input counts
# ---------------------------------------------------------------------------
def test_averages_give_no_change():
    assert pct(avg()) == pytest.approx(0, abs=1e-9)


def test_combined_is_the_default_view():
    out = model.simulate(avg())
    assert out["selected"] == model.COMBINED


@pytest.mark.parametrize("i,new_value", [(0, 4897.5), (1, 28.14), (2, 152.5), (3, 7.0)],
                         ids=["rain", "temp", "wind", "cyclones"])
def test_each_input_alone_changes_the_result(i, new_value):
    """Raising any input to its observed maximum must lower palay (all four slopes are negative)."""
    v = avg()
    v[i] = new_value
    assert pct(v) < -1.0


@pytest.mark.parametrize("i,new_value", [(0, 4897.5), (1, 28.14), (2, 152.5), (3, 7.0)],
                         ids=["rain", "temp", "wind", "cyclones"])
def test_input_alone_equals_its_own_model(i, new_value):
    """Moving one input alone gives exactly that driver's one-variable effect."""
    v = avg()
    v[i] = new_value
    out = model.simulate(v)
    assert out["combined"]["pct"] == pytest.approx(out["results"][i]["pct"])


def test_header_follows_every_slider():
    """The 'nothing changes' bug: temperature must move the header in the default view."""
    a = avg()
    base = yield_calc.header(model.simulate(a), 5, 4)["resulted_mt"]
    hot = yield_calc.header(model.simulate([a[0], a[1] + 0.5, a[2], a[3]]), 5, 4)["resulted_mt"]
    assert hot < base - 1.0                       # at least 1 MT less on 5 ha


# ---------------------------------------------------------------------------
# No double counting
# ---------------------------------------------------------------------------
def test_linked_rain_and_temperature_counted_once():
    a = avg()
    wet = [a[0] * 1.1] + a[1:]
    rain_only = pct(wet)
    linked = pct(wet, linked=True)                # temperature follows rainfall
    assert linked == pytest.approx(rain_only)


def test_extra_warming_beyond_rainfall_still_counts():
    a = avg()
    wet = [a[0] * 1.1] + a[1:]
    assert pct([wet[0], a[1] + 1.0, a[2], a[3]]) < pct(wet, linked=True) - 1.0


def test_breakdown_adds_up_to_the_total():
    a = avg()
    c = model.simulate([4600, 27.9, 140, 4], typhoon="ty")["combined"]
    assert sum(b["pct"] for b in c["breakdown"]) == pytest.approx(c["pct"])


# ---------------------------------------------------------------------------
# Tropical cyclones (storm mode: wind slider = category wind, frequency = number of hits)
# ---------------------------------------------------------------------------
def storm(key, hits=1, wind=None):
    """Slider values in storm mode: average rain and temperature, category wind, number of hits."""
    a = avg()
    t = typhoon(key)
    return [a[0], a[1], t.wind_kmh if wind is None else wind, hits]


def storm_pct(key, hits=1, wind=None):
    return pct(storm(key, hits, wind), key)


def test_typhoon_categories_get_worse():
    results = [pct(avg())] + [storm_pct(t.key) for t in TYPHOONS[1:]]   # none, td, ts, ty, sty
    assert results == sorted(results, reverse=True)
    assert results[0] == pytest.approx(0, abs=1e-9)
    assert results[-1] < -15                               # a super typhoon is a major loss


@pytest.mark.parametrize("key", ["td", "ts", "ty", "sty"])
def test_every_storm_reduces_palay(key):
    """Even a weak storm (wind below the 120 km/h PAR average) must never raise palay."""
    assert storm_pct(key) < 0


@pytest.mark.parametrize("key", ["td", "ts", "ty", "sty"])
def test_more_hits_more_damage(key):
    one, two, four = storm_pct(key, 1), storm_pct(key, 2), storm_pct(key, 4)
    assert four < two < one < 0


def test_two_depressions_about_double_one():
    one, two = storm_pct("td", 1), storm_pct("td", 2)
    assert two == pytest.approx(2 * one, rel=0.05)


def test_zero_hits_means_no_storm_damage():
    c = model.simulate(storm("ty", hits=0), typhoon="ty")["combined"]
    assert c["storm"]["total_loss"] == 0
    assert c["pct"] == pytest.approx(0, abs=1e-9)


@pytest.mark.parametrize("key", ["td", "ts", "ty", "sty"])
def test_stronger_wind_inside_category_more_damage(key):
    t = typhoon(key)
    assert storm_pct(key, 1, t.wind_max) < storm_pct(key, 1, t.wind_min)


def test_damage_follows_wind_within_category():
    t = typhoon("ty")
    assert t.loss_at(t.wind_min) == t.loss_low
    assert t.loss_at(t.wind_max) == t.loss_high
    assert t.loss_low < t.loss_at(150) < t.loss_high


def test_each_hit_adds_its_rain():
    a = avg()
    t = typhoon("td")
    eff = model.simulate(storm("td", hits=2), typhoon="td")["combined"]["effective"]
    assert eff["rain"] == pytest.approx(a[0] + 2 * t.rain_mm)


def test_hits_compound_damage():
    """Two hits of 10% leave 0.9 × 0.9 = 81% of the crop, not 80%."""
    t = typhoon("sty")
    c = model.simulate(storm("sty", hits=2, wind=t.wind_min), typhoon="sty")["combined"]
    assert c["storm"]["total_loss"] == pytest.approx((1 - (1 - t.loss_low / 100) ** 2) * 100)


def test_weak_storm_never_counts_as_calmer_year():
    """50 km/h is below the 120 km/h PAR average; it must not lower the wind used by the model."""
    eff = model.simulate(storm("td"), typhoon="td")["combined"]["effective"]
    assert eff["wind"] >= avg()[2]
    assert eff["cyclones"] >= avg()[3]


def test_pagasa_wind_classes():
    assert typhoon("td").wind_max <= 61
    assert typhoon("ts").wind_min == 62 and typhoon("ts").wind_max == 117
    assert typhoon("ty").wind_min == 118 and typhoon("ty").wind_max == 184
    assert typhoon("sty").wind_min == 185
    for t in TYPHOONS[1:]:
        assert t.wind_min <= t.wind_kmh <= t.wind_max


def test_breakdown_adds_up_in_storm_mode():
    c = model.simulate([4600, 27.9, 160, 3], typhoon="ty")["combined"]
    assert sum(b["pct"] for b in c["breakdown"]) == pytest.approx(c["pct"])


def test_unknown_typhoon_is_rejected():
    with pytest.raises(ValueError):
        model.simulate(avg(), typhoon="hurricane")


# ---------------------------------------------------------------------------
# Paper views unchanged
# ---------------------------------------------------------------------------
def test_single_driver_view_unchanged():
    a = avg()
    out = model.simulate([4800] + a[1:], selected=0)
    h = yield_calc.header(out, 5, 4)
    assert round(h["resulted_mt"], 2) == 18.22


def test_typhoon_does_not_change_single_driver_results():
    a = avg()
    plain = model.simulate(a, selected=0)["results"]
    storm = model.simulate(a, selected=0, typhoon="sty")["results"]
    assert [r["pct"] for r in plain] == [r["pct"] for r in storm]
