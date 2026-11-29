"""
data.py: every fixed dataset the simulator uses.

PAPER  the six years (2020–2025) used to fit the regressions (simulator tab)
H      the historical table, 2020–2026 (historical data tab)
V      the four climate drivers and how to display them
TILES  the twelve municipalities on the schematic province map
"""

from __future__ import annotations

from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Paper dataset, 2020–2025
# columns: 0 year, 1 palay (MT), 2 rainfall (mm), 3 mean temperature (°C),
#          4 cyclone count, 5 average cyclone wind (km/h)
# ---------------------------------------------------------------------------
PAPER: list[list[float]] = [
    [2020, 108512, 3990.6, 27.56, 7, 122.9],
    [2021, 116293, 3754.7, 27.01, 1, 120.0],
    [2022, 109792, 3842.9, 27.09, 2, 152.5],
    [2023, 108390, 4673.9, 28.12, 1, 55.0],
    [2024, 85902, 4815.3, 28.14, 3, 145.0],
    [2025, 90321, 4897.5, 27.72, 2, 125.0],
]

# Column indexes in PAPER (same numbers as the editable data table)
COL_YEAR, COL_PALAY, COL_RAIN, COL_TEMP, COL_CYCLONES, COL_WIND = range(6)


def paper_copy() -> list[list[float]]:
    """A fresh, editable copy of the paper data (the HTML's D = PAPER.map(r => r.slice()))."""
    return [row[:] for row in PAPER]


def column(data: list[list[float]], col: int) -> list[float]:
    """One column of a table as a list of floats."""
    return [float(row[col]) for row in data]


# ---------------------------------------------------------------------------
# The four climate drivers (the HTML's V array)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Driver:
    name: str   # display name
    unit: str   # unit shown after values
    col: int    # column in PAPER
    dp: int     # decimal places when displayed
    icon: str   # emoji shown in the UI
    key: str    # short id used in the API

    def to_dict(self) -> dict:
        return {"name": self.name, "unit": self.unit, "col": self.col,
                "dp": self.dp, "icon": self.icon, "key": self.key}


V: list[Driver] = [
    Driver("Rainfall", "mm", COL_RAIN, 0, "🌧️", "rain"),
    Driver("Mean temperature", "°C", COL_TEMP, 2, "🌡️", "temp"),
    Driver("Cyclone wind speed", "km/h", COL_WIND, 0, "🌀", "wind"),
    Driver("Cyclone frequency", "per year", COL_CYCLONES, 1, "🌪️", "cyclones"),
]

# ---------------------------------------------------------------------------
# Values reported in the paper, used by the "Check against the paper" table
# r, p, slope b, out-of-sample (LOOCV) R², baseline low-year %
# ---------------------------------------------------------------------------
PAPER_STATS: list[dict] = [
    {"r": -0.837, "p": 0.038, "b": -19.5, "cv": 0.405, "bp": 10},
    {"r": -0.660, "p": 0.154, "b": -16432, "cv": -0.31, "bp": 16},
    {"r": -0.289, "p": 0.578, "b": -101.8, "cv": -0.76, "bp": 22},
    {"r": -0.066, "p": 0.901, "b": -356, "cv": -8.01, "bp": 23},
]

# ---------------------------------------------------------------------------
# Historical table, 2020–2026 (historical data tab)
# columns: 0 year, 1 total palay (MT), 2 months of climate data,
#          3 annual rainfall (mm), 4 average TMEAN (°C), 5 cyclones,
#          6 cyclone names, 7 average wind (km/h)
# None = no data yet (2026)
# ---------------------------------------------------------------------------
H: list[list] = [
    [2020, 108512.07, 12, 3990.60, 27.56, 7, "AMBO, BUTCHOY, OFEL, QUINTA, ROLLY, TONYO, ULYSSES", 122.9],
    [2021, 116292.63, 12, 3754.70, 27.01, 1, "JOLINA", 120.0],
    [2022, 109792.43, 12, 3842.90, 27.09, 2, "KARDING, PAENG", 152.5],
    [2023, 108390.12, 12, 4673.90, 28.12, 1, "AMANG", 55.0],
    [2024, 85901.66, 12, 4815.30, 28.14, 3, "AGHON, ENTENG, PEPITO", 145.0],
    [2025, 90320.77, 12, 4897.50, 27.72, 2, "RAMIL, UWAN", 125.0],
    [2026, None, 0, None, None, None, "", None],
]

H_YEAR, H_PALAY, H_MONTHS, H_RAIN, H_TEMP, H_CYCLONES, H_NAMES, H_WIND = range(8)

# ---------------------------------------------------------------------------
# Province map: code, municipality, SVG polygon points, illustrative local factor
# (coast feels more change, inland less; NOT in the paper)
# ---------------------------------------------------------------------------
TILES: list[tuple[str, str, str, float]] = [
    ("CAP", "Capalonga", "20,140 60,60 150,25 170,100 110,110", 1.15),
    ("JP", "J. Panganiban", "20,140 110,110 90,190 30,230", 1.1),
    ("PAR", "Paracale", "110,110 170,100 150,190 90,190", 1.05),
    ("SLR", "S. L. Ruiz", "150,25 215,45 225,110 170,100", 1.0),
    ("TAL", "Talisay", "215,45 265,80 285,140 225,110", 1.05),
    ("VIN", "Vinzons", "265,80 320,115 340,175 285,140", 1.05),
    ("DAE", "Daet", "320,115 380,150 340,175", 1.0),
    ("MER", "Mercedes", "380,150 385,200 320,215 340,175", 1.1),
    ("BAS", "Basud", "340,175 320,215 285,200 285,140", 0.95),
    ("SV", "San Vicente", "285,140 225,110 215,185 285,200", 0.95),
    ("LAB", "Labo", "170,100 225,110 215,185 255,255 190,265 160,330 80,300 30,230 90,190 150,190", 0.9),
    ("SE", "Sta. Elena", "215,185 285,200 320,215 330,250 250,300 160,330 190,265 255,255", 0.85),
]

# Daet weather station (used by the live weather tab)
DAET = {"lat": 14.1122, "lon": 122.9553, "timezone": "Asia/Manila"}
