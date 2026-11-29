"""
Historical data & climate analysis tab.

GET /api/history?year=2025&scatter=3    everything the tab shows
GET /api/history/scatter?col=4          only the 'Palay vs climate' scatter

scatter / col: 3 = annual rainfall, 4 = mean temperature, 7 = cyclone wind speed, 5 = number of cyclones
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from simulator import history
from simulator.data import H, H_RAIN, H_YEAR

from . import as_int

bp = Blueprint("history", __name__)

VALID_YEARS = {r[H_YEAR] for r in H}


@bp.get("/history")
def summary():
    """Year buttons, insights, summary cards, year detail, table, chart series, scatter and correlations."""
    year = as_int(request.args.get("year"), history.DEFAULT_YEAR, "year")
    if year not in VALID_YEARS:
        raise ValueError(f"year must be one of {sorted(VALID_YEARS)}")
    col = as_int(request.args.get("scatter"), H_RAIN, "scatter")
    return jsonify(history.summary(year, col))


@bp.get("/history/scatter")
def scatter():
    """Only the scatter chart, for when the climate variable <select> changes."""
    col = as_int(request.args.get("col"), H_RAIN, "col")
    return jsonify(history.scatter(col))
