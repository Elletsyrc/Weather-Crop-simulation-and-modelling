"""
weather.py: the 'Live weather check' tab.

1. Downloads recent daily weather for Daet from Open-Meteo (free, no API key).
2. Downloads daily weather for 2020–2025 from the Open-Meteo archive (cached).
3. Compares the recent window with the same calendar dates in 2020–2025.
4. Feeds the difference into the fitted regression and judges the user's yield.

Ported from wxGet(), wxCalc(), wxShow(), wxSeries() and wxYield() in the HTML.
"""

from __future__ import annotations

import threading
from datetime import date

import requests

from . import model
from .data import DAET, PAPER, V
from .model import VERDICT_WORDS, classify, fmt, r100, sg
from .statistics import mean
from .yield_calc import parse_inputs

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
WINDOWS = (30, 60, 90)          # allowed weather windows (days)
DRIVERS = (0, 1)                # 0 = rainfall, 1 = mean temperature
SMOOTH = 3                      # ±3 days → 7-day smoothing of the normals

_history_cache: dict | None = None
_cache_lock = threading.Lock()


class WeatherError(Exception):
    """The weather could not be downloaded or read."""


# ---------------------------------------------------------------------------
# Downloads
# ---------------------------------------------------------------------------
def _get_json(url: str, params: dict, timeout: int) -> dict:
    try:
        resp = requests.get(url, params=params, timeout=timeout)
    except requests.RequestException as e:
        raise WeatherError(f"could not reach Open-Meteo ({e.__class__.__name__})") from e
    if not resp.ok:
        raise WeatherError(f"server said {resp.status_code}")
    try:
        return resp.json()
    except ValueError as e:
        raise WeatherError("Open-Meteo sent data that could not be read") from e


def _base_params() -> dict:
    return {"latitude": DAET["lat"], "longitude": DAET["lon"], "timezone": DAET["timezone"]}


def fetch_recent(days: int, timeout: int = 20) -> dict:
    """Current conditions plus the last `days` days (and today, which is dropped later)."""
    params = _base_params() | {
        "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        "daily": "precipitation_sum,temperature_2m_mean",
        "past_days": days,
        "forecast_days": 1,
    }
    return _get_json(FORECAST_URL, params, timeout)


def fetch_history(timeout: int = 20) -> dict:
    """Daily weather for 2020–2025, downloaded once and then kept in memory."""
    global _history_cache
    with _cache_lock:
        if _history_cache is None:
            y0, y1 = PAPER[0][0], PAPER[-1][0]
            params = _base_params() | {
                "start_date": f"{y0}-01-01",
                "end_date": f"{y1}-12-31",
                "daily": "precipitation_sum,temperature_2m_mean",
            }
            _history_cache = _get_json(ARCHIVE_URL, params, timeout)
        return _history_cache


def clear_cache() -> None:
    global _history_cache
    with _cache_lock:
        _history_cache = None


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
def _clean(values) -> list[float]:
    return [v for v in values if v is not None]


def compare(recent: dict, hist: dict, days: int) -> dict:
    """Recent window vs the same dates in 2020–2025, turned into two scenarios."""
    try:
        times = recent["daily"]["time"][:-1]                 # drop today (incomplete)
        rain_recent = _clean(recent["daily"]["precipitation_sum"][:-1])
        temp_recent = _clean(recent["daily"]["temperature_2m_mean"][:-1])
        h_time = hist["daily"]["time"]
        h_rain = hist["daily"]["precipitation_sum"]
        h_temp = hist["daily"]["temperature_2m_mean"]
    except (KeyError, TypeError) as e:
        raise WeatherError("the weather data was missing expected fields") from e
    if not times or not rain_recent or not temp_recent:
        raise WeatherError("no recent daily weather was returned")

    rc, tc = mean(rain_recent), mean(temp_recent)
    keys = {t[5:] for t in times}                          # MM-DD of the recent window
    hr = [p for s, p in zip(h_time, h_rain) if s[5:] in keys and p is not None]
    ht = [q for s, q in zip(h_time, h_temp) if s[5:] in keys and q is not None]
    if not hr or not ht:
        raise WeatherError("no 2020–2025 weather found for these dates")
    rn, tn = mean(hr), mean(ht)
    ratio = min(3.0, max(0.2, rc / rn)) if rn > 0.3 else 1.0

    st = model.state()
    scenarios = [
        model.simulate_one(0, st.models[0].fit.mx * ratio),          # rainfall scaled by recent/normal
        model.simulate_one(1, st.models[1].fit.mx + (tc - tn)),      # temperature shifted by the difference
    ]
    return {"scenarios": scenarios, "rain_recent": rc, "rain_normal": rn, "temp_recent": tc,
            "temp_normal": tn, "ratio": ratio, "times": times, "days": days,
            "current": recent.get("current") or {}}


def daily_series(recent: dict, hist: dict, times: list[str]) -> list[dict]:
    """Daily recent values with the 2020–2025 normal for the same date, smoothed over 7 days."""
    acc: dict[str, dict[str, list]] = {}
    for s, p, t in zip(hist["daily"]["time"], hist["daily"]["precipitation_sum"],
                       hist["daily"]["temperature_2m_mean"]):
        o = acc.setdefault(s[5:], {"p": [], "t": []})
        if p is not None:
            o["p"].append(p)
        if t is not None:
            o["t"].append(t)

    rows = []
    for i, s in enumerate(times):
        o = acc.get(s[5:], {"p": [], "t": []})
        rows.append({"date": s, "label": _day_label(s),
                     "rain": recent["daily"]["precipitation_sum"][i],
                     "temp": recent["daily"]["temperature_2m_mean"][i],
                     "rain_normal": mean(o["p"]) if o["p"] else None,
                     "temp_normal": mean(o["t"]) if o["t"] else None})

    for k in ("rain_normal", "temp_normal"):
        sm = []
        for i in range(len(rows)):
            win = [r[k] for r in rows[max(0, i - SMOOTH): i + SMOOTH + 1] if r[k] is not None]
            sm.append(mean(win) if win else None)
        for r, v in zip(rows, sm):
            r[k] = v
    return rows


