# Smart Agriculture & Crop Yield Intelligence Dashboard

An interactive, beginner-friendly agricultural analytics platform built with **Python, Streamlit, Pandas, NumPy, Plotly, and Folium**. It combines multi-year Indian crop production, weather APIs, satellite agro-meteorology, soil characteristics, and wholesale mandi market prices to help **farmers, agronomists, students, and policy analysts** answer practical questions:

- **Which crops suit my region best?**
- **How does rainfall or heat affect harvest yield?**
- **When do mandi market prices usually peak — and when do they dip?**

> **Works 100% offline out of the box:** Includes a realistic 10-year Indian agricultural sample dataset (2015–2024 across 10 districts and 8 major crops) and clearly labels whenever sample data is active.

---

## Screenshots (Placeholders)

> Replace these placeholders with live captures from your local run (`streamlit run app.py`).

| Overview & India Map | Weather Rainfall Heatmap & Decomposition |
| :---: | :---: |
| `![Overview Tab Screenshot](docs/screenshots/overview_light.png)` | `![Weather Tab Screenshot](docs/screenshots/weather_heatmap.png)` |
| **Market Price Trends & Harvest Windows** | **Crop Suitability Scoring & Breakdown** |
| `![Market Prices Screenshot](docs/screenshots/market_prices.png)` | `![Crop Suitability Screenshot](docs/screenshots/crop_suitability.png)` |

---

## Key Features

- **Beginner-First Experience:**
  - Dedicated **Start Here** tab with a 3-step guide and one-click sample tour.
  - Dismissible first-visit welcome card with an interactive 4-step guided tour.
  - **"What am I looking at?"** summary card and expandable **"How to read this chart"** worked example (using live numbers from your active filters) on every tab.
  - Auto-generated plain-language insight sentences placed above every main chart.
  - Tooltips on every filter, metric, and slider, plus a searchable **Plain-Language Glossary** in both the sidebar and the About tab.
- **Four Free Data Sources + Offline Fallback:**
  - **Open Government Data (OGD) Platform India** (`data.gov.in`) — mandi prices (optional free API key or local CSV fallback).
  - **Open-Meteo Historical Weather API** — rainfall & temperature (no key required).
  - **NASA POWER Agroclimatology API** — solar radiation, temperature, rainfall & root-zone soil moisture (no key required).
  - **Kaggle Crop Production CSVs** — drop into `data/raw/` or upload directly inside the app.
- **End-to-End Analytics & Data Quality:**
  - Missing-value audit with 5 imputation strategies (Keep, Median, Mean, Interpolation, Drop).
  - Unusual-value detection via **IQR** and **Z-score** with Keep, Cap, or Remove options.
  - Correlation heatmap + ranked pairs (with explicit *"correlation does not prove cause"* reminder).
  - Multivariate **PCA** and interactive **Pairplot** matrix.
  - Monthly & seasonal (**Kharif, Rabi, Zaid**) resampling and additive **Seasonal Decomposition**.
- **Explainable Crop Suitability Module:**
  - Scores crops `0–100` on **Rainfall Match**, **Temperature Match**, **Reliable Harvest (Yield Stability)**, and **Market Price Strength**.
  - Interactive weight sliders auto-normalized to `100%`, a **"Why is this crop ranked here?"** factor breakdown, and a live **What-If** ranking preview.
- **Accessible Light & Dark Agriculture Theme:**
  - Deep forest green primary, earth-tone accents, colorblind-safe data palette, high contrast, and responsive column layouts.

---

## Quick Start (Under 5 Minutes)

