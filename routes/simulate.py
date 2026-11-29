"""
Climate simulator tab.

GET  /api/simulate/init     everything the tab needs when the page opens
POST /api/simulate          slider values + area + yield → all results
GET  /api/simulate/ranges   slider ranges (normal or extended)
POST /api/simulate/preset   preset button or "Replay a past year" → slider values
GET  /api/simulate/models   fitted lines and data for the charts
"""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from simulator import model, yield_calc
from simulator.data import MAX_HITS, TYPHOON_SOURCES, V

from . import as_bool, as_float, as_int, body

bp = Blueprint("simulate", __name__)


def _run(values, selected=model.COMBINED, linked=False, local=False, fast=False,
         area=yield_calc.DEFAULT_AREA_HA, yield_per_ha=yield_calc.DEFAULT_YIELD_T_HA, typhoon="none") -> dict:
    """Run the simulation and attach the harvest views."""
    out = model.simulate(values, selected=selected, linked=linked, local=local, fast=fast, typhoon=typhoon)
    out["crop"] = {"area_ha": area, "yield_t_ha": yield_per_ha}
    out.update(yield_calc.all_views(out, area, yield_per_ha))
    return out


@bp.get("/simulate/init")
def init():
    """Drivers, slider ranges, presets, years, chart data and the first result at the averages."""
    extended = as_bool(request.args.get("extended"))
    st = model.state()
    return jsonify(
        drivers=[v.to_dict() for v in V],
        combined={"index": model.COMBINED, "name": model.COMBINED_NAME, "icon": model.COMBINED_ICON},
        typhoons=model.typhoon_options(),
        typhoon_sources=TYPHOON_SOURCES,
        storm_max_hits=MAX_HITS,
        ranges=model.slider_ranges(extended),
        presets=model.presets(),
        years=[int(r[0]) for r in st.data],
        models=model.models_summary(),
        verification=model.verification(),
        defaults={"area_ha": yield_calc.DEFAULT_AREA_HA, "yield_t_ha": yield_calc.DEFAULT_YIELD_T_HA,
                  "values": model.averages(), "selected": model.COMBINED, "typhoon": "none"},
        result=_run(model.averages()),
    )


@bp.post("/simulate")
def simulate():
    """Main endpoint, called whenever a slider, box, checkbox, preset or driver changes.

    Body (all optional):
    {
      "values":   [rain_mm, temp_c, wind_kmh, cyclones],   default: 2020–2025 averages
      "selected": 4,          view: 0 rain, 1 temp, 2 wind, 3 cyclones (one driver), 4 all inputs combined
      "typhoon":  "none",     tropical cyclone hitting the province: none, td, ts, ty, sty
      "linked":   false,      temperature follows rainfall
      "local":    false,      vary the map by municipality
      "fast":     false,      lighter simulation while dragging a slider
      "area":     1,          area planted (ha)
      "yield":    4           yield per hectare in an average year (t/ha)
    }
    """
    b = body()
    values = b.get("values")
    if values is None:
        values = model.averages()
    if not isinstance(values, list):
        raise ValueError("values must be a list of four numbers")
    values = [as_float(x, None, V[i].name if i < len(V) else "value") for i, x in enumerate(values)]
    if any(x is None for x in values):
        raise ValueError("every climate value must be a number")

    area = as_float(b.get("area"), yield_calc.DEFAULT_AREA_HA, "area")
    yield_per_ha = as_float(b.get("yield"), yield_calc.DEFAULT_YIELD_T_HA, "yield")
    return jsonify(_run(
        values,
        selected=as_int(b.get("selected"), model.COMBINED, "selected"),
        typhoon=str(b.get("typhoon") or "none"),
        linked=as_bool(b.get("linked")),
        local=as_bool(b.get("local")),
        fast=as_bool(b.get("fast")),
        area=area,
        yield_per_ha=yield_per_ha,
    ))


@bp.get("/simulate/ranges")
def ranges():
    """Slider ranges; ?extended=1 allows values beyond the observed range."""
    return jsonify(ranges=model.slider_ranges(as_bool(request.args.get("extended"))))


@bp.post("/simulate/preset")
def preset():
    """A preset button ({"name": "dry"}) or a past year ({"year": 2024}).

    Returns the new slider values and the driver to select (null = keep the current one).
    Presets always turn the temperature link off, like the original page.
    """
    b = body()
    if b.get("year") not in (None, ""):
        year = as_int(b.get("year"), 0, "year")
        return jsonify(values=model.replay_year(year), selected=None, linked=False, label=f"Replay {year}")
    name = str(b.get("name", "")).strip().lower()
    all_presets = model.presets()
    if name not in all_presets:
        raise ValueError(f"unknown preset; use one of: {', '.join(all_presets)}")
    p = all_presets[name]
    return jsonify(values=p["values"], selected=p["selected"], linked=False, label=p["label"])


@bp.get("/simulate/models")
def models():
    """Fitted lines and observed data (reload after the data table changes)."""
    return jsonify(model.models_summary())