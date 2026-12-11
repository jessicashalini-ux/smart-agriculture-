"""Data ingestion, live API connectors, Kaggle/OGD CSV loaders, and offline sample generator.

Supported free data sources:
1. Open Government Data (OGD) Platform India (data.gov.in) - optional free API key via `OGD_API_KEY`.
2. Open-Meteo Historical Archive API - no API key required.
3. NASA POWER Agroclimatology API - no API key required.
4. Kaggle Crop Production CSVs - placed in `data/raw/` or uploaded directly in the UI.
5. Deterministic offline sample data generator - guarantees full offline operation.
"""

from __future__ import annotations

import io
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import requests

from config import (
    API_CONFIG,
    CROP_PROFILES,
    RAW_DATA_DIR,
    REGIONS,
    SAMPLE_DATA_DIR,
    SEASON_MONTH_MAP,
    setup_logging,
)

logger = setup_logging(__name__)

try:
    import streamlit as st

    _cache_data = st.cache_data
except Exception:  # pragma: no cover - allows non-Streamlit CLI imports

    def _cache_data(*_args: Any, **_kwargs: Any):
        def _decorator(func):
            return func

        return _decorator


@dataclass
class SourceStatus:
    """Tracks the operational status and user-friendly message of a data source."""

    name: str
    mode: str  # "Live API", "Local CSV", "Uploaded CSV", "Sample Fallback"
    ok: bool
    message: str
    likely_cause: str = ""
    next_step: str = ""
    technical_detail: str = ""


