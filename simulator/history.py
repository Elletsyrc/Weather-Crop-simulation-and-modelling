"""
history.py: the 'Historical data & climate analysis' tab.

Ported from hBuild(), the colour classifiers (hcP, hcR, hcT, hcC, hcW),
hCh(), hSc() and hCorr() in the HTML. Python computes every number and
text; the browser only draws the charts.
"""

from __future__ import annotations

from .data import (
    H,
    H_CYCLONES,
    H_MONTHS,
    H_NAMES,
    H_PALAY,
    H_RAIN,
    H_TEMP,
    H_WIND,
    H_YEAR,
)
from .model import fmt
from .statistics import fit, mean

DEFAULT_YEAR = 2025

# Columns the scatter chart can use (value in the <select>)
SCATTER_COLUMNS = {
    H_RAIN: ("Annual rainfall", "mm", 0),
    H_TEMP: ("Mean temperature", "°C", 2),
    H_WIND: ("Cyclone wind speed", "km/h", 0),
    H_CYCLONES: ("Number of cyclones", "", 0),
}

# Correlation bars: label and column
CORRELATIONS = [("Annual rainfall", H_RAIN), ("Mean temperature", H_TEMP),
                ("Cyclone wind speed", H_WIND), ("Cyclone frequency", H_CYCLONES)]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def data_years() -> list[list]:
    """Years that have data (the HTML's HD)."""
    return [r for r in H if r[H_PALAY] is not None]


def avg(col: int) -> float:
    """2020–2025 average of a column (the HTML's HM)."""
    return mean([r[col] for r in data_years()])


def pc(a: float, b: float) -> float:
    """Percentage change from b to a."""
    return (a - b) / b * 100


def hsg(p: float) -> str:
    """'▲ +3.2%' or '▼ −3.2%'."""
    return f"▲ +{fmt(p, 1)}%" if p >= 0 else f"▼ −{fmt(-p, 1)}%"


# ---------------------------------------------------------------------------
# Colour classes: (label, CSS variable)
# ---------------------------------------------------------------------------
def class_palay(r) -> tuple[str, str]:
    p = pc(r[H_PALAY], avg(H_PALAY))
    return ("Above average", "--up") if p > 5 else ("Below average", "--dn") if p < -5 else ("Near average", "--st")


def class_rain(r) -> tuple[str, str]:
    p = pc(r[H_RAIN], avg(H_RAIN))
    return ("Wet", "--ln") if p > 5 else ("Dry", "--st") if p < -5 else ("Normal", "--up")


def class_temp(r) -> tuple[str, str]:
    d = r[H_TEMP] - avg(H_TEMP)
    return ("Warm", "--dn") if d > 0.3 else ("Cool", "--ln") if d < -0.3 else ("Normal", "--up")


def class_cyclones(r) -> tuple[str, str]:
    c = r[H_CYCLONES]
    return ("Severe", "--dn") if c >= 4 else ("Active", "--st") if c >= 2 else ("Quiet", "--up")


def class_wind(r) -> tuple[str, str]:
    w = r[H_WIND]
    if w >= 118:
        return "Typhoon strength", "--dn"
    if w >= 89:
        return "Severe tropical storm", "--st"
    if w >= 62:
        return "Tropical storm", "--ln"
    return "Tropical depression", "--up"


def _an(word: str) -> str:
    """'a' or 'an' before a word."""
    return "an" if word[:1].lower() in "aeiou" else "a"


def _link(r: float) -> str:
    a = abs(r)
    return "strong" if a >= 0.7 else "moderate" if a >= 0.4 else "weak"