def _day_label(s: str) -> str:
    d = date.fromisoformat(s)
    return f"{d.day} {d.strftime('%b')}"


# ---------------------------------------------------------------------------
# Result for the page
# ---------------------------------------------------------------------------
def judge(cmp: dict, area, yield_per_ha, driver: int = 0) -> dict:
    """Verdict, yield numbers and table for the chosen driver (the HTML's wxShow())."""
    if int(driver) not in DRIVERS:
        raise ValueError("judge by 0 (rainfall) or 1 (mean temperature)")
    d = int(driver)
    r = cmp["scenarios"][d]
    v = V[d]
    a, y0, good = parse_inputs(area, yield_per_ha)
    c = classify(r["pct"])
    pct_txt = "" if abs(r["pct"]) < 0.05 else sg(r["pct"]) + "%"
    st = model.state()

    yields = None
    if good:
        y1 = y0 * (1 + r["pct"] / 100)
        lo, hi = y0 * r["p5"] / r["bm"], y0 * r["p95"] / r["bm"]
        yields = {"expected_t_ha": y0, "resulted_t_ha": y1, "range_t_ha": [lo, hi],
                  "expected_mt": y0 * a, "resulted_mt": y1 * a, "area_ha": a,
                  "text": (f"From {fmt(y0, 2)} to about {fmt(y1, 2)} t/ha (90% of simulated years: "
                           f"{fmt(lo, 2)}–{fmt(hi, 2)} t/ha). On {fmt(a, 2)} ha that is "
                           f"{fmt(y0 * a, 1)} → {fmt(y1 * a, 1)} MT of palay.")}

    if d == 0:
        why = (f"rainfall in the last {cmp['days']} days was {fmt(cmp['ratio'] * 100)}% "
               "of normal for these dates")
    else:
        why = f"temperature was {sg(cmp['temp_recent'] - cmp['temp_normal'], 2)} °C compared with normal for these dates"
    note = (f"Judged by {v.name.lower()}: {why}. Chance of a low year (below {fmt(r100(st.y_star))} MT "
            f"province-wide): {fmt(r['ps'] * 100)}% (baseline {fmt(r['bp'] * 100)}%).")
    if st.models[d].fit.p >= 0.05:
        note += " This driver is not statistically significant with six years of data, so treat the result as illustrative."

    rows = []
    for i, s in enumerate(cmp["scenarios"]):
        u = V[i]
        rows.append({
            "driver": f"{u.icon} {u.name}",
            "recent": f"{fmt(cmp['rain_recent'], 1)} mm/day" if i == 0 else f"{fmt(cmp['temp_recent'], 2)} °C",
            "normal": f"{fmt(cmp['rain_normal'], 1)} mm/day" if i == 0 else f"{fmt(cmp['temp_normal'], 2)} °C",
            "scenario": f"{fmt(s['xs'], u.dp)} {u.unit}" + (" ⚠" if s["out_of_range"] else ""),
            "out_of_range": s["out_of_range"],
            "change": f"{sg(s['pct'])}%",
            "low_year": f"{fmt(s['ps'] * 100)}%",
        })

    cur = cmp["current"]

    def cv(k, d_, unit):
        return f"{fmt(cur[k], d_)}{unit}" if cur.get(k) is not None else "n/a"

    times = cmp["times"]
    return {
        "driver": d,
        "cls": c,
        "title": f"Your yield: {VERDICT_WORDS[c]} {pct_txt}".strip(),
        "pct": r["pct"],
        "valid_inputs": good,
        "yields": yields,
        "inputs_message": None if good else (
            "Enter an area and an expected yield above (both greater than 0) to see your own numbers. "
            "The percentage change is shown anyway."),
        "note": note,
        "current": {"temperature": cv("temperature_2m", 1, " °C"), "humidity": cv("relative_humidity_2m", 0, "%"),
                    "rain": cv("precipitation", 1, " mm"), "wind": cv("wind_speed_10m", 0, " km/h")},
        "window": (f"Window compared: {_day_label(times[0])} to {_day_label(times[-1])}, against the same dates "
                   f"in {PAPER[0][0]}–{PAPER[-1][0]}."),
        "table": rows,
    }


def check(area, yield_per_ha, days: int = 30, driver: int = 0, timeout: int = 20) -> dict:
    """Full live weather check: download, compare, judge, and the chart series."""
    days = int(days)
    if days not in WINDOWS:
        raise ValueError("weather window must be 30, 60 or 90 days")
    recent = fetch_recent(days, timeout)
    hist = fetch_history(timeout)
    cmp = compare(recent, hist, days)
    out = judge(cmp, area, yield_per_ha, driver)
    out["series"] = daily_series(recent, hist, cmp["times"])
    out["comparison"] = {k: cmp[k] for k in ("rain_recent", "rain_normal", "temp_recent", "temp_normal", "ratio", "days")}
    return out
