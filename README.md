# 🌾 Camarines Norte Climate–Palay Simulator (Python / Flask)

A Python version of the HTML simulator built from the paper
**“Simulation-Based Analysis of Climate Variability and Rice Productivity in Camarines Norte” (2020–2025).**

Python (Flask, NumPy, SciPy) does all the calculations: the regressions, p-values, leave-one-out
cross-validation, the 10,000-draw Monte Carlo simulation, the expected vs resulted harvest, and the
live weather comparison. The browser shows the same interface as the original HTML file.

> The simulator shows what the fitted model produces under the climate you choose. It is **not a forecast.**

---

## Features

| Tab | What it does |
|---|---|
| 🗂️ **Historical data & climate analysis** | Palay, rainfall, temperature and cyclones for 2020–2026, with charts, colour scales and correlations |
| 📊 **Climate simulator** | Climate sliders with exact-value boxes, crop planted inputs (area and yield per hectare), the expected vs resulted harvest in metric tons (MT), an animated rice field, the province map, a histogram of 10,000 simulated years, and cause-and-effect charts |
| ☁️ **Live weather check** | Downloads recent Daet weather from Open-Meteo and judges your yield against 2020–2025 normals |

---

## Requirements

- **Python 3.10 or newer** ([download](https://www.python.org/downloads/)). On Windows, tick **“Add Python to PATH”** when installing.
- An internet connection, used only for the Live weather check tab.

---

## Installation

### 1. Open a terminal in the project folder

```bash
cd camarines_norte_simulator
```

### 2. Create a virtual environment

**Windows (Command Prompt or PowerShell)**
```bash
python -m venv venv
venv\Scripts\activate
```

**macOS / Linux**
```bash
python3 -m venv venv
source venv/bin/activate
```

You should now see `(venv)` at the start of the line.

> PowerShell may say *“running scripts is disabled”*. If it does, run
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then activate again.

### 3. Install the packages

```bash
pip install -r requirements.txt
```

---

## Running the app

```bash
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

To stop the server, press **Ctrl + C** in the terminal.

### Optional settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `5000` | Port the server listens on |
| `HOST` | `127.0.0.1` | Use `0.0.0.0` to open it from another device on the same Wi-Fi |
| `FLASK_DEBUG` | `1` | `0` turns off auto-reload and debug pages |
| `MC_DRAWS` | `10000` | Monte Carlo draws (K) |
| `MC_DRAWS_DRAG` | `2000` | Lighter draws while a slider is being dragged |
| `MC_SEED` | `2026` | Random seed, the same as the HTML version |
| `WEATHER_TIMEOUT` | `20` | Seconds to wait for Open-Meteo |

Example (Windows):
```bash
set PORT=8000
python app.py
```
Example (macOS / Linux):
```bash
PORT=8000 python app.py
```

---

## Project structure

```
camarines_norte_simulator/
├── app.py                 # Flask entry point: starts the server, registers routes
├── requirements.txt       # flask, numpy, scipy, requests
├── README.md              # this file
│
├── simulator/             # all the math
│   ├── data.py            # paper dataset, historical table, driver definitions
│   ├── statistics.py      # regression, Pearson r, p-value, LOOCV
│   ├── monte_carlo.py     # seeded draws, simulation, shortfall probability
│   ├── model.py           # builds the models, computes results per driver
│   ├── yield_calc.py      # expected vs resulted harvest (MT)
│   ├── history.py         # historical tab calculations
│   └── weather.py         # Open-Meteo fetch and comparison
│
├── routes/                # JSON API used by the page
│   ├── simulate.py        # POST /api/simulate
│   ├── history.py         # GET  /api/history
│   ├── weather.py         # POST /api/weather
│   └── data_edit.py       # POST /api/data, POST /api/data/restore
│
├── templates/             # HTML (same layout as the original)
├── static/css/            # styles (same as the original)
├── static/js/             # sliders, canvas charts, rice field animation
└── tests/                 # checks against the paper's values


camarines_norte_simulator/
├── app.py                     # Flask entry point: starts the server, registers routes
├── requirements.txt           # flask, numpy, scipy, requests
├── README.md                  # how to install and run
│
├── simulator/                 # all the math, ported from the <script> block
│   ├── __init__.py
│   ├── data.py                # PAPER dataset (2020–2025), historical table H, drivers V
│   ├── statistics.py          # fit(), Pearson r, p-value, loocv(), mean/sd
│   ├── monte_carlo.py         # seeded random draws, sim(), shortfall probability, Y*
│   ├── model.py               # build(), update(): results for each driver, % change, verdict class
│   ├── yield_calc.py          # expected vs resulted harvest in MT, 90% range per area
│   ├── history.py             # historical tab: rankings, colour classes, correlations
│   └── weather.py             # Open-Meteo fetch + comparison with 2020–2025 normals
│
├── routes/                    # JSON API the page calls
│   ├── __init__.py
│   ├── simulate.py            # POST /api/simulate   (slider values + area + yield → results)
│   ├── history.py             # GET  /api/history
│   ├── weather.py             # POST /api/weather    (area, yield, window, driver)
│   └── data_edit.py           # POST /api/data       (editable data table, restore paper data)
│
├── templates/
│   ├── base.html              # header, tabs, theme
│   ├── index.html             # extends base, includes the three tabs
│   └── partials/
│       ├── tab_history.html
│       ├── tab_simulator.html # section 1 controls, yield header, rice field, map, charts
│       └── tab_weather.html
│
├── static/
│   ├── css/
│   │   └── style.css          # the current <style> block, unchanged
│   └── js/
│       ├── api.js             # fetch() calls to the Flask routes
│       ├── controls.js        # sliders, exact-value boxes, presets, sweep
│       ├── rice_field.js      # animated rice field canvas
│       ├── charts.js          # histogram, cause-and-effect, expected vs resulted chart
│       ├── map.js             # province SVG map
│       ├── history_charts.js
│       └── weather_charts.js
│
└── tests/
    ├── test_statistics.py     # checks r, p, slope, CV-R² against the paper's values
    └── test_monte_carlo.py
```

---

## API endpoints

| Method | URL | Purpose |
|---|---|---|
| `GET` | `/` | The simulator page |
| `GET` | `/api/health` | Server and model status |
| `POST` | `/api/simulate` | Climate values, area and yield → results for all four drivers |
| `GET` | `/api/history` | Historical tab data, rankings and correlations |
| `POST` | `/api/weather` | Area, yield, window and driver → live weather verdict |
| `POST` | `/api/data` | Edit a value in the data table and rebuild the models |
| `POST` | `/api/data/restore` | Restore the original paper data |

---

## Running the tests

```bash
pytest
```

The tests check that Python reproduces the paper's results:

| Driver | r | p | Slope |
|---|---|---|---|
| Rainfall | −0.837 | 0.038 | −19.5 MT/mm |
| Mean temperature | −0.660 | 0.154 | −16,432 MT/°C |
| Cyclone wind speed | −0.289 | 0.578 | −101.8 MT per km/h |
| Cyclone frequency | −0.066 | 0.901 | −356 MT per cyclone |

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `'python' is not recognized` | Reinstall Python with **Add Python to PATH** ticked, or use `py` instead of `python` |
| `ModuleNotFoundError: No module named 'flask'` | Activate the virtual environment, then run `pip install -r requirements.txt` again |
| `Address already in use` | Another program is using port 5000. Run with a different `PORT` |
| Live weather check fails | Check your internet connection. Open-Meteo is free and needs no API key |
| Page loads but charts are blank | Press **Ctrl + F5** to reload without the cache |

---

## Limits of the model

- Six annual data points show association, not causation. Only rainfall is significant (p = 0.038).
- The model uses production volume, not yield per hectare. Area harvested, irrigation and rice varieties are not in the data.
- One weather station (Daet) stands in for all twelve municipalities.
- Cyclone counts cover the whole Philippine Area of Responsibility, not only storms that hit the province.

---

## Credits

- Data and method: *Simulation-Based Analysis of Climate Variability and Rice Productivity in Camarines Norte* (2020–2025)
- Weather data: [Open-Meteo](https://open-meteo.com/) (free, no API key)