# ---------------------------------------------------------------------------
# Tab content
# ---------------------------------------------------------------------------
def insights() -> list[str]:
    """The five bullet points under the year buttons (HTML with <b>)."""
    hd = data_years()
    mx = max(hd, key=lambda r: r[H_PALAY])
    mn = min(hd, key=lambda r: r[H_PALAY])
    bz = max(hd, key=lambda r: r[H_CYCLONES])
    wm = max(hd, key=lambda r: r[H_TEMP])
    srt = sorted(hd, key=lambda r: r[H_RAIN])
    dry, wet = srt[:3], srt[-3:]

    def ap(rows):
        return mean([r[H_PALAY] for r in rows])

    def yl(rows):
        return ", ".join(str(y) for y in sorted(r[H_YEAR] for r in rows))

    palay = [r[H_PALAY] for r in hd]
    fr = fit([r[H_RAIN] for r in hd], palay)
    ft = fit([r[H_TEMP] for r in hd], palay)
    fc = fit([r[H_CYCLONES] for r in hd], palay)

    def sign(r):
        return "negative" if r < 0 else "positive"

    return [
        f"Palay peaked in <b>{mx[H_YEAR]}</b> ({fmt(mx[H_PALAY])} MT) and was lowest in <b>{mn[H_YEAR]}</b> "
        f"({fmt(mn[H_PALAY])} MT), a drop of {fmt(-pc(mn[H_PALAY], mx[H_PALAY]), 1)}%.",
        f"The three wettest years ({yl(wet)}) averaged <b>{fmt(ap(wet))} MT</b> of palay, against "
        f"<b>{fmt(ap(dry))} MT</b> in the three driest years ({yl(dry)}): {hsg(pc(ap(wet), ap(dry)))}.",
        f"Rainfall shows a <b>{_link(fr.r)} {sign(fr.r)}</b> link with palay "
        f"(r = {fmt(fr.r, 3)}, p = {fmt(fr.p, 3)}).",
        f"Mean temperature shows a {_link(ft.r)} {sign(ft.r)} link (r = {fmt(ft.r, 3)}, p = {fmt(ft.p, 3)}); "
        f"the warmest year was {wm[H_YEAR]} ({fmt(wm[H_TEMP], 2)} °C).",
        f"Cyclone count shows a {_link(fc.r)} link with palay (r = {fmt(fc.r, 3)}); the busiest year, "
        f"{bz[H_YEAR]}, had {bz[H_CYCLONES]} cyclones yet produced {fmt(bz[H_PALAY])} MT.",
    ]


def kpis() -> list[dict]:
    """The six summary cards."""
    hd = data_years()
    first, last, prev = hd[0], hd[-1], hd[-2]
    mx = max(hd, key=lambda r: r[H_PALAY])
    mn = min(hd, key=lambda r: r[H_PALAY])
    bz = max(hd, key=lambda r: r[H_CYCLONES])
    wm = max(hd, key=lambda r: r[H_TEMP])
    cm = min(hd, key=lambda r: r[H_TEMP])
    lp, fp = pc(last[H_PALAY], prev[H_PALAY]), pc(last[H_PALAY], first[H_PALAY])
    pk = pc(last[H_PALAY], mx[H_PALAY])

    def card(icon, title, value, sub, colour):
        return {"icon": icon, "title": title, "value": value, "sub": sub, "color": colour}

    return [
        card("🌾", f"Total palay, {last[H_YEAR]}", f"{fmt(last[H_PALAY])} MT",
             f"{hsg(lp)} vs {prev[H_YEAR]} · {hsg(fp)} vs {first[H_YEAR]}", "--up" if lp >= 0 else "--dn"),
        card("🏆", "Best and lowest year", f"{mx[H_YEAR]} / {mn[H_YEAR]}",
             f"{fmt(mx[H_PALAY])} MT vs {fmt(mn[H_PALAY])} MT", "--st"),
        card("📉", "Latest vs peak year", hsg(pk),
             f"{last[H_YEAR]}: {fmt(last[H_PALAY])} MT vs {mx[H_YEAR]}: {fmt(mx[H_PALAY])} MT",
             "--up" if pk >= 0 else "--dn"),
        card("🌧️", "Average annual rainfall", f"{fmt(avg(H_RAIN))} mm",
             f"{last[H_YEAR]}: {fmt(last[H_RAIN])} mm ({hsg(pc(last[H_RAIN], avg(H_RAIN)))})", class_rain(last)[1]),
        card("🌡️", "Average mean temperature", f"{fmt(avg(H_TEMP), 2)} °C",
             f"Warmest {wm[H_YEAR]} ({fmt(wm[H_TEMP], 2)}) · coolest {cm[H_YEAR]} ({fmt(cm[H_TEMP], 2)})",
             class_temp(last)[1]),
        card("🌀", f"Cyclones, {first[H_YEAR]}–{last[H_YEAR]}", fmt(sum(r[H_CYCLONES] for r in hd)),
             f"Average {fmt(avg(H_CYCLONES), 1)} per year · busiest {bz[H_YEAR]} ({bz[H_CYCLONES]})",
             class_cyclones(bz)[1]),
    ]