@dataclass
class DataBundle:
    """Container holding all standardized dashboard DataFrames and provenance metadata."""

    crop_df: pd.DataFrame
    weather_monthly_df: pd.DataFrame
    market_monthly_df: pd.DataFrame
    is_sample_mode: bool
    last_updated: str
    source_statuses: list[SourceStatus] = field(default_factory=list)
    notices: list[dict[str, str]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers for Monthly Climate Curves & Crop Response
# ---------------------------------------------------------------------------
_SW_MONSOON_WEIGHTS = np.array(
    [0.012, 0.010, 0.012, 0.018, 0.032, 0.165, 0.275, 0.245, 0.155, 0.052, 0.014, 0.010],
    dtype=float,
)
_NE_MONSOON_WEIGHTS = np.array(
    [0.030, 0.015, 0.015, 0.030, 0.055, 0.055, 0.075, 0.095, 0.115, 0.215, 0.205, 0.095],
    dtype=float,
)
_TEMP_SEASONAL_OFFSET = np.array(
    [-5.8, -3.5, 0.8, 4.6, 6.4, 3.4, 0.6, 0.1, 0.4, 0.2, -2.6, -4.6],
    dtype=float,
)
_SOLAR_SEASONAL_OFFSET = np.array(
    [-1.8, 0.5, 2.8, 4.1, 4.3, 0.2, -3.4, -3.1, -1.2, 0.4, -0.8, -2.0],
    dtype=float,
)


def _bell_fit(value: float, opt_low: float, opt_high: float, tol_low: float, tol_high: float) -> float:
    """Compute a smooth 0.35-1.10 agronomic response factor for rainfall or temperature."""
    if opt_low <= value <= opt_high:
        return 1.04
    if value < opt_low:
        span = max(opt_low - tol_low, 1.0)
        frac = max(0.0, 1.0 - (opt_low - value) / span)
        return 0.42 + 0.62 * frac
    span = max(tol_high - opt_high, 1.0)
    frac = max(0.0, 1.0 - (value - opt_high) / span)
    return 0.45 + 0.59 * frac


# ---------------------------------------------------------------------------
# Offline Deterministic Sample Data Generator
# ---------------------------------------------------------------------------
def generate_sample_data(
    start_year: int = 2015,
    end_year: int = 2024,
    seed: int = 42,
    inject_quality_issues: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate realistic, multi-year Indian agricultural, weather, and market datasets.

    The generator creates scientifically plausible relationships between rainfall,
    temperature, soil nutrients, seasonal harvest windows, and crop yield/prices so all
    analytics modules (correlations, PCA, time-series decomposition, suitability) produce
    meaningful, verifiable insights completely offline.

    Args:
        start_year: First calendar year to simulate (inclusive).
        end_year: Last calendar year to simulate (inclusive).
        seed: Random seed for reproducible output.
        inject_quality_issues: When True, introduces ~2.5% missing values and ~1.5%
            realistic outliers so the Data Quality module can demonstrate detection and
            remediation workflows.

    Returns:
        Tuple of `(crop_df, weather_monthly_df, market_monthly_df)`.
    """
    rng = np.random.default_rng(seed)
    years = list(range(start_year, end_year + 1))

    # Realistic macro monsoon index per year (1.0 = normal, <0.88 = drought year, >1.1 = wet)
    year_rain_factors: dict[int, float] = {
        2015: 0.87,
        2016: 1.02,
        2017: 0.96,
        2018: 0.90,
        2019: 1.10,
        2020: 1.09,
        2021: 0.99,
        2022: 1.08,
        2023: 0.94,
        2024: 0.97,
    }

    weather_rows: list[dict[str, Any]] = []
    for region_name, rinfo in REGIONS.items():
        base_rain = float(rinfo["annual_rainfall_mm"])
        base_temp = float(rinfo["mean_temp_c"])
        base_solar = float(rinfo["solar_rad_mj_m2"])
        base_moist = float(rinfo["soil_moisture_pct"])
        monthly_weights = (
            _NE_MONSOON_WEIGHTS if region_name == "Thanjavur" else _SW_MONSOON_WEIGHTS
        )
        # Coastal / southern districts have narrower winter-summer swings
        temp_amp = 0.55 if rinfo["lat"] < 17.0 else (1.15 if rinfo["lat"] > 27.0 else 0.85)

        for year in years:
            y_factor = year_rain_factors.get(year, float(rng.uniform(0.90, 1.12)))
            # Create a memorable regional drought story in Nagpur (Vidarbha) in 2024 (~18% below avg)
            if region_name == "Nagpur (Vidarbha)" and year == 2024:
                reg_rain_mult = 0.82
                reg_temp_bump = 0.9
            elif region_name == "Nashik" and year == 2023:
                reg_rain_mult = 0.88
                reg_temp_bump = 0.5
            else:
                reg_rain_mult = y_factor * float(rng.normal(1.0, 0.06))
                reg_temp_bump = (year - start_year) * 0.04 + float(rng.normal(0.0, 0.35))

            for month in range(1, 13):
                m_idx = month - 1
                rain_mm = max(
                    0.0,
                    base_rain
                    * monthly_weights[m_idx]
                    * reg_rain_mult
                    * float(rng.normal(1.0, 0.14)),
                )
                temp_c = (
                    base_temp
                    + _TEMP_SEASONAL_OFFSET[m_idx] * temp_amp
                    + reg_temp_bump
                    + float(rng.normal(0.0, 0.65))
                )
                diurnal = 5.5 if month in (6, 7, 8, 9) else 8.2
                temp_max_c = temp_c + diurnal / 2.0
                temp_min_c = temp_c - diurnal / 2.0
                solar = max(
                    9.5,
                    base_solar
                    + _SOLAR_SEASONAL_OFFSET[m_idx]
                    - 0.008 * min(rain_mm, 300.0)
                    + float(rng.normal(0.0, 0.55)),
                )
                moisture = float(
                    np.clip(
                        base_moist * 0.65
                        + 0.095 * min(rain_mm, 320.0)
                        - 0.45 * max(0.0, temp_c - 28.0)
                        + float(rng.normal(0.0, 2.0)),
                        10.0,
                        68.0,
                    )
                )
                weather_rows.append(
                    {
                        "date": pd.Timestamp(year=year, month=month, day=1),
                        "year": year,
                        "month": month,
                        "season": SEASON_MONTH_MAP[month],
                        "region": region_name,
                        "state": rinfo["state"],
                        "rainfall_mm": round(rain_mm, 1),
                        "temperature_c": round(temp_c, 2),
                        "temp_max_c": round(temp_max_c, 2),
                        "temp_min_c": round(temp_min_c, 2),
                        "solar_radiation_mj_m2": round(solar, 2),
                        "soil_moisture_pct": round(moisture, 1),
                        "data_source": "Sample Data",
                    }
                )

    weather_monthly_df = pd.DataFrame(weather_rows)

    # Pre-aggregate weather by (region, year, season) for crop-season linking
    seasonal_weather = (
        weather_monthly_df.groupby(["region", "year", "season"], as_index=False)
        .agg(
            rainfall_mm=("rainfall_mm", "sum"),
            temperature_c=("temperature_c", "mean"),
            solar_radiation_mj_m2=("solar_radiation_mj_m2", "mean"),
            soil_moisture_pct=("soil_moisture_pct", "mean"),
        )
    )
    annual_weather = (
        weather_monthly_df.groupby(["region", "year"], as_index=False)
        .agg(annual_rain_mm=("rainfall_mm", "sum"))
    )
    seasonal_weather = seasonal_weather.merge(annual_weather, on=["region", "year"], how="left")
    sw_lookup = {
        (row.region, int(row.year), row.season): row
        for row in seasonal_weather.itertuples(index=False)
    }

    # Generate monthly market prices with harvest-window dips & off-season peaks
    market_rows: list[dict[str, Any]] = []
    for region_name, rinfo in REGIONS.items():
        region_price_mult = float(rng.uniform(0.95, 1.07))
        for crop_name in rinfo["primary_crops"]:
            cprof = CROP_PROFILES[crop_name]
            base_price = float(cprof["base_price_inr_q"]) * region_price_mult
            annual_growth = float(cprof["price_annual_growth"])
            harvest_months: list[int] = list(cprof["harvest_months"])
            peak_anchor = (harvest_months[0] + 5) % 12 + 1

            for year in years:
                yr_idx = year - start_year
                year_shock = float(rng.normal(1.0, 0.035))
                # Drought years slightly tighten supply and lift prices
                if region_name == "Nagpur (Vidarbha)" and year == 2024:
                    year_shock *= 1.07
                for month in range(1, 13):
                    # Smooth seasonal wave: lowest at harvest_months, highest ~5-6 months later
                    phase = 2.0 * np.pi * ((month - peak_anchor) / 12.0)
                    seasonal_factor = 1.0 + 0.11 * np.cos(phase)
                    if month in harvest_months:
                        seasonal_factor -= 0.045
                    price = (
                        base_price
                        * ((1.0 + annual_growth) ** yr_idx)
                        * seasonal_factor
                        * year_shock
                        * float(rng.normal(1.0, 0.025))
                    )
                    arrival_mult = 2.1 if month in harvest_months else 0.72
                    arrivals = max(
                        40.0,
                        float(rng.uniform(350.0, 1250.0)) * arrival_mult,
                    )
                    market_rows.append(
                        {
                            "date": pd.Timestamp(year=year, month=month, day=1),
                            "year": year,
                            "month": month,
                            "season": SEASON_MONTH_MAP[month],
                            "region": region_name,
                            "state": rinfo["state"],
                            "crop": crop_name,
                            "price_inr_quintal": round(max(180.0, price), 1),
                            "arrival_tonnes": round(arrivals, 1),
                            "data_source": "Sample Data",
                        }
                    )

    market_monthly_df = pd.DataFrame(market_rows)

    # Precompute seasonal average prices
    seasonal_prices = (
        market_monthly_df.groupby(["region", "crop", "year", "season"], as_index=False)[
            "price_inr_quintal"
        ].mean()
    )
    sp_lookup = {
        (row.region, row.crop, int(row.year), row.season): float(row.price_inr_quintal)
        for row in seasonal_prices.itertuples(index=False)
    }

    # Generate seasonal crop production records
    crop_rows: list[dict[str, Any]] = []
    for region_name, rinfo in REGIONS.items():
        soil_n_base = float(rinfo["soil_nitrogen_kg_ha"])
        soil_p_base = float(rinfo["soil_phosphorus_kg_ha"])
        soil_k_base = float(rinfo["soil_potassium_kg_ha"])
        soil_ph_base = float(rinfo["soil_ph"])
        soil_oc_base = float(rinfo["soil_organic_carbon_pct"])

        for crop_name in rinfo["primary_crops"]:
            cprof = CROP_PROFILES[crop_name]
            base_area = float(rng.uniform(18_000.0, 95_000.0))
            for season in cprof["seasons"]:
                # Avoid unrealistic extra seasons if not a multi-season delta/plain
                if len(cprof["seasons"]) > 1 and season == "Zaid" and region_name not in (
                    "Pune",
                    "Nashik",
                    "Mysuru",
                    "Ludhiana",
                    "Thanjavur",
                ):
                    continue

                for year in years:
                    w = sw_lookup.get((region_name, year, season))
                    if w is None:
                        continue

                    # For Rabi/Zaid crops, post-monsoon moisture carries over from annual rain
                    eff_rain = float(w.rainfall_mm)
                    if season == "Rabi":
                        eff_rain = max(eff_rain, 0.36 * float(w.annual_rain_mm))
                    elif season == "Zaid":
                        eff_rain = max(eff_rain, 0.28 * float(w.annual_rain_mm))

                    rain_fit = _bell_fit(
                        eff_rain,
                        cprof["opt_rainfall_mm"][0],
                        cprof["opt_rainfall_mm"][1],
                        cprof["tol_rainfall_mm"][0],
                        cprof["tol_rainfall_mm"][1],
                    )
                    temp_fit = _bell_fit(
                        float(w.temperature_c),
                        cprof["opt_temp_c"][0],
                        cprof["opt_temp_c"][1],
                        cprof["tol_temp_c"][0],
                        cprof["tol_temp_c"][1],
                    )
                    # Soil fertility bonus
                    soil_n = max(120.0, soil_n_base + float(rng.normal(0.0, 12.0)))
                    soil_p = max(10.0, soil_p_base + float(rng.normal(0.0, 2.5)))
                    soil_k = max(150.0, soil_k_base + float(rng.normal(0.0, 18.0)))
                    soil_ph = round(float(np.clip(soil_ph_base + rng.normal(0.0, 0.14), 5.4, 8.6)), 2)
                    soil_oc = round(float(np.clip(soil_oc_base + rng.normal(0.0, 0.04), 0.25, 1.2)), 2)
                    fertility_mult = 0.88 + 0.22 * min(soil_n / 300.0, 1.15)
                    tech_trend = 1.0 + 0.011 * (year - start_year)

                    # Specific realistic calibration for Nagpur (Vidarbha) 2024 wheat dip
                    story_mult = 1.0
                    if region_name == "Nagpur (Vidarbha)" and year == 2024 and crop_name == "Wheat":
                        story_mult = 0.94

                    yield_val = (
                        float(cprof["base_yield_t_ha"])
                        * rain_fit
                        * temp_fit
                        * fertility_mult
                        * tech_trend
                        * story_mult
                        * float(rng.normal(1.0, 0.055))
                    )
                    yield_val = max(0.35, round(yield_val, 3))
                    area_ha = round(
                        max(2500.0, base_area * float(rng.normal(1.0, 0.08)) * (1.0 + 0.005 * (year - start_year))),
                        1,
                    )
                    production_tonnes = round(area_ha * yield_val, 1)
                    price_val = sp_lookup.get(
                        (region_name, crop_name, year, season),
                        float(cprof["base_price_inr_q"]),
                    )

                    crop_rows.append(
                        {
                            "year": year,
                            "region": region_name,
                            "state": rinfo["state"],
                            "lat": float(rinfo["lat"]),
                            "lon": float(rinfo["lon"]),
                            "crop": crop_name,
                            "season": season,
                            "area_ha": area_ha,
                            "production_tonnes": production_tonnes,
                            "yield_t_ha": yield_val,
                            "rainfall_mm": round(float(w.rainfall_mm), 1),
                            "temperature_c": round(float(w.temperature_c), 2),
                            "solar_radiation_mj_m2": round(float(w.solar_radiation_mj_m2), 2),
                            "soil_moisture_pct": round(float(w.soil_moisture_pct), 1),
                            "soil_type": rinfo["soil_type"],
                            "soil_ph": soil_ph,
                            "soil_nitrogen_kg_ha": round(soil_n, 1),
                            "soil_phosphorus_kg_ha": round(soil_p, 1),
                            "soil_potassium_kg_ha": round(soil_k, 1),
                            "soil_organic_carbon_pct": soil_oc,
                            "price_inr_quintal": round(price_val, 1),
                            "data_source": "Sample Data",
                        }
                    )

    crop_df = pd.DataFrame(crop_rows)

    if inject_quality_issues and len(crop_df) > 20:
        # Inject modest, realistic missingness (~2.5%) in sensor/survey fields
        nullable_cols = [
            "soil_moisture_pct",
            "solar_radiation_mj_m2",
            "soil_nitrogen_kg_ha",
            "rainfall_mm",
            "price_inr_quintal",
        ]
        for col in nullable_cols:
            mask = rng.random(len(crop_df)) < 0.028
            # Preserve 2024 Nagpur records intact for clear example insights
            protect = (crop_df["region"] == "Nagpur (Vidarbha)") & (crop_df["year"] == 2024)
            crop_df.loc[mask & ~protect, col] = np.nan

        # Inject a handful of genuine extreme weather / price anomalies (~1.5%)
        n_outliers = max(4, int(len(crop_df) * 0.015))
        candidate_idx = crop_df.index[
            ~((crop_df["region"] == "Nagpur (Vidarbha)") & (crop_df["year"] == 2024))
        ].to_numpy()
        outlier_indices = rng.choice(candidate_idx, size=min(n_outliers, len(candidate_idx)), replace=False)
        for i, idx in enumerate(outlier_indices):
            if i % 3 == 0 and pd.notna(crop_df.loc[idx, "rainfall_mm"]):
                crop_df.loc[idx, "rainfall_mm"] = round(float(crop_df.loc[idx, "rainfall_mm"]) * 2.45 + 320.0, 1)
            elif i % 3 == 1 and pd.notna(crop_df.loc[idx, "price_inr_quintal"]):
                crop_df.loc[idx, "price_inr_quintal"] = round(
                    float(crop_df.loc[idx, "price_inr_quintal"]) * 1.95, 1
                )
            else:
                crop_df.loc[idx, "yield_t_ha"] = round(float(crop_df.loc[idx, "yield_t_ha"]) * 1.85, 3)
                crop_df.loc[idx, "production_tonnes"] = round(
                    float(crop_df.loc[idx, "area_ha"]) * float(crop_df.loc[idx, "yield_t_ha"]), 1
                )

    logger.info(
        "Generated sample dataset: %d crop rows, %d weather rows, %d market rows",
        len(crop_df),
        len(weather_monthly_df),
        len(market_monthly_df),
    )
    return crop_df, weather_monthly_df, market_monthly_df


# ---------------------------------------------------------------------------
# Live API Connectors (Open-Meteo, NASA POWER, OGD Platform India)
# ---------------------------------------------------------------------------
def fetch_open_meteo_weather(
    region_name: str,
    start_year: int = 2020,
    end_year: int = 2024,
) -> tuple[pd.DataFrame | None, SourceStatus]:
    """Fetch historical daily rainfall and temperature from Open-Meteo (free, no key).

    Args:
        region_name: Region key defined in `config.REGIONS`.
        start_year: First year to request.
        end_year: Final year to request.

    Returns:
        Tuple of `(monthly_dataframe_or_none, SourceStatus)`.
    """
    rinfo = REGIONS.get(region_name)
    if not rinfo:
        return None, SourceStatus(
            name="Open-Meteo Weather API",
            mode="Sample Fallback",
            ok=False,
            message=f"No coordinates configured for {region_name}.",
            likely_cause="Region is not in the built-in location directory.",
            next_step="Choose one of the built-in regions or add coordinates in config.py.",
        )

    params = {
        "latitude": rinfo["lat"],
        "longitude": rinfo["lon"],
        "start_date": f"{start_year}-01-01",
        "end_date": f"{end_year}-12-31",
        "daily": "precipitation_sum,temperature_2m_mean,temperature_2m_max,temperature_2m_min",
        "timezone": "Asia/Kolkata",
    }
    try:
        resp = requests.get(
            API_CONFIG["open_meteo"]["archive_url"],
            params=params,
            timeout=API_CONFIG["timeout_seconds"],
        )
        resp.raise_for_status()
        payload = resp.json()
        daily = payload.get("daily", {})
        if not daily or "time" not in daily:
            raise ValueError("Response did not include daily weather series.")

        df_daily = pd.DataFrame(
            {
                "date": pd.to_datetime(daily["time"]),
                "rainfall_mm": pd.to_numeric(daily.get("precipitation_sum"), errors="coerce"),
                "temperature_c": pd.to_numeric(daily.get("temperature_2m_mean"), errors="coerce"),
                "temp_max_c": pd.to_numeric(daily.get("temperature_2m_max"), errors="coerce"),
                "temp_min_c": pd.to_numeric(daily.get("temperature_2m_min"), errors="coerce"),
            }
        )
        df_daily["year"] = df_daily["date"].dt.year
        df_daily["month"] = df_daily["date"].dt.month
        monthly = (
            df_daily.groupby(["year", "month"], as_index=False)
            .agg(
                rainfall_mm=("rainfall_mm", "sum"),
                temperature_c=("temperature_c", "mean"),
                temp_max_c=("temp_max_c", "mean"),
                temp_min_c=("temp_min_c", "mean"),
            )
        )
        monthly["date"] = pd.to_datetime(
            dict(year=monthly["year"], month=monthly["month"], day=1)
        )
        monthly["season"] = monthly["month"].map(SEASON_MONTH_MAP)
        monthly["region"] = region_name
        monthly["state"] = rinfo["state"]
        monthly["data_source"] = "Open-Meteo API"
        logger.info("Fetched %d monthly Open-Meteo rows for %s", len(monthly), region_name)
        return monthly, SourceStatus(
            name="Open-Meteo Weather API",
            mode="Live API",
            ok=True,
            message=f"Loaded live rainfall & temperature history for {region_name}.",
        )
    except Exception as exc:
        logger.warning("Open-Meteo fetch failed for %s: %s", region_name, exc)
        return None, SourceStatus(
            name="Open-Meteo Weather API",
            mode="Sample Fallback",
            ok=False,
            message="Could not reach Open-Meteo weather service; using built-in sample weather.",
            likely_cause="No internet connection, firewall restriction, or temporary API timeout.",
            next_step="Continue exploring with sample weather data, or click Refresh when online.",
            technical_detail=f"{type(exc).__name__}: {exc}",
        )


def fetch_nasa_power_agro(
    region_name: str,
    start_year: int = 2020,
    end_year: int = 2024,
) -> tuple[pd.DataFrame | None, SourceStatus]:
    """Fetch solar radiation, soil moisture, temperature, and precipitation from NASA POWER.

    Args:
        region_name: Region key defined in `config.REGIONS`.
        start_year: First year to request.
        end_year: Last year to request.

    Returns:
        Tuple of `(monthly_dataframe_or_none, SourceStatus)`.
    """
    rinfo = REGIONS.get(region_name)
    if not rinfo:
        return None, SourceStatus(
            name="NASA POWER Agro API",
            mode="Sample Fallback",
            ok=False,
            message=f"No coordinates configured for {region_name}.",
        )

    params = {
        "parameters": API_CONFIG["nasa_power"]["parameters"],
        "community": API_CONFIG["nasa_power"]["community"],
        "longitude": rinfo["lon"],
        "latitude": rinfo["lat"],
        "start": f"{start_year}0101",
        "end": f"{end_year}1231",
        "format": "JSON",
    }
    try:
        resp = requests.get(
            API_CONFIG["nasa_power"]["daily_point_url"],
            params=params,
            timeout=API_CONFIG["timeout_seconds"],
        )
        resp.raise_for_status()
        payload = resp.json()
        param_data = payload.get("properties", {}).get("parameter", {})
        if not param_data:
            raise ValueError("NASA POWER response contained no parameter dictionary.")

        df_daily = pd.DataFrame(param_data)
        df_daily.index = pd.to_datetime(df_daily.index, format="%Y%m%d", errors="coerce")
        df_daily = df_daily[df_daily.index.notna()].copy()
        df_daily = df_daily.replace(-999.0, np.nan)
        df_daily["year"] = df_daily.index.year
        df_daily["month"] = df_daily.index.month

        rename_map = {
            "ALLSKY_SFC_SW_DWN": "solar_radiation_mj_m2",
            "T2M": "temperature_c",
            "PRECTOTCORR": "rainfall_mm",
            "GWETROOT": "soil_moisture_pct",
        }
        df_daily = df_daily.rename(columns=rename_map)
        if "soil_moisture_pct" in df_daily.columns:
            # NASA GWETROOT is 0-1 wetness fraction -> convert to 0-100%
            df_daily["soil_moisture_pct"] = pd.to_numeric(
                df_daily["soil_moisture_pct"], errors="coerce"
            ) * 100.0

        agg_spec: dict[str, str] = {}
        if "solar_radiation_mj_m2" in df_daily.columns:
            agg_spec["solar_radiation_mj_m2"] = "mean"
        if "soil_moisture_pct" in df_daily.columns:
            agg_spec["soil_moisture_pct"] = "mean"
        if "rainfall_mm" in df_daily.columns:
            agg_spec["rainfall_mm"] = "sum"
        if "temperature_c" in df_daily.columns:
            agg_spec["temperature_c"] = "mean"

        monthly = df_daily.groupby(["year", "month"], as_index=False).agg(agg_spec)
        monthly["date"] = pd.to_datetime(
            dict(year=monthly["year"], month=monthly["month"], day=1)
        )
        monthly["region"] = region_name
        monthly["data_source"] = "NASA POWER API"
        logger.info("Fetched %d monthly NASA POWER rows for %s", len(monthly), region_name)
        return monthly, SourceStatus(
            name="NASA POWER Agro API",
            mode="Live API",
            ok=True,
            message=f"Loaded live solar radiation & root-zone soil moisture for {region_name}.",
        )
    except Exception as exc:
        logger.warning("NASA POWER fetch failed for %s: %s", region_name, exc)
        return None, SourceStatus(
            name="NASA POWER Agro API",
            mode="Sample Fallback",
            ok=False,
            message="Could not reach NASA POWER service; using built-in solar & soil moisture data.",
            likely_cause="Offline environment or NASA POWER server busy.",
            next_step="You can keep analyzing with the sample data and retry later when connected.",
            technical_detail=f"{type(exc).__name__}: {exc}",
        )


def fetch_ogd_market_prices(
    api_key: str | None = None,
    local_csv_path: Path | None = None,
    limit: int = 500,
) -> tuple[pd.DataFrame | None, SourceStatus]:
    """Load agricultural mandi market prices from OGD Platform India API or local CSV.

    Priority order:
    1. Live OGD API (`data.gov.in`) if `OGD_API_KEY` is configured.
    2. Local fallback CSV at `data/raw/ogd_market_prices.csv`.
    3. Graceful fallback signal so caller uses sample market data.

    Args:
        api_key: Optional explicit API key; defaults to `os.getenv("OGD_API_KEY")`.
        local_csv_path: Optional explicit CSV path; defaults to `data/raw/ogd_market_prices.csv`.
        limit: Maximum records requested from the OGD API.

    Returns:
        Tuple of `(standardized_market_df_or_none, SourceStatus)`.
    """
    resolved_key = (api_key or os.getenv(API_CONFIG["ogd"]["env_var"], "")).strip()
    csv_fallback = local_csv_path or (RAW_DATA_DIR / "ogd_market_prices.csv")

    if resolved_key:
        resource_id = API_CONFIG["ogd"]["market_resource_id"]
        url = f"{API_CONFIG['ogd']['base_url']}/{resource_id}"
        params = {"api-key": resolved_key, "format": "json", "limit": limit}
        try:
            resp = requests.get(url, params=params, timeout=API_CONFIG["timeout_seconds"])
            resp.raise_for_status()
            records = resp.json().get("records", [])
            if records:
                raw_df = pd.DataFrame(records)
                std_df = _standardize_ogd_market_df(raw_df, source_label="OGD Platform India API")
                if not std_df.empty:
                    logger.info("Loaded %d OGD market records from live API", len(std_df))
                    return std_df, SourceStatus(
                        name="OGD Platform India",
                        mode="Live API",
                        ok=True,
                        message=f"Loaded {len(std_df):,} live mandi price records from data.gov.in.",
                    )
        except Exception as exc:
            logger.warning("OGD API fetch failed, attempting local CSV fallback: %s", exc)
            api_error_detail = f"{type(exc).__name__}: {exc}"
    else:
        api_error_detail = "OGD_API_KEY environment variable is not set."

    if csv_fallback.exists():
        try:
            raw_df = pd.read_csv(csv_fallback)
            std_df = _standardize_ogd_market_df(raw_df, source_label="OGD Local CSV")
            if not std_df.empty:
                logger.info("Loaded %d OGD market records from %s", len(std_df), csv_fallback)
                return std_df, SourceStatus(
                    name="OGD Platform India",
                    mode="Local CSV",
                    ok=True,
                    message=f"Loaded {len(std_df):,} market price records from local file `{csv_fallback.name}`.",
                )
        except Exception as exc:
            logger.warning("Local OGD CSV read failed: %s", exc)
            api_error_detail = f"{api_error_detail} | CSV error: {exc}"

    return None, SourceStatus(
        name="OGD Platform India",
        mode="Sample Fallback",
        ok=False,
        message="Using built-in sample mandi prices (no OGD API key or local CSV found).",
        likely_cause="OGD_API_KEY is not configured in `.env`, or the API could not be reached.",
        next_step=(
            "Get a free key at data.gov.in and add `OGD_API_KEY=...` to `.env`, "
            "or place a downloaded CSV at `data/raw/ogd_market_prices.csv`."
        ),
        technical_detail=api_error_detail,
    )


def _standardize_ogd_market_df(df: pd.DataFrame, source_label: str) -> pd.DataFrame:
    """Map raw OGD Agmarknet columns to standardized market schema."""
    col_map: dict[str, str] = {}
    lower_cols = {c.lower().strip(): c for c in df.columns}

    def _pick(*candidates: str) -> str | None:
        for cand in candidates:
            if cand in lower_cols:
                return lower_cols[cand]
        return None

    date_col = _pick("arrival_date", "date", "price_date", "reported_date")
    state_col = _pick("state", "state_name")
    district_col = _pick("district", "district_name", "region", "market")
    crop_col = _pick("commodity", "crop", "crop_name")
    price_col = _pick("modal_price", "price_inr_quintal", "price", "avg_price")

    if not (crop_col and price_col):
        return pd.DataFrame()

    out = pd.DataFrame()
    out["date"] = (
        pd.to_datetime(df[date_col], dayfirst=True, errors="coerce")
        if date_col
        else pd.Timestamp.today().normalize()
    )
    out["date"] = out["date"].fillna(pd.Timestamp.today().normalize())
    out["year"] = out["date"].dt.year.astype(int)
    out["month"] = out["date"].dt.month.astype(int)
    out["season"] = out["month"].map(SEASON_MONTH_MAP)
    out["state"] = df[state_col].astype(str).str.strip() if state_col else "Unknown"
    out["region"] = df[district_col].astype(str).str.strip() if district_col else out["state"]
    out["crop"] = df[crop_col].astype(str).str.strip().str.title()
    out["price_inr_quintal"] = pd.to_numeric(df[price_col], errors="coerce")
    out["arrival_tonnes"] = 500.0
    out["data_source"] = source_label
    out = out.dropna(subset=["price_inr_quintal"])
    return out


# ---------------------------------------------------------------------------
# Kaggle Crop Production CSV Loader
# ---------------------------------------------------------------------------
def load_kaggle_crop_csv(
    source: Path | bytes | None = None,
) -> tuple[pd.DataFrame | None, SourceStatus]:
    """Load and standardize a Kaggle crop production/yield CSV file.

    Accepts either a file path (defaulting to `data/raw/kaggle_crop_production.csv`)
    or raw CSV bytes uploaded via the Streamlit interface.

    Args:
        source: Path to a local CSV file, raw CSV bytes, or None to check `data/raw/`.

    Returns:
        Tuple of `(standardized_crop_df_or_none, SourceStatus)`.
    """
    raw_df: pd.DataFrame | None = None
    mode_label = "Local CSV"
    source_desc = "data/raw/kaggle_crop_production.csv"

    try:
        if isinstance(source, bytes):
            raw_df = pd.read_csv(io.BytesIO(source))
            mode_label = "Uploaded CSV"
            source_desc = "Uploaded CSV file"
        else:
            path = source if isinstance(source, Path) else (RAW_DATA_DIR / "kaggle_crop_production.csv")
            if not path.exists():
                # Check for any CSV placed in data/raw that looks like crop production
                csv_candidates = [
                    p
                    for p in RAW_DATA_DIR.glob("*.csv")
                    if "ogd" not in p.name.lower()
                ]
                if csv_candidates:
                    path = csv_candidates[0]
                else:
                    return None, SourceStatus(
                        name="Kaggle Crop Production CSV",
                        mode="Sample Fallback",
                        ok=False,
                        message="No Kaggle CSV found in `data/raw/`; using built-in 10-year crop dataset.",
                        likely_cause="You haven't downloaded a Kaggle crop CSV yet (this is completely optional).",
                        next_step=(
                            "Place a Kaggle crop CSV in `data/raw/kaggle_crop_production.csv` "
                            "or upload one in the 'Data and Export' tab."
                        ),
                    )
            raw_df = pd.read_csv(path)
            source_desc = path.name
    except Exception as exc:
        logger.warning("Failed to read Kaggle CSV: %s", exc)
        return None, SourceStatus(
            name="Kaggle Crop Production CSV",
            mode="Sample Fallback",
            ok=False,
            message="Could not read the Kaggle CSV file; falling back to built-in sample data.",
            likely_cause="The CSV may be corrupted, empty, or use an unsupported file encoding.",
            next_step="Verify the file opens in Excel/Notepad as UTF-8 CSV and has Crop, Year, Area, and Production columns.",
            technical_detail=f"{type(exc).__name__}: {exc}",
        )

    std = _standardize_kaggle_crop_df(raw_df, source_label=f"Kaggle ({source_desc})")
    if std.empty:
        return None, SourceStatus(
            name="Kaggle Crop Production CSV",
            mode="Sample Fallback",
            ok=False,
            message="Uploaded CSV did not contain recognizable crop columns; using sample data instead.",
            likely_cause="Missing required columns such as Crop, Crop_Year/Year, Area, or Production.",
            next_step="See `docs/DATA_DICTIONARY.md` or `data/README.md` for supported Kaggle column names.",
            technical_detail=f"Found columns: {list(raw_df.columns)}",
        )

    logger.info("Loaded %d standardized Kaggle crop rows from %s", len(std), source_desc)
    return std, SourceStatus(
        name="Kaggle Crop Production CSV",
        mode=mode_label,
        ok=True,
        message=f"Loaded {len(std):,} crop production records from `{source_desc}`.",
    )


def _standardize_kaggle_crop_df(df: pd.DataFrame, source_label: str) -> pd.DataFrame:
    """Normalize common Kaggle Indian agriculture CSV schemas to dashboard columns."""
    lower_map = {c.lower().strip().replace(" ", "_"): c for c in df.columns}

    def _find(*names: str) -> str | None:
        for n in names:
            if n in lower_map:
                return lower_map[n]
        return None

    crop_col = _find("crop", "crop_name", "commodity")
    year_col = _find("crop_year", "year")
    area_col = _find("area", "area_ha", "area_(hectares)")
    prod_col = _find("production", "production_tonnes", "production_(tonnes)")
    yield_col = _find("yield", "yield_t_ha", "yield_(tonnes/hectare)")
    state_col = _find("state_name", "state")
    dist_col = _find("district_name", "district", "region")
    season_col = _find("season")
    rain_col = _find("annual_rainfall", "rainfall", "rainfall_mm")

    if not (crop_col and year_col and (prod_col or yield_col)):
        return pd.DataFrame()

    out = pd.DataFrame()
    out["year"] = pd.to_numeric(df[year_col], errors="coerce").astype("Int64")
    out["crop"] = df[crop_col].astype(str).str.strip().str.title()
    out["state"] = df[state_col].astype(str).str.strip().str.title() if state_col else "India"
    out["region"] = (
        df[dist_col].astype(str).str.strip().str.title() if dist_col else out["state"]
    )
    if season_col:
        raw_season = df[season_col].astype(str).str.strip().str.title()
        out["season"] = raw_season.replace(
            {
                "Whole Year": "Kharif",
                "Autumn": "Kharif",
                "Winter": "Rabi",
                "Summer": "Zaid",
            }
        )
    else:
        out["season"] = "Kharif"

    out["area_ha"] = pd.to_numeric(df[area_col], errors="coerce") if area_col else np.nan
    out["production_tonnes"] = pd.to_numeric(df[prod_col], errors="coerce") if prod_col else np.nan
    if yield_col:
        out["yield_t_ha"] = pd.to_numeric(df[yield_col], errors="coerce")
    else:
        out["yield_t_ha"] = np.where(
            out["area_ha"] > 0, out["production_tonnes"] / out["area_ha"], np.nan
        )

    if rain_col:
        out["rainfall_mm"] = pd.to_numeric(df[rain_col], errors="coerce")

    out["data_source"] = source_label
    out = out.dropna(subset=["year", "crop", "yield_t_ha"]).copy()
    out["year"] = out["year"].astype(int)

    # Enrich missing geographic/soil fields from REGIONS defaults where region matches
    out["lat"] = out["region"].map(lambda r: REGIONS.get(r, {}).get("lat", 20.5937))
    out["lon"] = out["region"].map(lambda r: REGIONS.get(r, {}).get("lon", 78.9629))
    out["soil_type"] = out["region"].map(lambda r: REGIONS.get(r, {}).get("soil_type", "Loam"))
    out["soil_ph"] = out["region"].map(lambda r: REGIONS.get(r, {}).get("soil_ph", 7.2))
    out["soil_nitrogen_kg_ha"] = out["region"].map(
        lambda r: REGIONS.get(r, {}).get("soil_nitrogen_kg_ha", 250.0)
    )
    out["soil_phosphorus_kg_ha"] = out["region"].map(
        lambda r: REGIONS.get(r, {}).get("soil_phosphorus_kg_ha", 25.0)
    )
    out["soil_potassium_kg_ha"] = out["region"].map(
        lambda r: REGIONS.get(r, {}).get("soil_potassium_kg_ha", 300.0)
    )
    out["soil_organic_carbon_pct"] = out["region"].map(
        lambda r: REGIONS.get(r, {}).get("soil_organic_carbon_pct", 0.60)
    )
    if "rainfall_mm" not in out.columns:
        out["rainfall_mm"] = out["region"].map(
            lambda r: REGIONS.get(r, {}).get("annual_rainfall_mm", 820.0) * 0.5
        )
    out["temperature_c"] = out["region"].map(
        lambda r: REGIONS.get(r, {}).get("mean_temp_c", 26.0)
    )
    out["solar_radiation_mj_m2"] = out["region"].map(
        lambda r: REGIONS.get(r, {}).get("solar_rad_mj_m2", 19.3)
    )
    out["soil_moisture_pct"] = out["region"].map(
        lambda r: REGIONS.get(r, {}).get("soil_moisture_pct", 33.0)
    )
    out["price_inr_quintal"] = out["crop"].map(
        lambda c: CROP_PROFILES.get(c, {}).get("base_price_inr_q", 2800.0)
    )
    return out


# ---------------------------------------------------------------------------
# Unified Cached Loader
# ---------------------------------------------------------------------------
@_cache_data(ttl=3600, show_spinner=False)
def load_dashboard_data(
    mode: str = "sample",
    uploaded_kaggle_bytes: bytes | None = None,
    live_regions: tuple[str, ...] = ("Nashik", "Nagpur (Vidarbha)"),
) -> DataBundle:
    """Load the full dashboard dataset bundle with Streamlit caching and graceful fallbacks.

    Args:
        mode: Either `"sample"` (guaranteed offline) or `"live"` (attempts live Open-Meteo,
            NASA POWER, OGD API/CSV, and Kaggle CSV, falling back seamlessly per source).
        uploaded_kaggle_bytes: Optional CSV bytes uploaded by the user in the UI.
        live_regions: Subset of key regions to query live weather APIs for (keeps load fast).

    Returns:
        A `DataBundle` containing standardized DataFrames and status reports.
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sample_crop, sample_weather, sample_market = generate_sample_data()

    # Persist lightweight sample snapshots for user inspection if writable
    try:
        SAMPLE_DATA_DIR.mkdir(parents=True, exist_ok=True)
        sample_crop_path = SAMPLE_DATA_DIR / "sample_crop_production.csv"
        if not sample_crop_path.exists():
            sample_crop.to_csv(sample_crop_path, index=False)
    except OSError:
        pass

    if mode == "sample" and uploaded_kaggle_bytes is None:
        statuses = [
            SourceStatus(
                name="Sample Agricultural Dataset",
                mode="Sample Fallback",
                ok=True,
                message="10-year realistic Indian crop, weather, soil & market dataset (2015-2024).",
            ),
            SourceStatus(
                name="Open-Meteo Weather API",
                mode="Sample Fallback",
                ok=True,
                message="Paused in Offline Sample Mode (switch mode in sidebar to fetch live).",
            ),
            SourceStatus(
                name="NASA POWER Agro API",
                mode="Sample Fallback",
                ok=True,
                message="Paused in Offline Sample Mode (switch mode in sidebar to fetch live).",
            ),
            SourceStatus(
                name="OGD Platform India",
                mode="Sample Fallback",
                ok=True,
                message="Paused in Offline Sample Mode (set OGD_API_KEY in .env for live prices).",
            ),
        ]
        return DataBundle(
            crop_df=sample_crop,
            weather_monthly_df=sample_weather,
            market_monthly_df=sample_market,
            is_sample_mode=True,
            last_updated=timestamp,
            source_statuses=statuses,
            notices=[],
        )

    # Hybrid / Live Mode: start with sample baseline and overlay live/local sources cleanly
    crop_df = sample_crop.copy()
    weather_df = sample_weather.copy()
    market_df = sample_market.copy()
    statuses: list[SourceStatus] = []
    notices: list[dict[str, str]] = []
    any_live_or_csv = False

    # 1. Kaggle CSV (uploaded or data/raw/)
    kaggle_df, kaggle_status = load_kaggle_crop_csv(uploaded_kaggle_bytes)
    statuses.append(kaggle_status)
    if kaggle_df is not None and not kaggle_df.empty:
        crop_df = kaggle_df
        any_live_or_csv = True
    elif mode == "live":
        notices.append(
            {
                "title": kaggle_status.name,
                "message": kaggle_status.message,
                "likely_cause": kaggle_status.likely_cause,
                "next_step": kaggle_status.next_step,
                "technical_detail": kaggle_status.technical_detail,
            }
        )

    # 2. Open-Meteo Weather API
    if mode == "live":
        om_frames: list[pd.DataFrame] = []
        om_last_status: SourceStatus | None = None
        for reg in live_regions:
            df_om, st_om = fetch_open_meteo_weather(reg, start_year=2020, end_year=2024)
            om_last_status = st_om
            if df_om is not None and not df_om.empty:
                om_frames.append(df_om)
        if om_frames:
            om_all = pd.concat(om_frames, ignore_index=True)
            # Merge live Open-Meteo rainfall & temperature over matching (region, year, month)
            key_cols = ["region", "year", "month"]
            weather_df = weather_df.merge(
                om_all[key_cols + ["rainfall_mm", "temperature_c", "temp_max_c", "temp_min_c", "data_source"]],
                on=key_cols,
                how="left",
                suffixes=("", "_live"),
            )
            for c in ("rainfall_mm", "temperature_c", "temp_max_c", "temp_min_c", "data_source"):
                live_col = f"{c}_live"
                weather_df[c] = weather_df[live_col].combine_first(weather_df[c])
                weather_df = weather_df.drop(columns=[live_col])
            any_live_or_csv = True
            statuses.append(
                SourceStatus(
                    name="Open-Meteo Weather API",
                    mode="Live API",
                    ok=True,
                    message=f"Updated rainfall & temperature for {', '.join(live_regions)} (2020-2024).",
                )
            )
        elif om_last_status is not None:
            statuses.append(om_last_status)
            notices.append(
                {
                    "title": om_last_status.name,
                    "message": om_last_status.message,
                    "likely_cause": om_last_status.likely_cause,
                    "next_step": om_last_status.next_step,
                    "technical_detail": om_last_status.technical_detail,
                }
            )

        # 3. NASA POWER Agro API
        nasa_frames: list[pd.DataFrame] = []
        nasa_last_status: SourceStatus | None = None
        for reg in live_regions[:1]:
            df_np, st_np = fetch_nasa_power_agro(reg, start_year=2020, end_year=2024)
            nasa_last_status = st_np
            if df_np is not None and not df_np.empty:
                nasa_frames.append(df_np)
        if nasa_frames:
            np_all = pd.concat(nasa_frames, ignore_index=True)
            key_cols = ["region", "year", "month"]
            merge_cols = [c for c in ("solar_radiation_mj_m2", "soil_moisture_pct") if c in np_all.columns]
            if merge_cols:
                weather_df = weather_df.merge(
                    np_all[key_cols + merge_cols],
                    on=key_cols,
                    how="left",
                    suffixes=("", "_nasa"),
                )
                for c in merge_cols:
                    weather_df[c] = weather_df[f"{c}_nasa"].combine_first(weather_df[c])
                    weather_df = weather_df.drop(columns=[f"{c}_nasa"])
            any_live_or_csv = True
            statuses.append(
                SourceStatus(
                    name="NASA POWER Agro API",
                    mode="Live API",
                    ok=True,
                    message=f"Updated solar radiation & soil moisture for {live_regions[0]} (2020-2024).",
                )
            )
        elif nasa_last_status is not None:
            statuses.append(nasa_last_status)
            notices.append(
                {
                    "title": nasa_last_status.name,
                    "message": nasa_last_status.message,
                    "likely_cause": nasa_last_status.likely_cause,
                    "next_step": nasa_last_status.next_step,
                    "technical_detail": nasa_last_status.technical_detail,
                }
            )

        # 4. OGD Platform India Market Prices
        ogd_df, ogd_status = fetch_ogd_market_prices()
        statuses.append(ogd_status)
        if ogd_df is not None and not ogd_df.empty:
            market_df = pd.concat([market_df, ogd_df], ignore_index=True)
            any_live_or_csv = True
        else:
            notices.append(
                {
                    "title": ogd_status.name,
                    "message": ogd_status.message,
                    "likely_cause": ogd_status.likely_cause,
                    "next_step": ogd_status.next_step,
                    "technical_detail": ogd_status.technical_detail,
                }
            )

    return DataBundle(
        crop_df=crop_df,
        weather_monthly_df=weather_df,
        market_monthly_df=market_df,
        is_sample_mode=not any_live_or_csv,
        last_updated=timestamp,
        source_statuses=statuses,
        notices=notices,
    )
