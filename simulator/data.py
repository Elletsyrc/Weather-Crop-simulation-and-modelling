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


# ---------------------------------------------------------------------------
# Tropical cyclone scenario ("Tropical cyclone this season" dropdown)
#
# Choosing a category switches the two cyclone sliders into STORM MODE:
#   • the wind slider becomes that category's sustained wind (limited to its range)
#   • the frequency slider becomes the NUMBER OF TIMES that category hit the crops
# Each hit adds its rain to the year and causes its own crop damage.
#
# Wind ranges follow PAGASA's official Philippine scale (2022):
#   tropical depression ≤ 61 km/h · tropical storm 62–88 · severe tropical storm 89–117
#   typhoon 118–184 · super typhoon ≥ 185 km/h
# The two storm classes are merged into one "Tropical storm" option (62–117 km/h).
# wind_min of the depression and wind_max of the super typhoon are practical slider limits.
#
# NOT FROM THE PAPER (the paper has no storm-damage data). Illustrative assumptions:
#   rain_mm     extra rainfall ONE hit adds to the year (enters the rainfall regression)
#   loss_low/high  direct crop damage of ONE hit (lodging, flooding), % of the crop still in
#               the field; the weakest wind in the category gives loss_low, the strongest loss_high
# Damage ranges are anchored on Philippine studies:
#   • Boeke et al. (2019): 11 historical typhoons destroyed on average 7.1% of provincial rice area
#   • Blanc & Strobl (2016): typhoons cut provincial quarterly rice output by about 6% on average;
#     the worst quarter was more than 25% below its potential
# Edit these numbers here if your adviser prefers other values.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Typhoon:
    key: str
    name: str
    icon: str
    wind_range: str
    wind_min: float      # slider limits in storm mode (km/h)
    wind_max: float
    wind_kmh: float      # default (representative) sustained wind
    rain_mm: float       # extra rain per hit
    loss_low: float      # % of the crop lost per hit at wind_min
    loss_high: float     # % of the crop lost per hit at wind_max
    level: int           # 0 none … 4 super typhoon (drives the rice-field animation)
    description: str

    @property
    def loss_mean(self) -> float:
        return (self.loss_low + self.loss_high) / 2

    def position(self, wind: float) -> float:
        """Where a wind speed sits inside this category: 0 = weakest, 1 = strongest."""
        if self.wind_max <= self.wind_min:
            return 0.5
        return min(1.0, max(0.0, (wind - self.wind_min) / (self.wind_max - self.wind_min)))

    def loss_at(self, wind: float) -> float:
        """Crop loss (%) of one hit at this wind speed (linear within the category's range)."""
        return self.loss_low + (self.loss_high - self.loss_low) * self.position(wind)

    def to_dict(self) -> dict:
        return {"key": self.key, "name": self.name, "icon": self.icon, "wind_range": self.wind_range,
                "wind_min": self.wind_min, "wind_max": self.wind_max, "wind_kmh": self.wind_kmh,
                "rain_mm": self.rain_mm, "loss_low": self.loss_low, "loss_high": self.loss_high,
                "loss_mean": self.loss_mean, "level": self.level, "description": self.description}


TYPHOONS: list[Typhoon] = [
    Typhoon("none", "No tropical cyclone hits", "☀️", "—", 0, 0, 0, 0, 0, 0, 0,
            "The wind and frequency sliders describe all cyclones entering the PAR, as in the paper."),
    Typhoon("td", "Tropical Depression", "🌧️", "61 km/h or less", 30, 61, 50, 75, 0, 1, 1,
            "Weakest stage: an organised system with maximum sustained winds of 61 km/h or less. "
            "Mostly a rain event; little wind damage."),
    Typhoon("ts", "Tropical Storm", "🌬️", "62–117 km/h", 62, 117, 90, 125, 1, 4, 2,
            "Sustained winds of 62–117 km/h (PAGASA tropical storm and severe tropical storm) with a "
            "more organised structure and stronger rain bands. Some lodging and flooding of rice."),
    Typhoon("ty", "Typhoon", "🌀", "118–184 km/h", 118, 184, 150, 200, 4, 10, 3,
            "Sustained winds of 118–184 km/h; the western North Pacific name for a hurricane. "
            "Widespread lodging and flooding, worst when the crop is heading."),
    Typhoon("sty", "Super Typhoon", "🌪️", "185 km/h or more", 185, 260, 220, 300, 10, 25, 4,
            "The most intense typhoons: sustained winds of 185 km/h or more (PAGASA); the strongest "
            "exceed 240 km/h. Severe crop destruction, as with Haiyan (Yolanda) in 2013."),
]

MAX_HITS = 7   # frequency slider limit in storm mode (the most PAR cyclones in one year, 2020)

TYPHOON_SOURCES = [
    "PAGASA tropical cyclone intensity scale (2022): TD ≤ 61, TS 62–88, STS 89–117, TY 118–184, STY ≥ 185 km/h.",
    "Boeke et al. (2019), Towards predicting rice loss due to typhoons in the Philippines: "
    "average 7.1% of provincial rice area lost (11 typhoons).",
    "Blanc & Strobl (2016), Assessing the impact of typhoons on rice production in the Philippines: "
    "about 6% average provincial quarterly loss; worst quarter more than 25% below potential.",
]


def typhoon(key: str | None) -> Typhoon:
    """Typhoon option by key ('none', 'td', 'ts', 'ty', 'sty')."""
    key = (key or "none").strip().lower()
    for t in TYPHOONS:
        if t.key == key:
            return t
    raise ValueError("typhoon must be one of: " + ", ".join(t.key for t in TYPHOONS))