def year_detail(year: int) -> dict:
    """The verdict card for the selected year."""
    r = next((x for x in H if x[H_YEAR] == int(year)), None)
    if r is None:
        raise ValueError(f"no row for {year}")
    if r[H_PALAY] is None:
        return {"year": r[H_YEAR], "has_data": False, "cls": "",
                "title": str(r[H_YEAR]),
                "message": (f"No data yet for {r[H_YEAR]} ({r[H_MONTHS]} months of climate data). The palay, "
                            "climate and cyclone values stay blank until the Annual, Daet Monthly and "
                            "Typhoons tabs are filled.")}
    hd = data_years()
    i = H.index(r)
    pv = H[i - 1] if i > 0 and H[i - 1][H_PALAY] is not None else None
    a, b, c, d, e = class_palay(r), class_rain(r), class_temp(r), class_cyclones(r), class_wind(r)
    rank = sorted(hd, key=lambda x: -x[H_PALAY]).index(r) + 1
    dt = r[H_TEMP] - avg(H_TEMP)
    return {
        "year": r[H_YEAR],
        "has_data": True,
        "cls": "increase" if a[1] == "--up" else "decrease" if a[1] == "--dn" else "",
        "title": f"{r[H_YEAR]}: {a[0].lower()} palay",
        "subtitle": (f"{_an(b[0]).capitalize()} {b[0].lower()} year with {c[0].lower()} temperatures and "
                     f"{_an(d[0])} {d[0].lower()} cyclone season."),
        "palay": {"value": f"{fmt(r[H_PALAY])} MT", "label": a[0], "color": a[1],
                  "vs_prev": f"{hsg(pc(r[H_PALAY], pv[H_PALAY]))} vs {pv[H_YEAR]}" if pv else "",
                  "sub": f"Rank {rank} of {len(hd)} years · {hsg(pc(r[H_PALAY], avg(H_PALAY)))} vs average"},
        "rain": {"value": f"{fmt(r[H_RAIN], 1)} mm", "label": b[0], "color": b[1],
                 "vs_avg": f"{hsg(pc(r[H_RAIN], avg(H_RAIN)))} vs average",
                 "sub": f"{r[H_MONTHS]} months of climate data"},
        "temp": {"value": f"{fmt(r[H_TEMP], 2)} °C", "label": c[0], "color": c[1],
                 "vs_avg": f"{'+' if dt >= 0 else '−'}{fmt(abs(dt), 2)} °C vs average",
                 "sub": f"Average {fmt(avg(H_TEMP), 2)} °C"},
        "cyclones": {"value": f"{r[H_CYCLONES]} · {fmt(r[H_WIND], 1)} km/h",
                     "label": d[0], "color": d[1], "wind_label": e[0], "wind_color": e[1],
                     "sub": r[H_NAMES]},
    }


def table(year: int) -> dict:
    """Data table with colour scales (shade 0–1 within each column)."""
    hd = data_years()
    shaded = {H_PALAY: "--up", H_RAIN: "--ln", H_TEMP: "--dn", H_CYCLONES: "--st", H_WIND: "--st"}
    rng = {c: (min(r[c] for r in hd), max(r[c] for r in hd)) for c in shaded}
    rows = []
    for i, x in enumerate(H):
        cells = {}
        for c, (dp) in [(H_PALAY, 0), (H_MONTHS, 0), (H_RAIN, 1), (H_TEMP, 2), (H_CYCLONES, 0), (H_WIND, 1)]:
            v = x[c]
            if v is None:
                cells[c] = {"text": "", "shade": None, "color": None}
                continue
            if c in shaded and x[H_PALAY] is not None:
                lo, hi = rng[c]
                t = (v - lo) / (hi - lo) if hi > lo else 0.5
                cells[c] = {"text": fmt(v, dp), "shade": round(10 + 55 * t), "color": shaded[c]}
            else:
                cells[c] = {"text": fmt(v, dp), "shade": None, "color": None}
        if x[H_PALAY] is None or i == 0 or H[i - 1][H_PALAY] is None:
            vs = {"text": "—", "color": None}
        else:
            p = pc(x[H_PALAY], H[i - 1][H_PALAY])
            vs = {"text": hsg(p), "color": "--up" if p >= 0 else "--dn"}
        rows.append({
            "year": x[H_YEAR], "selected": x[H_YEAR] == int(year),
            "palay": cells[H_PALAY], "vs_prev": vs, "months": cells[H_MONTHS],
            "rain": cells[H_RAIN], "temp": cells[H_TEMP], "cyclones": cells[H_CYCLONES],
            "wind": cells[H_WIND], "names": x[H_NAMES] or "",
        })
    return {"columns": ["Year", "Total palay (MT)", "vs prev.", "Months", "Annual rain (mm)", "TMEAN (°C)",
                        "Cyclones", "Wind (km/h)", "Cyclone names"], "rows": rows}


