"""Central configuration, theme palette, agronomic profiles, logging, and UI text strings.

All visual tokens, domain constants, API URLs, and user-facing copy live here so the
dashboard can be customized, audited, or translated from a single location.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Project Metadata & Paths
# ---------------------------------------------------------------------------
APP_NAME: str = "Smart Agriculture & Crop Yield Intelligence"
APP_SHORT_NAME: str = "AgriYield Intelligence"
APP_SUBTITLE: str = (
    "Connecting historical crop production, weather patterns, soil health, and market prices "
    "to support practical farming and policy decisions."
)
APP_VERSION: str = "1.0.0"

BASE_DIR: Path = Path(__file__).resolve().parent
DATA_DIR: Path = BASE_DIR / "data"
RAW_DATA_DIR: Path = DATA_DIR / "raw"
SAMPLE_DATA_DIR: Path = DATA_DIR / "sample"
LOGS_DIR: Path = BASE_DIR / "logs"
LOG_FILE: Path = LOGS_DIR / "app.log"


def load_env_file(env_path: Path | None = None) -> None:
    """Load key=value pairs from a local `.env` file into `os.environ` if unset.

    Args:
        env_path: Optional explicit path to a `.env` file. Defaults to `BASE_DIR / ".env"`.
    """
    target = env_path or (BASE_DIR / ".env")
    if not target.exists():
        return
    try:
        for raw_line in target.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        # Logging may not be initialized yet; fail silently so startup never crashes.
        pass


load_env_file()


def setup_logging(logger_name: str = "agri_dashboard") -> logging.Logger:
    """Configure file-only rotating logging so technical logs never leak into the UI.

    Args:
        logger_name: Name of the logger to return.

    Returns:
        Configured `logging.Logger` instance writing to `logs/app.log`.
    """
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(logger_name)
    if not logger.handlers:
        level_name = os.getenv("APP_LOG_LEVEL", "INFO").upper()
        level = getattr(logging, level_name, logging.INFO)
        logger.setLevel(level)
        logger.propagate = False

        handler = RotatingFileHandler(
            LOG_FILE,
            maxBytes=2 * 1024 * 1024,
            backupCount=3,
            encoding="utf-8",
        )
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    return logger


# ---------------------------------------------------------------------------
# API Configuration (All Free Public Endpoints)
# ---------------------------------------------------------------------------
API_CONFIG: dict[str, Any] = {
    "timeout_seconds": int(os.getenv("APP_API_TIMEOUT_SECONDS", "12")),
    "ogd": {
        "base_url": "https://api.data.gov.in/resource",
        "market_resource_id": os.getenv(
            "OGD_MARKET_RESOURCE_ID", "9ef84268-d588-465a-a308-a864a43d0070"
        ),
        "production_resource_id": os.getenv(
            "OGD_PRODUCTION_RESOURCE_ID", "35be999b-0208-4354-b557-f6ca9a5355de"
        ),
        "env_var": "OGD_API_KEY",
    },
    "open_meteo": {
        "archive_url": "https://archive-api.open-meteo.com/v1/archive",
        "forecast_url": "https://api.open-meteo.com/v1/forecast",
    },
    "nasa_power": {
        "daily_point_url": "https://power.larc.nasa.gov/api/temporal/daily/point",
        "community": "AG",
        "parameters": "ALLSKY_SFC_SW_DWN,T2M,PRECTOTCORR,GWETROOT",
    },
}


# ---------------------------------------------------------------------------
# Theme Palette (Light & Dark Modes, Colorblind-Safe Data Colors)
# ---------------------------------------------------------------------------
THEMES: dict[str, dict[str, Any]] = {
    "light": {
        "name": "Light",
        "primary": "#1B5E20",          # Deep agricultural forest green
        "primary_mid": "#2E7D32",      # Lush leaf green
        "primary_soft": "#E6F2E7",     # Soft sage highlight
        "accent_terracotta": "#B85C30",  # Earth terracotta
        "accent_ochre": "#B87D14",     # Harvest wheat ochre
        "accent_soil": "#6D4C41",      # Rich loam brown
        "accent_water": "#006994",     # Irrigation blue
        "bg": "#F5F7F4",               # Neutral light grey-sage
        "surface": "#FFFFFF",          # Card surface
        "surface_alt": "#EBF1E9",      # Sidebar / callout surface
        "text": "#1A241C",             # High-contrast charcoal text
        "text_muted": "#4B5B4E",       # Accessible secondary text (>= 4.5:1)
        "border": "#D2DDD0",
        "grid": "#DFE7DD",
        "positive": "#1B6E2D",
        "negative": "#B33A2B",
        "warning": "#9C6500",
        "warning_bg": "#FFF6E0",
        "info_bg": "#EBF4EC",
        "error_bg": "#FDECEA",
        "folium_tiles": "OpenStreetMap",
        "chart_palette": [
            "#1B5E20",  # Deep green
            "#D55E00",  # Vermilion (Okabe-Ito)
            "#0072B2",  # Ocean blue (Okabe-Ito)
            "#C98A00",  # Harvest amber
            "#8E4585",  # Plum
            "#008B74",  # Teal
            "#6D4C41",  # Earth brown
            "#5698C4",  # Sky blue
        ],
        "heatmap_rainfall": [
            [0.0, "#F7FBF6"],
            [0.25, "#C7E9C0"],
            [0.5, "#74C476"],
            [0.75, "#238B45"],
            [1.0, "#00441B"],
        ],
        "heatmap_corr": [
            [0.0, "#B3472A"],
            [0.5, "#F7F7F5"],
            [1.0, "#1B5E20"],
        ],
    },
    "dark": {
        "name": "Dark",
        "primary": "#66BB6A",
        "primary_mid": "#43A047",
        "primary_soft": "#1C3120",
        "accent_terracotta": "#E58B5B",
        "accent_ochre": "#E8B752",
        "accent_soil": "#BC988A",
        "accent_water": "#4FC3F7",
        "bg": "#111713",
        "surface": "#1A231D",
        "surface_alt": "#222E26",
        "text": "#EDF4EF",
        "text_muted": "#A9BCB0",
        "border": "#2F3E34",
        "grid": "#2A382E",
        "positive": "#66BB6A",
        "negative": "#EF766B",
        "warning": "#F2C14E",
        "warning_bg": "#332912",
        "info_bg": "#1B2E20",
        "error_bg": "#381B18",
        "folium_tiles": "OpenStreetMap",
        "chart_palette": [
            "#66BB6A",  # Leaf green
            "#F08A4B",  # Warm terracotta
            "#4FA8E8",  # Clear blue
            "#F2C14E",  # Golden ochre
            "#D891C8",  # Soft orchid
            "#3CC8A4",  # Mint teal
            "#C49D8E",  # Sand brown
            "#88C9F2",  # Light sky
        ],
        "heatmap_rainfall": [
            [0.0, "#1A231D"],
            [0.25, "#1E4629"],
            [0.5, "#2E7D42"],
            [0.75, "#5BB86B"],
            [1.0, "#B9F0C0"],
        ],
        "heatmap_corr": [
            [0.0, "#E06B52"],
            [0.5, "#222E26"],
            [1.0, "#5CC268"],
        ],
    },
}


# ---------------------------------------------------------------------------
# Indian Agricultural Regions & Agro-Climatic Reference Profiles
# ---------------------------------------------------------------------------
REGIONS: dict[str, dict[str, Any]] = {
    "Nashik": {
        "state": "Maharashtra",
        "zone": "Western Maharashtra Plateau",
        "lat": 19.9975,
        "lon": 73.7898,
        "soil_type": "Medium Black (Regur)",
        "soil_ph": 7.3,
        "soil_nitrogen_kg_ha": 245.0,
        "soil_phosphorus_kg_ha": 24.0,
        "soil_potassium_kg_ha": 340.0,
        "soil_organic_carbon_pct": 0.62,
        "annual_rainfall_mm": 780.0,
        "mean_temp_c": 25.4,
        "solar_rad_mj_m2": 19.8,
        "soil_moisture_pct": 31.0,
        "primary_crops": ["Soybean", "Cotton", "Wheat", "Maize", "Sugarcane", "Chickpea"],
    },
    "Nagpur (Vidarbha)": {
        "state": "Maharashtra",
        "zone": "Vidarbha Plateau",
        "lat": 21.1458,
        "lon": 79.0882,
        "soil_type": "Deep Black Cotton",
        "soil_ph": 7.6,
        "soil_nitrogen_kg_ha": 220.0,
        "soil_phosphorus_kg_ha": 21.0,
        "soil_potassium_kg_ha": 360.0,
        "soil_organic_carbon_pct": 0.54,
        "annual_rainfall_mm": 980.0,
        "mean_temp_c": 27.6,
        "solar_rad_mj_m2": 20.1,
        "soil_moisture_pct": 29.0,
        "primary_crops": ["Cotton", "Soybean", "Wheat", "Chickpea", "Rice", "Maize"],
    },
    "Pune": {
        "state": "Maharashtra",
        "zone": "Western Deccan",
        "lat": 18.5204,
        "lon": 73.8567,
        "soil_type": "Medium Black Loam",
        "soil_ph": 7.2,
        "soil_nitrogen_kg_ha": 260.0,
        "soil_phosphorus_kg_ha": 26.0,
        "soil_potassium_kg_ha": 320.0,
        "soil_organic_carbon_pct": 0.68,
        "annual_rainfall_mm": 760.0,
        "mean_temp_c": 25.0,
        "solar_rad_mj_m2": 19.5,
        "soil_moisture_pct": 33.0,
        "primary_crops": ["Sugarcane", "Soybean", "Wheat", "Groundnut", "Maize", "Chickpea"],
    },
    "Ludhiana": {
        "state": "Punjab",
        "zone": "Indo-Gangetic Plain",
        "lat": 30.9010,
        "lon": 75.8573,
        "soil_type": "Fertile Alluvial",
        "soil_ph": 7.5,
        "soil_nitrogen_kg_ha": 310.0,
        "soil_phosphorus_kg_ha": 34.0,
        "soil_potassium_kg_ha": 295.0,
        "soil_organic_carbon_pct": 0.71,
        "annual_rainfall_mm": 720.0,
        "mean_temp_c": 23.6,
        "solar_rad_mj_m2": 18.7,
        "soil_moisture_pct": 38.0,
        "primary_crops": ["Wheat", "Rice", "Cotton", "Maize", "Sugarcane", "Chickpea"],
    },
    "Karnal": {
        "state": "Haryana",
        "zone": "Indo-Gangetic Plain",
        "lat": 29.6857,
        "lon": 76.9905,
        "soil_type": "Alluvial Loam",
        "soil_ph": 7.7,
        "soil_nitrogen_kg_ha": 295.0,
        "soil_phosphorus_kg_ha": 31.0,
        "soil_potassium_kg_ha": 285.0,
        "soil_organic_carbon_pct": 0.65,
        "annual_rainfall_mm": 690.0,
        "mean_temp_c": 24.2,
        "solar_rad_mj_m2": 18.9,
        "soil_moisture_pct": 36.0,
        "primary_crops": ["Wheat", "Rice", "Sugarcane", "Maize", "Cotton", "Chickpea"],
    },
    "Indore": {
        "state": "Madhya Pradesh",
        "zone": "Malwa Plateau",
        "lat": 22.7196,
        "lon": 75.8577,
        "soil_type": "Deep Black (Malwa)",
        "soil_ph": 7.4,
        "soil_nitrogen_kg_ha": 250.0,
        "soil_phosphorus_kg_ha": 25.0,
        "soil_potassium_kg_ha": 370.0,
        "soil_organic_carbon_pct": 0.64,
        "annual_rainfall_mm": 940.0,
        "mean_temp_c": 25.3,
        "solar_rad_mj_m2": 19.6,
        "soil_moisture_pct": 34.0,
        "primary_crops": ["Soybean", "Wheat", "Chickpea", "Maize", "Cotton", "Groundnut"],
    },
    "Guntur": {
        "state": "Andhra Pradesh",
        "zone": "Coastal Andhra",
        "lat": 16.3067,
        "lon": 80.4365,
        "soil_type": "Black Cotton & Red Loam",
        "soil_ph": 7.4,
        "soil_nitrogen_kg_ha": 270.0,
        "soil_phosphorus_kg_ha": 28.0,
        "soil_potassium_kg_ha": 310.0,
        "soil_organic_carbon_pct": 0.60,
        "annual_rainfall_mm": 910.0,
        "mean_temp_c": 28.6,
        "solar_rad_mj_m2": 19.2,
        "soil_moisture_pct": 35.0,
        "primary_crops": ["Rice", "Cotton", "Maize", "Groundnut", "Chickpea", "Sugarcane"],
    },
    "Thanjavur": {
        "state": "Tamil Nadu",
        "zone": "Cauvery Delta",
        "lat": 10.7870,
        "lon": 79.1378,
        "soil_type": "Deltaic Alluvial",
        "soil_ph": 6.9,
        "soil_nitrogen_kg_ha": 285.0,
        "soil_phosphorus_kg_ha": 29.0,
        "soil_potassium_kg_ha": 275.0,
        "soil_organic_carbon_pct": 0.74,
        "annual_rainfall_mm": 1050.0,
        "mean_temp_c": 28.9,
        "solar_rad_mj_m2": 18.8,
        "soil_moisture_pct": 42.0,
        "primary_crops": ["Rice", "Sugarcane", "Groundnut", "Maize", "Cotton", "Soybean"],
    },
    "Mysuru": {
        "state": "Karnataka",
        "zone": "Southern Transition Zone",
        "lat": 12.2958,
        "lon": 76.6394,
        "soil_type": "Red Sandy Loam",
        "soil_ph": 6.6,
        "soil_nitrogen_kg_ha": 235.0,
        "soil_phosphorus_kg_ha": 22.0,
        "soil_potassium_kg_ha": 260.0,
        "soil_organic_carbon_pct": 0.58,
        "annual_rainfall_mm": 820.0,
        "mean_temp_c": 24.8,
        "solar_rad_mj_m2": 19.1,
        "soil_moisture_pct": 33.0,
        "primary_crops": ["Maize", "Rice", "Sugarcane", "Groundnut", "Cotton", "Soybean"],
    },
    "Anand": {
        "state": "Gujarat",
        "zone": "Middle Gujarat",
        "lat": 22.5645,
        "lon": 72.9289,
        "soil_type": "Sandy Loam (Goradu)",
        "soil_ph": 7.5,
        "soil_nitrogen_kg_ha": 260.0,
        "soil_phosphorus_kg_ha": 27.0,
        "soil_potassium_kg_ha": 300.0,
        "soil_organic_carbon_pct": 0.56,
        "annual_rainfall_mm": 840.0,
        "mean_temp_c": 27.2,
        "solar_rad_mj_m2": 20.3,
        "soil_moisture_pct": 30.0,
        "primary_crops": ["Cotton", "Groundnut", "Wheat", "Rice", "Maize", "Soybean"],
    },
}


# ---------------------------------------------------------------------------
# Crop Agronomic Profiles (used for sample generation, harvest shading, & suitability)
# ---------------------------------------------------------------------------
CROP_PROFILES: dict[str, dict[str, Any]] = {
    "Wheat": {
        "seasons": ["Rabi"],
        "opt_rainfall_mm": (300.0, 650.0),
        "tol_rainfall_mm": (150.0, 950.0),
        "opt_temp_c": (16.0, 24.0),
        "tol_temp_c": (10.0, 31.0),
        "base_yield_t_ha": 3.6,
        "base_price_inr_q": 2250.0,
        "price_annual_growth": 0.048,
        "harvest_months": [3, 4],
        "water_need": "Moderate",
        "description": "Cool-season staple grain that thrives in mild winters with timely irrigation.",
    },
    "Rice": {
        "seasons": ["Kharif", "Rabi"],
        "opt_rainfall_mm": (900.0, 1450.0),
        "tol_rainfall_mm": (550.0, 2100.0),
        "opt_temp_c": (23.0, 30.5),
        "tol_temp_c": (18.0, 36.0),
        "base_yield_t_ha": 3.9,
        "base_price_inr_q": 2180.0,
        "price_annual_growth": 0.045,
        "harvest_months": [10, 11],
        "water_need": "High",
        "description": "Water-loving grain well suited to warm monsoon plains and river deltas.",
    },
    "Soybean": {
        "seasons": ["Kharif"],
        "opt_rainfall_mm": (600.0, 950.0),
        "tol_rainfall_mm": (400.0, 1300.0),
        "opt_temp_c": (22.0, 28.5),
        "tol_temp_c": (17.0, 34.0),
        "base_yield_t_ha": 1.65,
        "base_price_inr_q": 4450.0,
        "price_annual_growth": 0.055,
        "harvest_months": [10, 11],
        "water_need": "Moderate",
        "description": "Short-duration oilseed legume that fixes soil nitrogen and fits black soils well.",
    },
    "Cotton": {
        "seasons": ["Kharif"],
        "opt_rainfall_mm": (600.0, 1000.0),
        "tol_rainfall_mm": (400.0, 1350.0),
        "opt_temp_c": (24.0, 31.0),
        "tol_temp_c": (19.0, 37.0),
        "base_yield_t_ha": 1.85,
        "base_price_inr_q": 6400.0,
        "price_annual_growth": 0.052,
        "harvest_months": [11, 12],
        "water_need": "Moderate",
        "description": "High-value warm-weather fiber crop suited to deep black soils with dry harvest skies.",
    },
    "Sugarcane": {
        "seasons": ["Kharif", "Zaid"],
        "opt_rainfall_mm": (850.0, 1400.0),
        "tol_rainfall_mm": (600.0, 2000.0),
        "opt_temp_c": (24.0, 31.0),
        "tol_temp_c": (18.0, 36.0),
        "base_yield_t_ha": 74.0,
        "base_price_inr_q": 340.0,
        "price_annual_growth": 0.038,
        "harvest_months": [1, 2, 3],
        "water_need": "Very High",
        "description": "Long-duration cash crop producing high biomass per hectare where irrigation is reliable.",
    },
    "Maize": {
        "seasons": ["Kharif", "Rabi", "Zaid"],
        "opt_rainfall_mm": (550.0, 950.0),
        "tol_rainfall_mm": (350.0, 1350.0),
        "opt_temp_c": (20.0, 28.5),
        "tol_temp_c": (15.0, 35.0),
        "base_yield_t_ha": 3.4,
        "base_price_inr_q": 2050.0,
        "price_annual_growth": 0.044,
        "harvest_months": [9, 10],
        "water_need": "Moderate",
        "description": "Adaptable cereal grown across all three seasons for food, poultry feed, and starch.",
    },
    "Groundnut": {
        "seasons": ["Kharif", "Zaid"],
        "opt_rainfall_mm": (500.0, 850.0),
        "tol_rainfall_mm": (320.0, 1200.0),
        "opt_temp_c": (23.0, 30.0),
        "tol_temp_c": (18.0, 35.0),
        "base_yield_t_ha": 1.95,
        "base_price_inr_q": 5850.0,
        "price_annual_growth": 0.051,
        "harvest_months": [10, 11],
        "water_need": "Low to Moderate",
        "description": "Hardy oilseed legume that prefers well-drained sandy or red loam soils.",
    },
    "Chickpea": {
        "seasons": ["Rabi"],
        "opt_rainfall_mm": (250.0, 550.0),
        "tol_rainfall_mm": (120.0, 850.0),
        "opt_temp_c": (17.0, 25.0),
        "tol_temp_c": (11.0, 31.0),
        "base_yield_t_ha": 1.35,
        "base_price_inr_q": 5350.0,
        "price_annual_growth": 0.050,
        "harvest_months": [3, 4],
        "water_need": "Low",
        "description": "Drought-tolerant winter pulse that thrives on residual post-monsoon soil moisture.",
    },
}

SEASONS: list[str] = ["Kharif", "Rabi", "Zaid"]

SEASON_MONTH_MAP: dict[int, str] = {
    6: "Kharif",
    7: "Kharif",
    8: "Kharif",
    9: "Kharif",
    10: "Kharif",
    11: "Rabi",
    12: "Rabi",
    1: "Rabi",
    2: "Rabi",
    3: "Rabi",
    4: "Zaid",
    5: "Zaid",
}

HARVEST_WINDOWS: dict[str, tuple[int, int, str]] = {
    "Kharif": (10, 11, "Kharif harvest window (Oct-Nov)"),
    "Rabi": (3, 4, "Rabi harvest window (Mar-Apr)"),
    "Zaid": (5, 6, "Zaid harvest window (May-Jun)"),
}

# ---------------------------------------------------------------------------
# Standardized Columns, Units, and Plain-Language Labels
# ---------------------------------------------------------------------------
COLUMN_LABELS: dict[str, str] = {
    "year": "Year",
    "month": "Month",
    "date": "Date",
    "region": "Region / District",
    "state": "State",
    "crop": "Crop",
    "season": "Growing Season",
    "area_ha": "Planted Area (hectares)",
    "production_tonnes": "Total Production (tonnes)",
    "yield_t_ha": "Crop Yield (tonnes/ha)",
    "rainfall_mm": "Rainfall (mm)",
    "temperature_c": "Average Temperature (°C)",
    "solar_radiation_mj_m2": "Sunlight Energy (MJ/m²/day)",
    "soil_moisture_pct": "Root-Zone Soil Moisture (%)",
    "soil_ph": "Soil Acidity / Alkalinity (pH)",
    "soil_nitrogen_kg_ha": "Soil Nitrogen (kg/ha)",
    "soil_phosphorus_kg_ha": "Soil Phosphorus (kg/ha)",
    "soil_potassium_kg_ha": "Soil Potassium (kg/ha)",
    "price_inr_quintal": "Market Price (INR/quintal)",
    "soil_type": "Soil Type",
}

COLUMN_UNITS: dict[str, str] = {
    "area_ha": "ha",
    "production_tonnes": "tonnes",
    "yield_t_ha": "t/ha",
    "rainfall_mm": "mm",
    "temperature_c": "°C",
    "solar_radiation_mj_m2": "MJ/m²/day",
    "soil_moisture_pct": "%",
    "soil_ph": "pH",
    "soil_nitrogen_kg_ha": "kg/ha",
    "soil_phosphorus_kg_ha": "kg/ha",
    "soil_potassium_kg_ha": "kg/ha",
    "price_inr_quintal": "INR/quintal",
}

NUMERIC_ANALYSIS_COLUMNS: list[str] = [
    "yield_t_ha",
    "area_ha",
    "production_tonnes",
    "rainfall_mm",
    "temperature_c",
    "solar_radiation_mj_m2",
    "soil_moisture_pct",
    "soil_ph",
    "soil_nitrogen_kg_ha",
    "price_inr_quintal",
]

# ---------------------------------------------------------------------------
# Centralized UI Copy & Tooltips (Easy to edit or translate)
# ---------------------------------------------------------------------------
TAB_NAMES: list[str] = [
    "Start Here",
    "Overview",
    "Crop Analysis",
    "Weather and Rainfall",
    "Market Prices",
    "Data Quality",
    "Crop Suitability",
    "Data and Export",
    "About",
]

UI_STRINGS: dict[str, Any] = {
    "sidebar_title": "Dashboard Controls",
    "theme_label": "Color Theme",
    "theme_help": "Switch between Light mode (best in bright daylight) and Dark mode (easier on the eyes at night).",
    "data_mode_label": "Data Source Mode",
    "data_mode_help": (
        "Offline Sample Data runs instantly with realistic 10-year Indian agricultural records. "
        "Live APIs + Local CSVs fetches live weather from Open-Meteo and NASA POWER, OGD market data "
        "(when an API key is set), and any Kaggle CSV files you place in data/raw/."
    ),
    "region_filter_label": "Regions / Districts",
    "region_filter_help": "Pick one or more farming districts to focus the entire dashboard on those areas.",
    "crop_filter_label": "Crops",
    "crop_filter_help": "Choose which crops to compare across yield, weather sensitivity, and market prices.",
    "year_filter_label": "Year Range",
    "year_filter_help": "Slide both ends to look at a single harvest year or a multi-year trend (up to 10 years).",
    "season_filter_label": "Growing Seasons",
    "season_filter_help": (
        "Filter by Indian cropping calendar: Kharif (monsoon, Jun-Oct), "
        "Rabi (winter, Nov-Mar), or Zaid (summer, Apr-Jun)."
    ),
    "sample_banner": (
        "Sample Data Mode Active: You are viewing realistic, built-in demonstration data "
        "(2015-2024 across 10 Indian districts) so every feature works completely offline. "
        "Switch to 'Live APIs + Local CSVs' in the sidebar anytime to pull fresh weather and market feeds."
    ),
    "empty_state_title": "No records match your current filters",
    "empty_state_body": (
        "This usually happens when a crop is not grown in the selected season or region "
        "(for example, Wheat is grown in Rabi winter rather than Kharif monsoon). "
        "Try selecting more seasons, expanding the year range, or clicking 'Reset Filters' in the sidebar."
    ),
    "tour_steps": [
        {
            "title": "Step 1 of 4 — Choose Your Filters (Left Sidebar)",
            "body": (
                "Use the left sidebar to pick your Region (such as Nashik or Nagpur), Crops, "
                "Year Range, and Growing Season (Kharif, Rabi, or Zaid). Every chart updates automatically."
            ),
        },
        {
            "title": "Step 2 of 4 — Check the Big Picture (Overview Tab)",
            "body": (
                "Open the Overview tab to see four plain-language summary cards — Total Production, "
                "Average Yield, Average Rainfall, and Average Market Price — plus an interactive map of India."
            ),
        },
        {
            "title": "Step 3 of 4 — Explore Weather, Prices & Crop Comparisons",
            "body": (
                "Use Crop Analysis, Weather and Rainfall, and Market Prices to see how monsoon dips "
                "affect harvest output and which months usually deliver the highest market prices."
            ),
        },
        {
            "title": "Step 4 of 4 — Rank the Best Crops for Your Region (Crop Suitability Tab)",
            "body": (
                "Open Crop Suitability to score crops from 0 to 100 based on rainfall fit, temperature fit, "
                "yield reliability, and price growth — and adjust the sliders to match your priorities."
            ),
        },
    ],
    "kpi_meta": {
        "production": {
            "label": "Total Crop Production",
            "unit": "tonnes",
            "caption": "Total harvested weight across your selected regions, crops, and years.",
            "help": "Sum of harvested output in metric tonnes (1 tonne = 1,000 kg). Arrow compares the latest year against the prior year.",
        },
        "yield": {
            "label": "Average Crop Yield",
            "unit": "t/ha",
            "caption": "Average harvest earned from each single hectare of farmland.",
            "help": "Production divided by planted area (tonnes per hectare). Higher yield means more output from the same land.",
        },
        "rainfall": {
            "label": "Average Seasonal Rainfall",
            "unit": "mm",
            "caption": "Typical rainwater received during the selected growing periods.",
            "help": "Rainfall measured in millimetres (1 mm equals 1 litre of rain spread over 1 square metre of field).",
        },
        "price": {
            "label": "Average Market Price",
            "unit": "INR/quintal",
            "caption": "Typical wholesale mandi price paid per 100 kg of crop.",
            "help": "Average wholesale price in Indian Rupees per quintal (1 quintal = 100 kg).",
        },
    },
    "suitability_weights": {
        "rainfall_fit": {
            "label": "Rainfall Match",
            "default": 30,
            "help": "How important is it that the crop's water needs match this region's typical rainfall?",
            "guide": (
                "Raise this slider if your farm relies mostly on rain (rain-fed farming). "
                "Lower it if you have reliable canal or borewell irrigation. Default: 30%."
            ),
        },
        "temperature_fit": {
            "label": "Temperature Match",
            "default": 25,
            "help": "How important is it that local seasonal temperatures stay inside the crop's comfort zone?",
            "guide": (
                "Raise this slider in areas with intense heatwaves or cold snaps. "
                "Lower it slightly if you grow heat-tolerant varieties. Default: 25%."
            ),
        },
        "yield_stability": {
            "label": "Reliable Harvest (Yield Stability)",
            "default": 25,
            "help": "How much do you value steady, predictable harvests year after year over boom-and-bust crops?",
            "guide": (
                "Raise this slider if you prefer dependable income with lower risk of crop failure. "
                "Lower it if you can tolerate occasional lean years for higher upside. Default: 25%."
            ),
        },
        "price_trend": {
            "label": "Market Price Strength",
            "default": 20,
            "help": "How much weight should go to crops whose mandi prices have been rising steadily?",
            "guide": (
                "Raise this slider if maximizing rupee revenue per quintal is your main goal. "
                "Lower it when growing staple crops mainly for food security or contract buyers. Default: 20%."
            ),
        },
    },
}
