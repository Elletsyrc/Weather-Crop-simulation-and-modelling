"""
yield_calc.py: turns the province-wide model into the farmer's own harvest.

The model predicts a percentage change in palay for each climate driver.
That change is applied to the yield per hectare the user enters:

    resulted yield (t/ha)   = expected yield × (1 + change % / 100)
    harvest (MT)            = yield (t/ha) × area planted (ha)
    90% range (t/ha)        = expected yield × (5th or 95th percentile ÷ baseline mean)

1 metric ton (MT) = 1 tonne (t), so t/ha × ha = MT.

Ported from yhDraw() (header), eyDraw() (expected vs resulted chart) and
rcSync() (rice field) in the HTML.
"""

from __future__ import annotations

import math

from . import model
from .model import COMBINED, VERDICT_WORDS, classify, fmt, sg

DEFAULT_AREA_HA = 1.0      # default area planted
DEFAULT_YIELD_T_HA = 4.0   # default yield per hectare in an average year
COMBINED_ICON_TEXT = "🌐 All inputs combined"
Z90 = 1.645                # ±1.645 SD ≈ 90% range (used by the comparison chart)


def parse_inputs(area, yield_per_ha) -> tuple[float, float, bool]:
    """Read the two crop inputs. Returns (area, yield, valid); valid needs both > 0."""
    def num(x, default):
        try:
            v = float(x)
            return v if math.isfinite(v) else default
        except (TypeError, ValueError):
            return default
    a = num(area, 0.0)
    y = num(yield_per_ha, 0.0)
    return a, y, a > 0 and y > 0


def driver_harvest(result: dict, area: float, y0: float) -> dict:
    """Expected vs resulted yield and harvest for one driver's simulation result."""
    pct = result["pct"]
    k = y0 / result["bm"]                     # scales simulated MT to the user's t/ha
    y1 = y0 * (1 + pct / 100)
    lo = max(0.0, result["p5"] * k)
    hi = result["p95"] * k
    s = result["sd"] * Z90
    c = classify(pct)
    return {
        "index": result["index"],
        "name": result["name"],
        "icon": result["icon"],
        "cls": c,
        "pct": pct,
        "expected_t_ha": y0,
        "resulted_t_ha": y1,
        "expected_mt": y0 * area,
        "resulted_mt": y1 * area,
        "difference_mt": (y1 - y0) * area,
        "range_t_ha": [lo, hi],                       # 5th–95th percentile
        "range_mt": [lo * area, hi * area],
        "chart_range_t_ha": [max(0.0, (result["mu"] - s) * k), (result["mu"] + s) * k],
    }


def _selected(sim_output: dict) -> dict:
    """The result the header, chart highlight and rice field follow (one driver or combined)."""
    i = sim_output["selected"]
    return sim_output["combined"] if i == COMBINED else sim_output["results"][i]


def header(sim_output: dict, area, yield_per_ha) -> dict:
    """The '🎯 Expected yield vs resulted yield' card, for the selected driver."""
    a, y0, ok = parse_inputs(area, yield_per_ha)
    if not ok:
        return {"valid": False,
                "message": "Enter an area planted and a yield per hectare (both greater than 0) "
                           "under “Your crop planted” in section 1."}
    i = sim_output["selected"]
    r = _selected(sim_output)
    h = driver_harvest(r, a, y0)
    pct_txt = "" if abs(h["pct"]) < 0.05 else sg(h["pct"], 1) + "%"
    range_txt = (f"90% of simulated years give {fmt(h['range_mt'][0], 2)}–{fmt(h['range_mt'][1], 2)} "
                 f"MT on your area. Chance of a low year province-wide: {fmt(r['ps'] * 100)}% "
                 f"(baseline {fmt(r['bp'] * 100)}%).")
    if i == COMBINED:
        ty = r["typhoon"]
        st = r.get("storm") or {}
        basis = ("Based on all four climate inputs together"
                 + (f" plus {model._hits_text(r)} hit{'s' if st.get('hits') != 1 else ''} at "
                    f"{fmt(st.get('wind') or 0, 0)} km/h" if ty["key"] != "none" else "")
                 + ". " + range_txt + " Pick a single driver on the map or the cards to see the paper's "
                 "one-variable model instead.")
        expected_mt = y0 * a
        breakdown = [{**b, "mt_area": expected_mt * b["pct"] / 100} for b in r["breakdown"]]
    else:
        dp = model.state().models[i].driver.dp
        basis = (f"Based on {r['icon']} {r['name'].lower()} = {fmt(r['xs'], dp)} {r['unit']} only (the "
                 f"paper's one-variable model). {range_txt} Pick {COMBINED_ICON_TEXT} to use every input.")
        breakdown = []
    return {
        "valid": True,
        "area_ha": a,
        **h,
        "word": VERDICT_WORDS[h["cls"]],
        "difference_label": f"{VERDICT_WORDS[h['cls']]} {pct_txt}".strip(),
        "expected_text": f"{fmt(h['expected_mt'], 2)} MT",
        "expected_sub": f"{fmt(a, 2)} ha × {fmt(y0, 2)} t/ha",
        "resulted_text": f"{fmt(h['resulted_mt'], 2)} MT",
        "resulted_sub": f"{fmt(a, 2)} ha × {fmt(h['resulted_t_ha'], 2)} t/ha",
        "difference_text": f"{sg(h['difference_mt'], 2)} MT",
        "low_year": r["ps"],
        "baseline_low_year": r["bp"],
        "combined": i == COMBINED,
        "view": f"{r['icon']} {r['name']}",
        "typhoon": sim_output.get("typhoon"),
        "breakdown": breakdown,
        "basis": basis,
    }