def charts() -> dict:
    """Series for the five year-by-year charts (None = no data, drawn as 'no data')."""
    def col(c):
        return [r[c] for r in H]

    def cls(fn):
        return [fn(r)[1] if r[H_PALAY] is not None else None for r in H]

    ap, ar, at = avg(H_PALAY), avg(H_RAIN), avg(H_TEMP)

    def idx(c, a):
        return [r[c] / a * 100 if r[c] is not None else None for r in H]

    return {
        "years": col(H_YEAR),
        "palay": {"values": col(H_PALAY), "colors": cls(class_palay), "average": ap,
                  "legend": [["Above", "--up"], ["Near", "--st"], ["Below", "--dn"]]},
        "rain": {"values": col(H_RAIN), "colors": cls(class_rain), "average": ar,
                 "legend": [["Wet", "--ln"], ["Normal", "--up"], ["Dry", "--st"]]},
        "temp": {"values": col(H_TEMP), "average": at, "legend": [["TMEAN", "--dn"]]},
        "cyclones": {"values": col(H_CYCLONES), "colors": cls(class_cyclones), "wind": col(H_WIND),
                     "legend": [["Quiet", "--up"], ["Active", "--st"], ["Severe", "--dn"], ["Wind (km/h)", "--tx"]]},
        "index": {"palay": idx(H_PALAY, ap), "rain": idx(H_RAIN, ar), "temp": idx(H_TEMP, at),
                  "legend": [["Palay", "--up"], ["Rainfall", "--ln"], ["TMEAN", "--dn"]]},
    }


def scatter(col: int = H_RAIN) -> dict:
    """'Palay vs climate, year by year' scatter with the straight-line fit."""
    col = int(col)
    if col not in SCATTER_COLUMNS:
        raise ValueError("scatter column must be 3 (rain), 4 (temperature), 5 (cyclones) or 7 (wind)")
    name, unit, dp = SCATTER_COLUMNS[col]
    hd = data_years()
    xs, ys = [r[col] for r in hd], [r[H_PALAY] for r in hd]
    f = fit(xs, ys)
    return {
        "column": col, "name": name, "unit": unit, "dp": dp,
        "years": [r[H_YEAR] for r in hd], "x": xs, "y": ys,
        "colors": [class_palay(r)[1] for r in hd],
        "fit": {"b0": f.b0, "b1": f.b1, "r": f.r, "R2": f.R2, "p": f.p},
        "label": f"Palay (MT), vertical · r = {fmt(f.r, 3)}, R² = {fmt(f.R2, 2)}, p = {fmt(f.p, 3)}",
    }


def correlations() -> list[dict]:
    """'How strongly each climate factor moves with palay' bars."""
    hd = data_years()
    palay = [r[H_PALAY] for r in hd]
    out = []
    for name, c in CORRELATIONS:
        f = fit([r[c] for r in hd], palay)
        a = abs(f.r)
        out.append({"name": name, "r": f.r, "p": f.p, "significant": bool(f.p < 0.05),
                    "color": "--dn" if a >= 0.7 else "--st" if a >= 0.4 else "--mu",
                    "label": f"r = {fmt(f.r, 2)}{' ★' if f.p < 0.05 else ''}", "p_label": f"p = {fmt(f.p, 3)}"})
    return out


def summary(year: int = DEFAULT_YEAR, scatter_col: int = H_RAIN) -> dict:
    """Everything the historical tab needs, in one response."""
    return {
        "year": int(year),
        "years": [{"year": r[H_YEAR], "has_data": r[H_PALAY] is not None} for r in H],
        "insights": insights(),
        "kpis": kpis(),
        "detail": year_detail(year),
        "table": table(year),
        "charts": charts(),
        "scatter": scatter(scatter_col),
        "correlations": correlations(),
    }
