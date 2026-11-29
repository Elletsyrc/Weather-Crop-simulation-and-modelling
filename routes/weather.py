"""
Live weather check tab.

POST /api/weather         download Daet weather and judge the yield
POST /api/weather/judge   re-judge the last download (area, yield or driver changed; no new download)

Body:
{
  "area":   1,     area planted (ha)
  "yield":  4,     expected yield (t/ha)
  "days":   30,    weather window: 30, 60 or 90
  "driver": 0      judge by 0 = rainfall, 1 = mean temperature
}
"""

from __future__ import annotations

import threading

from flask import Blueprint, current_app, jsonify

from simulator import weather
from simulator.yield_calc import DEFAULT_AREA_HA, DEFAULT_YIELD_T_HA

from . import as_float, as_int, body

bp = Blueprint("weather", __name__)

# Last download, so changing the area, yield or driver does not download again
# (the original page did the same). One local user, so one slot is enough.
_last: dict | None = None
_lock = threading.Lock()


def _inputs(b: dict) -> tuple[float, float, int]:
    area = as_float(b.get("area"), DEFAULT_AREA_HA, "area")
    yld = as_float(b.get("yield"), DEFAULT_YIELD_T_HA, "yield")
    driver = as_int(b.get("driver"), 0, "driver")
    return area, yld, driver


def _error(e: Exception):
    return jsonify(
        error="Weather unavailable",
        message=f"Could not get weather data ({e}). Check your internet connection and try again.",
    ), 502


@bp.post("/weather")
def check():
    """Download recent and 2020–2025 weather, compare, and judge the yield."""
    global _last
    b = body()
    area, yld, driver = _inputs(b)
    days = as_int(b.get("days"), 30, "days")
    timeout = current_app.config.get("WEATHER_TIMEOUT", 20)
    try:
        if days not in weather.WINDOWS:
            raise ValueError("weather window must be 30, 60 or 90 days")
        recent = weather.fetch_recent(days, timeout)
        hist = weather.fetch_history(timeout)
        cmp = weather.compare(recent, hist, days)
    except weather.WeatherError as e:
        with _lock:
            _last = None
        return _error(e)

    series = weather.daily_series(recent, hist, cmp["times"])
    with _lock:
        _last = {"cmp": cmp, "series": series}
    return jsonify(_result(cmp, series, area, yld, driver))


@bp.post("/weather/judge")
def judge():
    """Recalculate the verdict from the last download with new area, yield or driver."""
    with _lock:
        last = _last
    if last is None:
        return jsonify(error="No weather loaded",
                       message="Press “Get current weather data” first."), 409
    area, yld, driver = _inputs(body())
    return jsonify(_result(last["cmp"], last["series"], area, yld, driver))


def _result(cmp: dict, series: list, area: float, yld: float, driver: int) -> dict:
    out = weather.judge(cmp, area, yld, driver)
    out["series"] = series
    out["comparison"] = {k: cmp[k] for k in
                         ("rain_recent", "rain_normal", "temp_recent", "temp_normal", "ratio", "days")}
    out["status"] = "Weather loaded from Open-Meteo for Daet."
    return out