def comparison_chart(sim_output: dict, area, yield_per_ha) -> dict:
    """The expected vs resulted bar chart: one group of bars per driver."""
    a, y0, _ = parse_inputs(area, yield_per_ha)
    if not y0 > 0:
        return {"valid": False,
                "message": "Enter a yield in t/ha under “Your crop planted” in section 1 to compare."}
    rows = [driver_harvest(r, a, y0) for r in sim_output["results"]]
    rows.append(driver_harvest(sim_output["combined"], a, y0))     # 5th group: all inputs combined
    i = sim_output["selected"]
    s, r = rows[i], _selected(sim_output)
    if i == COMBINED:
        ty = r["typhoon"]
        what = "all four inputs" + (f" and {model._hits_text(r)}" if ty["key"] != "none" else "")
    else:
        what = f"{s['name'].lower()} = {fmt(r['xs'], model.state().models[i].driver.dp)} {r['unit']}"
    return {
        "valid": True,
        "area_ha": a,
        "expected_t_ha": y0,
        "rows": rows,
        "y_max": max([y0] + [q["chart_range_t_ha"][1] for q in rows]) * 1.15,
        "caption": (f"{s['icon']} With {what} the model "
                    f"expects {fmt(s['resulted_t_ha'], 2)} t/ha against your expected {fmt(y0, 2)} t/ha "
                    f"({sg(s['pct'], 1)}%), with a 5th–95th percentile range of "
                    f"{fmt(s['range_t_ha'][0], 2)}–{fmt(s['range_t_ha'][1], 2)} t/ha."),
    }


def rice_field(sim_output: dict, area, yield_per_ha) -> dict:
    """Targets for the animated rice field (the HTML's rcSync())."""
    a, y0, ok = parse_inputs(area, yield_per_ha)
    st = model.state()
    i = sim_output["selected"]
    r = _selected(sim_output)
    storm = 0
    if i == COMBINED:
        # show the weather of the input that moves the result most (rain, heat, wind or storms)
        ty = r["typhoon"]
        storm = ty["level"] if (r.get("storm") or {}).get("hits", 0) > 0 else 0
        season = r["breakdown"][:4]
        vis = max(range(4), key=lambda k: abs(season[k]["mt"])) if any(abs(b["mt"]) > 1e-6 for b in season) else 0
        if storm:
            vis = 2
        m = st.models[vis]
        xv = sim_output["values"][vis]
        label = f"{COMBINED_ICON_TEXT}" + (f" + {model._hits_text(r)}" if storm else "")
    else:
        vis, m, xv = i, st.models[i], r["xs"]
        label = f"{m.driver.icon} {m.driver.name} = {fmt(xv, m.driver.dp)} {m.driver.unit}"
    spread = max(m.hi - m.fit.mx, m.fit.mx - m.lo) or 1.0
    extremity = max(-1.5, min(1.5, (xv - m.fit.mx) / spread))
    if storm:
        extremity = max(extremity, 0.25 * storm + 0.25)
    harvest = a * y0 * (1 + r["pct"] / 100) if ok else 0.0
    caption = (f"{label}: expected palay about {fmt(model.r100(r['mu']))} MT ({sg(r['pct'], 1)}% vs the "
               f"2020–2025 average of {fmt(model.r100(st.ym))} MT).")
    caption += (f" On {fmt(a, 2)} ha planted at {fmt(y0, 2)} t/ha in an average year, that is about "
                f"{fmt(harvest, 2)} MT of palay harvested." if ok
                else " Enter an area planted and a yield to see the harvest.")
    return {
        "selected": i,
        "visual": vis,                                          # weather shown: 0 rain, 1 heat, 2 wind, 3 storms
        "storm": storm,                                         # 0 none … 4 super typhoon
        "level": min(1.6, max(0.5, r["mu"] / st.ym)),          # plant height / health target
        "extremity": extremity,                                 # weather intensity
        "pct": r["pct"],
        "cls": r["cls"],
        "area_ha": a if ok else 0.0,
        "harvest_mt": harvest,
        "caption": caption,
    }


def all_views(sim_output: dict, area, yield_per_ha) -> dict:
    """Header, comparison chart and rice field in one call (used by /api/simulate)."""
    return {
        "header": header(sim_output, area, yield_per_ha),
        "chart": comparison_chart(sim_output, area, yield_per_ha),
        "rice_field": rice_field(sim_output, area, yield_per_ha),
    }