"""
routes package: the JSON API the page calls.

    simulate.py   POST /api/simulate, GET /api/simulate/init, …
    history.py    GET  /api/history, GET /api/history/scatter
    weather.py    POST /api/weather, POST /api/weather/judge
    data_edit.py  GET/POST /api/data, POST /api/data/restore, POST /api/data/reroll

Each module exposes a Flask Blueprint called `bp`; app.py registers them
under the /api prefix. Shared helpers for reading request input are defined
here, before the route modules are imported.
"""

from __future__ import annotations

import math

from flask import request


def body() -> dict:
    """JSON body of the request ({} if there is none or it is not JSON)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def as_bool(value, default: bool = False) -> bool:
    """Accepts true/false, 1/0, "yes"/"no", "on"/"off"."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def as_int(value, default: int, name: str = "value") -> int:
    """Integer input; raises ValueError (→ HTTP 400) if it is not a whole number."""
    if value is None or value == "":
        return default
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number")
    if not math.isfinite(f) or f != int(f):
        raise ValueError(f"{name} must be a whole number")
    return int(f)


def as_float(value, default: float | None, name: str = "value") -> float | None:
    """Number input; raises ValueError (→ HTTP 400) if it is not a number."""
    if value is None or value == "":
        return default
    try:
        f = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(f):
        raise ValueError(f"{name} must be a number")
    return f


# Imported after the helpers so the route modules can use them.
from .simulate import bp as simulate_bp      # noqa: E402
from .history import bp as history_bp        # noqa: E402
from .weather import bp as weather_bp        # noqa: E402
from .data_edit import bp as data_edit_bp    # noqa: E402

ALL_BLUEPRINTS = [simulate_bp, history_bp, weather_bp, data_edit_bp]

__all__ = ["body", "as_bool", "as_int", "as_float",
           "simulate_bp", "history_bp", "weather_bp", "data_edit_bp", "ALL_BLUEPRINTS"]