### Prerequisites
- Python **3.10+** (verified on Python **3.12**)
- `pip` or [`uv`](https://docs.astral.sh/uv/)

### Option A — Windows (PowerShell)
```powershell
cd smart-agriculture-dashboard
.\setup.ps1 install
.\setup.ps1 run
```

### Option B — macOS / Linux (or Make)
```bash
cd smart-agriculture-dashboard
chmod +x setup.sh
./setup.sh install
./setup.sh run
# Or with Make:
make install
make run
```

### Option C — Manual Virtual Environment
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Open the URL printed in your terminal (usually `http://localhost:8501`).

---

## Free API Key & Local CSV Setup (Optional)

The app runs immediately in **Offline Sample Data** mode with zero setup. To connect live feeds:

1. **Copy `.env.example` to `.env`:**
   ```bash
   cp .env.example .env
   ```
2. **Open Government Data (OGD) India (Free Key):**
   - Register free at [https://data.gov.in](https://data.gov.in) and copy your API key from your profile dashboard.
   - Paste it into `.env`:
     ```env
     OGD_API_KEY=your_free_ogd_api_key_here
     ```
   - Or skip the key and drop a downloaded mandi CSV at `data/raw/ogd_market_prices.csv`.
3. **Open-Meteo & NASA POWER:** No API key needed — simply switch **Data Source Mode** in the sidebar to **Live APIs + Local CSVs**.
4. **Kaggle Crop Production CSVs:** Download an Indian crop production dataset from Kaggle and either place it at `data/raw/kaggle_crop_production.csv` or upload it directly on the **Data and Export** tab. See [`data/README.md`](data/README.md) for column mappings.

---

## Running Automated Tests

```bash
# Windows
.\setup.ps1 test

# macOS / Linux / Make
make test
# Or directly:
pytest -v tests/
```

---

## Project Folder Structure

```text
smart-agriculture-dashboard/
├── .streamlit/
│   └── config.toml           # Default Streamlit theme & server configuration
├── data/
│   ├── README.md             # Guide for placing Kaggle & OGD CSV files
│   ├── raw/                  # User-downloaded CSVs (ignored by git)
│   └── sample/               # Auto-generated sample CSV snapshot
├── docs/
│   ├── METHODOLOGY.md        # Statistical methods, cleaning rules & suitability math
│   └── DATA_DICTIONARY.md    # Every column, unit, source & valid range
├── logs/
│   └── app.log               # File-only rotating application log
├── tests/
│   ├── test_cleaning.py      # Unit tests for missing-value & outlier handling
│   ├── test_suitability.py   # Unit tests for 0-100 scoring & normalization
│   ├── test_explanations.py  # Unit tests for insights & glossary search
│   └── test_integration.py   # Full offline pipeline & headless Streamlit boot test
├── app.py                    # Main 9-tab Streamlit application
├── config.py                 # Themes (light/dark), agronomic profiles, logging & UI copy
├── data_loader.py            # OGD, Open-Meteo, NASA POWER, Kaggle & sample generator
├── cleaning.py               # Unit standardization, imputation & IQR/Z-score outliers
├── analysis.py               # KPIs, correlation, PCA, resampling & seasonal decomposition
├── visualization.py          # Shared Plotly theme, Folium map & all chart builders
├── suitability.py            # 0-100 crop suitability scoring & What-If simulator
├── explanations.py           # Plain-language insights, tab guides & glossary
├── ui_components.py          # Reusable KPI cards, banners, tour & theme CSS
├── requirements.txt          # Pinned package versions
├── Makefile / setup.ps1 / setup.sh
├── .env.example              # Environment variable template
├── USER_GUIDE.md             # Non-technical user manual & Nashik scenario
├── CONTRIBUTING.md
├── CHANGELOG.md
└── LICENSE
```

---

## Troubleshooting

| Problem | Likely Cause | Suggested Fix |
| :--- | :--- | :--- |
| **`streamlit` command not found** | Virtual environment is not activated. | Run `.\setup.ps1 run` (Windows) or activate `.venv` before running `streamlit run app.py`. |
| **API fallback banner appears in Live Mode** | Offline machine, corporate firewall, or temporary Open-Meteo / NASA POWER timeout. | Keep exploring seamlessly using the automatic sample fallback, or retry when online. Check `logs/app.log` for details. |
| **OGD prices still show sample data** | `OGD_API_KEY` is blank in `.env` and no `data/raw/ogd_market_prices.csv` exists. | Add your free key from `data.gov.in` to `.env`, or place a CSV in `data/raw/`. |
| **Empty chart ("No records match your current filters")** | Selected crop is not grown in the chosen season (e.g., Wheat + Kharif). | Select additional seasons in the sidebar or click **Reset Filters**. |
| **Seasonal Decomposition says "need at least 24 months"** | Year slider is narrowed to 1 year. | Expand the sidebar **Year Range** slider to at least 2 full years. |
| **Uploaded Kaggle CSV falls back to sample data** | Missing required column names (`Crop`, `Year`, `Production` or `Yield`). | Check supported column names in [`data/README.md`](data/README.md). |

---

## Documentation Links

- **[Non-Technical User Guide](USER_GUIDE.md)** — Tab-by-tab instructions, glossary, Nashik farmer scenario, and FAQ.
- **[Methodology](docs/METHODOLOGY.md)** — Verifiable mathematical formulas and data processing steps.
- **[Data Dictionary](docs/DATA_DICTIONARY.md)** — Full column-by-column schema and units.

## License

Licensed under the MIT License — see [`LICENSE`](LICENSE) for details.
