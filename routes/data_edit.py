"""
Editable data table, 'Check against the paper', restore and re-roll
(the "How the model works" section of the simulator tab).

GET  /api/data            the table and the paper check
POST /api/data            change one cell: {"row": 0, "col": 1, "value": 110000}
POST /api/data/restore    'Restore paper data' button
POST /api/data/reroll     'Re-roll random draws' button

Every change rebuilds the four models. The response carries everything the
page has to redraw: table, paper check, chart data and slider ranges.
Columns: 1 palay (MT), 2 rain (mm), 3 Tmean (°C), 4 cyclones, 5 wind (km/h).
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from simulator import model

from . import as_bool, as_float, as_int, body

bp = Blueprint("data_edit", __name__)


def _snapshot():
    """Everything the page reloads after the data or the random draws change."""
    extended = as_bool(request.args.get("extended"))
    s = model.state()
    return jsonify(
        table={"columns": model.TABLE_COLUMNS, "rows": model.get_data()},
        verification=model.verification(),
        models=model.models_summary(),
        ranges=model.slider_ranges(extended),
        averages=model.averages(),
        seed=s.seed,
    )


@bp.get("/data")
def get_table():
    return _snapshot()


@bp.post("/data")
def edit_cell():
    """Change one value. If it would make the model impossible to fit, the change is refused (400)."""
    b = body()
    row = as_int(b.get("row"), None, "row")
    col = as_int(b.get("col"), None, "col")
    value = as_float(b.get("value"), None, "value")
    if row is None or col is None or value is None:
        raise ValueError("send row, col and value")
    model.set_value(row, col, value)
    return _snapshot()


@bp.post("/data/restore")
def restore():
    model.restore()
    return _snapshot()


@bp.post("/data/reroll")
def reroll():
    model.reroll()
    return _snapshot()
