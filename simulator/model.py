"""
model.py: builds the four driver models and computes the simulator results.

Ported from build(), update(), verdict(), cards(), map(), initS(), linkT(),
the preset buttons, the data-table recalculation and vf() in the HTML.

The fitted models live in one shared, module-level state that build() replaces.
Routes call:
    build()            at start-up, after a data edit, restore or re-roll
    simulate()         every time a slider, box, preset or driver changes
    simulate_one()     one driver at one value (used by the live weather tab)
    models_summary()   everything the charts need to draw the fitted lines
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .data import (
    COL_PALAY,
    COL_YEAR,
    PAPER_STATS,
    TILES,
    V,
    Driver,
    column,
    paper_copy,
)
from .monte_carlo import (
    DEFAULT_SEED,
    HIST_BINS,
    HIST_START,
    HIST_WIDTH,
    K,
    RandomDraws,
    generate_draws,
    histogram,
    low_year_line,
    percentiles,
    random_seed,
    shortfall_probability,
    sim,
)
from .statistics import Fit, LoocvResult, fit, loocv

DEFAULT_DRAG_DRAWS = 2000   # lighter simulation while a slider is being dragged
STAY_BAND = 1.0             # within ±1% of average counts as "stay about the same"
EXTEND_PAD = 0.6            # "Allow values beyond the observed range" widens each slider by 60%

VERDICT_WORDS = {
    "increase": "INCREASE ▲",
    "stay": "STAY ABOUT THE SAME ●",
    "decrease": "DECREASE ▼",
}


# ---------------------------------------------------------------------------
# Number formatting (same output as the HTML's fmt(), sg() and r100())
# ---------------------------------------------------------------------------
def fmt(x: float, d: int = 0) -> str:
    """1234.5 → '1,234.5'; negative numbers use a real minus sign (−)."""
    return f"{x:,.{d}f}".replace("-", "−", 1)


def sg(x: float, d: int = 1) -> str:
    """Signed number: '+3.2', '−1.0', '0.0'."""
    return ("+" if x > 1e-7 else "") + fmt(x, d)


def r100(x: float) -> float:
    """Round to the nearest 100 (as the paper reports MT)."""
    return math.floor(x / 100 + 0.5) * 100


def classify(pct: float) -> str:
    """'increase' above +1%, 'decrease' below −1%, otherwise 'stay'."""
    return "increase" if pct > STAY_BAND else "decrease" if pct < -STAY_BAND else "stay"


def strength(r: float) -> str:
    """Effect-size label from |r| (Cohen)."""
    r = abs(r)
    return ("large effect" if r >= 0.5 else "medium effect" if r >= 0.3
            else "small effect" if r >= 0.1 else "negligible")


# ---------------------------------------------------------------------------
# Model state
# ---------------------------------------------------------------------------
@dataclass
class DriverModel:
    """One climate driver paired with palay in a simple linear regression."""
    index: int
    driver: Driver
    fit: Fit
    x: list[float]          # driver values, 2020–2025
    lo: float               # lowest observed value
    hi: float               # highest observed value
    cv: LoocvResult         # leave-one-out cross-validation
    base: np.ndarray        # simulated palay at the average driver value
    bp: float               # baseline chance of a low year
    bm: float               # baseline mean of simulated palay
    base_hist: list[float]  # baseline histogram (grey outline)

    def summary(self) -> dict:
        f = self.fit
        return {
            "index": self.index,
            "driver": self.driver.to_dict(),
            "fit": f.to_dict(),
            "x": self.x,
            "lo": self.lo,
            "hi": self.hi,
            "mean": f.mx,
            "cv": self.cv.to_dict(),
            "baseline_low_year": self.bp,
            "baseline_mean": self.bm,
            "strength": strength(f.r),
            "significant": bool(f.p < 0.05),
        }


@dataclass
class State:
    data: list[list[float]]    # the editable dataset (the HTML's D)
    seed: int
    k: int
    k_drag: int
    draws: RandomDraws
    draws_drag: RandomDraws
    models: list[DriverModel]
    ym: float                  # mean palay 2020–2025
    ys: float                  # SD of palay
    y_star: float              # low-year line Y* = mean − 1 SD
    r_rt: float                # correlation of temperature with rainfall
    b_tr: float                # slope of temperature on rainfall (for the "link" checkbox)


_state: State | None = None
_lock = threading.RLock()


def build(seed: int | None = None, draws: int | None = None,
          data: Sequence[Sequence[float]] | None = None,
          drag_draws: int | None = None) -> State:
    """Fit the four regressions and the baseline simulations.

    Arguments left as None keep their current value (or the default on the first call).
    Raises ValueError if the data cannot be fitted; the previous state is then kept.
    """
    global _state
    with _lock:
        prev = _state
        seed = seed if seed is not None else (prev.seed if prev else DEFAULT_SEED)
        k = int(draws or (prev.k if prev else K))
        kd = int(drag_draws or (prev.k_drag if prev else DEFAULT_DRAG_DRAWS))
        kd = max(100, min(kd, k))
        d = ([list(map(float, r)) for r in data] if data is not None
             else (prev.data if prev else paper_copy()))

        z = generate_draws(seed, k)
        z_drag = RandomDraws(seed=seed, k=kd, z=z.z[:kd])

        y = column(d, COL_PALAY)
        ym, ys, y_star = low_year_line(y)

        models: list[DriverModel] = []
        for i, v in enumerate(V):
            x = column(d, v.col)
            f = fit(x, y)
            base = sim(f, f.mx, z)
            models.append(DriverModel(
                index=i, driver=v, fit=f, x=x, lo=min(x), hi=max(x), cv=loocv(x, y),
                base=base, bp=shortfall_probability(base, y_star),
                bm=float(base.mean()), base_hist=histogram(base),
            ))

        fr = fit(models[0].x, models[1].x)
        _state = State(data=d, seed=seed, k=k, k_drag=kd, draws=z, draws_drag=z_drag,
                       models=models, ym=ym, ys=ys, y_star=y_star, r_rt=fr.r, b_tr=fr.b1)
        return _state


def state() -> State:
    """Current state, building it with the defaults if needed."""
    return _state if _state is not None else build()


def current_seed() -> int:
    return state().seed


# ---------------------------------------------------------------------------
# Data table (editable), restore and re-roll
# ---------------------------------------------------------------------------
TABLE_COLUMNS = ["Year", "Palay (MT)", "Rain (mm)", "Tmean (°C)", "Cyclones", "Wind (km/h)"]


def get_data() -> list[list[float]]:
    return [r[:] for r in state().data]


def set_value(row: int, col: int, value: float) -> State:
    """Change one cell of the data table (columns 1–5) and rebuild every model."""
    d = get_data()
    if not 0 <= row < len(d):
        raise ValueError(f"row must be between 0 and {len(d) - 1}")
    if not 1 <= col <= 5:
        raise ValueError("column must be between 1 (palay) and 5 (wind)")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("value must be a number")
    d[row][col] = value
    try:
        return build(data=d)
    except ValueError as e:
        raise ValueError(f"That value makes the model impossible to fit: {e}") from e


def restore() -> State:
    """'Restore paper data' button: original data and the original seed."""
    return build(seed=DEFAULT_SEED, data=paper_copy())


def reroll() -> State:
    """'Re-roll random draws' button: same data, new random seed."""
    return build(seed=random_seed())


# ---------------------------------------------------------------------------
# Sliders, linking and presets
# ---------------------------------------------------------------------------
def slider_ranges(extended: bool = False) -> list[dict]:
    """Slider min/max, the green observed band and the average tick (the HTML's initS)."""
    out = []
    for m in state().models:
        pad = (m.hi - m.lo) * EXTEND_PAD if extended else 0.0
        lo, hi = max(0.0, m.lo - pad), m.hi + pad
        out.append({"key": m.driver.key, "min": lo, "max": hi, "band_lo": m.lo,
                    "band_hi": m.hi, "mean": m.fit.mx, "unit": m.driver.unit, "dp": m.driver.dp})
    return out


def linked_temperature(rain: float) -> float:
    """Temperature implied by rainfall when 'Link temperature to rainfall' is ticked."""
    s = state()
    return s.models[1].fit.mx + s.b_tr * (rain - s.models[0].fit.mx)


def averages() -> list[float]:
    return [m.fit.mx for m in state().models]


def presets() -> dict[str, dict]:
    """The preset buttons: slider values and which driver to select (None = keep)."""
    mn = averages()
    return {
        "reset":  {"label": "Reset", "values": mn[:], "selected": None},
        "dry":    {"label": "Dry year (−10% rain)", "values": [mn[0] * 0.9, mn[1], mn[2], mn[3]], "selected": 0},
        "wet":    {"label": "Wet year (+10% rain)", "values": [mn[0] * 1.1, mn[1], mn[2], mn[3]], "selected": 0},
        "hotter": {"label": "Hotter (+0.5 °C)", "values": [mn[0], mn[1] + 0.5, mn[2], mn[3]], "selected": 1},
        "stormy": {"label": "Stormy (+20 km/h, +1 cyclone)", "values": [mn[0], mn[1], mn[2] + 20, mn[3] + 1], "selected": 2},
    }


def replay_year(year: int) -> list[float]:
    """'Replay a past year': the four driver values of that year."""
    for r in state().data:
        if int(r[COL_YEAR]) == int(year):
            return [r[v.col] for v in V]
    raise ValueError(f"no data for {year}")


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------
def _run(i: int, xs: float, fast: bool = False) -> tuple[dict, np.ndarray]:
    s = state()
    m = s.models[i]
    f = m.fit
    arr = sim(f, xs, s.draws_drag if fast else s.draws)
    dx = xs - f.mx
    pct = f.b1 * dx / s.ym * 100
    p5, p95 = percentiles(arr)
    out_of_range = xs < m.lo - 1e-9 or xs > m.hi + 1e-9
    res = {
        "index": i,
        "key": m.driver.key,
        "name": m.driver.name,
        "icon": m.driver.icon,
        "unit": m.driver.unit,
        "xs": xs,
        "dx": dx,
        "pct": pct,
        "cls": classify(pct),
        "mu": float(arr.mean()),
        "sd": float(arr.std(ddof=1)),
        "p5": p5,
        "p95": p95,
        "ps": shortfall_probability(arr, s.y_star),
        "bp": m.bp,
        "bm": m.bm,
        "out_of_range": bool(out_of_range),
        "hint": _hint(m, xs, dx, out_of_range),
    }
    return res, arr


def simulate_one(i: int, xs: float, fast: bool = False) -> dict:
    """One driver at one value (used by the live weather tab)."""
    return _run(i, float(xs), fast)[0]


def _hint(m: DriverModel, xs: float, dx: float, out: bool) -> str:
    v = m.driver
    if out:
        return (f"⚠ Outside the observed range ({fmt(m.lo, v.dp)}–{fmt(m.hi, v.dp)}): "
                "the six-point line cannot be trusted here.")
    extra = f" ({sg(dx / m.fit.mx * 100, 1)}%)" if m.index == 0 else ""
    return f"Change from average: {sg(dx, v.dp)} {v.unit}{extra}"


def _check_values(values: Sequence[float]) -> list[float]:
    if len(values) != 4:
        raise ValueError("send exactly four climate values: rainfall, temperature, wind, cyclones")
    out = []
    for v, x in zip(V, values):
        x = float(x)
        if not math.isfinite(x) or x < 0:
            raise ValueError(f"{v.name} must be a number of 0 or more")
        out.append(x)
    return out


def simulate(values: Sequence[float], selected: int = 0, linked: bool = False,
             local: bool = False, fast: bool = False) -> dict:
    """Everything the simulator tab shows for one set of slider values.

    values    [rainfall mm, mean temperature °C, cyclone wind km/h, cyclone count]
    selected  driver shown on the map, histogram and verdict (0–3)
    linked    temperature follows rainfall
    local     vary the map by municipality (illustrative)
    fast      use the lighter draw set while a slider is being dragged
    """
    s = state()
    vals = _check_values(values)
    if not 0 <= int(selected) <= 3:
        raise ValueError("selected driver must be 0–3")
    selected = int(selected)
    if linked:
        vals[1] = linked_temperature(vals[0])

    results, arrays = [], []
    for i, xs in enumerate(vals):
        r, arr = _run(i, xs, fast)
        results.append(r)
        arrays.append(arr)

    sel = results[selected]
    m = s.models[selected]
    return {
        "values": vals,
        "selected": selected,
        "linked": linked,
        "local": local,
        "fast": fast,
        "draws": s.k_drag if fast else s.k,
        "seed": s.seed,
        "y_mean": s.ym,
        "y_sd": s.ys,
        "y_star": s.y_star,
        "r_rt": s.r_rt,
        "results": results,
        "cards": [_card(r, s.models[r["index"]]) for r in results],
        "verdict": verdict(sel, m, s),
        "note": additivity_note(results, s.r_rt),
        "map": map_tiles(sel["pct"], local),
        "histogram": {
            "start": HIST_START, "width": HIST_WIDTH, "bins": HIST_BINS,
            "current": histogram(arrays[selected]),
            "baseline": m.base_hist,
        },
    }


def verdict(r: dict, m: DriverModel, s: State) -> dict:
    """Verdict text for the selected driver (the HTML's verdict())."""
    f, v, c = m.fit, m.driver, r["cls"]
    dx = r["dx"]
    direction = "moved in opposite directions" if f.b1 < 0 else "moved together"
    sig = (f"The link is statistically significant (p = {fmt(f.p, 3)})." if f.p < 0.05 else
           f"With six years the link is not statistically significant (p = {fmt(f.p, 3)}), "
           "so treat this driver as illustrative.")
    where = "at" if abs(dx) < 1e-6 else ("below" if dx < 0 else "above")
    amount = "" if abs(dx) < 1e-6 else f"{fmt(abs(dx), v.dp)} {v.unit} "
    expect = "little change" if c == "stay" else "more" if c == "increase" else "less"
    slope_unit = v.unit.replace("per year", "cyclone")
    pct_txt = "" if abs(r["pct"]) < 0.05 else sg(r["pct"]) + "%"
    return {
        "cls": c,
        "word": VERDICT_WORDS[c],
        "title": f"Palay production: {VERDICT_WORDS[c]} {pct_txt}".strip(),
        "mu": r100(r["mu"]),
        "p5": r100(r["p5"]),
        "p95": r100(r["p95"]),
        "y_star": r100(s.y_star),
        "low_year": r["ps"],
        "baseline_low_year": m.bp,
        "summary": (f"Expected about {fmt(r100(r['mu']))} MT a year (90% of simulated years fall between "
                    f"{fmt(r100(r['p5']))} and {fmt(r100(r['p95']))} MT). Chance of a low year (below "
                    f"{fmt(r100(s.y_star))} MT): {fmt(r['ps'] * 100)}% (baseline {fmt(m.bp * 100)}%)."),
        "detail": (f"{v.name} is {amount}{where} its 2020–2025 average. In the data, {v.name.lower()} and "
                   f"palay {direction} (r = {fmt(f.r, 3)}; slope {fmt(f.b1, 1 if abs(f.b1) < 1000 else 0)} "
                   f"MT per {slope_unit}), so the model expects {expect} palay. {sig} This driver alone "
                   f"explains {fmt(f.R2 * 100)}% of the year-to-year variation."),
    }


def _card(r: dict, m: DriverModel) -> dict:
    """One of the four driver cards."""
    f = m.fit
    return {
        "index": r["index"], "name": m.driver.name, "icon": m.driver.icon,
        "cls": r["cls"], "pct": r["pct"], "low_year": r["ps"], "baseline_low_year": m.bp,
        "strength": strength(f.r), "r": f.r, "p": f.p, "cv_r2": m.cv.r2,
        "cv_note": " (worse than guessing the mean)" if m.cv.r2 < 0 else "",
    }


def additivity_note(results: list[dict], r_rt: float) -> str:
    """Warning under the cards: the four effects must not be added."""
    total = sum(r["pct"] for r in results)
    active = sum(1 for r in results if abs(r["pct"]) >= 0.05)
    if active > 1:
        return (f"Adding the four effects would give {sg(total)}%. Do not read it that way: rainfall and "
                f"temperature move together (r = {fmt(r_rt, 2)}), so their effects overlap and the sum "
                "counts the same variation twice. Read each driver on its own.")
    return "Each driver is a separate one-variable model fitted to six years; effects are not additive."


def map_tiles(pct: float, local: bool = False) -> list[dict]:
    """Colour and label of each municipality (the HTML's map())."""
    out = []
    for code, name, points, factor in TILES:
        p = pct * (factor if local else 1)
        a = min(abs(p) / 10, 1)
        if abs(p) < 1:
            fill = "hsl(48,75%,62%)"
        elif p > 0:
            fill = f"hsl(140,{50 + a * 15:.2f}%,{70 - a * 22:.2f}%)"
        else:
            fill = f"hsl(10,{60 + a * 20:.2f}%,{72 - a * 20:.2f}%)"
        title = f"{name}: {sg(p)}% palay" + (f" (local factor ×{factor:g}, illustrative)" if local else "")
        out.append({"code": code, "name": name, "points": points, "factor": factor,
                    "pct": p, "label": sg(p) + "%", "fill": fill, "cls": classify(p), "title": title})
    return out


# ---------------------------------------------------------------------------
# Data for the charts and the "Check against the paper" table
# ---------------------------------------------------------------------------
def models_summary() -> dict:
    """Fitted lines, observed data and constants needed by the canvas charts."""
    s = state()
    return {
        "seed": s.seed,
        "draws": s.k,
        "years": [int(r[COL_YEAR]) for r in s.data],
        "palay": column(s.data, COL_PALAY),
        "y_mean": s.ym,
        "y_sd": s.ys,
        "y_star": s.y_star,
        "r_rt": s.r_rt,
        "b_tr": s.b_tr,
        "drivers": [m.summary() for m in s.models],
        "table": {"columns": TABLE_COLUMNS, "rows": get_data()},
    }


def verification() -> list[dict]:
    """Paper value vs this app's value, with a ✓ when they agree (the HTML's vf())."""
    rows = []
    for m, q in zip(state().models, PAPER_STATS):
        f = m.fit

        def ok(a, b, tol):
            return bool(abs(a - b) <= tol)

        rows.append({
            "driver": m.driver.name,
            "r": {"paper": q["r"], "here": f.r, "ok": ok(q["r"], f.r, 0.0015)},
            "p": {"paper": q["p"], "here": f.p, "ok": ok(q["p"], f.p, 0.0015)},
            "slope": {"paper": q["b"], "here": f.b1, "ok": ok(q["b"], f.b1, abs(q["b"]) * 0.01)},
            "cv_r2": {"paper": q["cv"], "here": m.cv.r2, "ok": ok(q["cv"], m.cv.r2, 0.02)},
            "baseline_low_year": {"paper": q["bp"], "here": m.bp * 100, "ok": ok(q["bp"], m.bp * 100, 1.5)},
        })
    return rows
