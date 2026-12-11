"""Unit tests for data cleaning, missing-value imputation, and outlier detection."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cleaning import (
    compute_missing_summary,
    detect_outliers,
    handle_outliers,
    impute_missing_values,
    standardize_columns,
)


def _make_sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "year": [2020, 2021, 2022, 2023, 2024, 2024],
            "region": [" Nashik ", "Nashik", "Nashik", "Nashik", "Nashik", "Nashik"],
            "crop": ["Soybean", "Soybean", "Soybean", "Soybean", "Soybean", "Soybean"],
            "season": ["Kharif", "Kharif", "Kharif", "Kharif", "Kharif", "Kharif"],
            "area_ha": [1000.0, 1100.0, 1050.0, 1020.0, 1080.0, 1040.0],
            "yield_t_ha": [1.5, 1.6, 1.55, 1.58, 1.62, 1.52],
            "production_tonnes": [1500.0, 1760.0, 1627.5, 1611.6, 1749.6, 1580.8],
            "rainfall_mm": [720.0, np.nan, 760.0, 740.0, 730.0, 2900.0],
            "temperature_c": [25.0, 25.5, 25.2, 25.8, 26.0, 25.4],
            "soil_ph": [7.2, 7.3, 14.5, 7.1, 7.2, 7.3],
            "price_inr_quintal": [4200.0, 4400.0, 4600.0, 4800.0, -50.0, 4900.0],
        }
    )


def test_standardize_columns_cleans_text_and_invalid_bounds() -> None:
    df = _make_sample_df()
    cleaned = standardize_columns(df)
    assert cleaned.loc[0, "region"] == "Nashik"
    assert pd.isna(cleaned.loc[2, "soil_ph"])  # 14.5 is physically invalid
    assert pd.isna(cleaned.loc[4, "price_inr_quintal"])  # negative price invalidated


def test_compute_missing_summary_reports_counts_and_guidance() -> None:
    df = standardize_columns(_make_sample_df())
    summary = compute_missing_summary(df, columns=["rainfall_mm", "temperature_c", "soil_ph"])
    rain_row = summary[summary["column"] == "rainfall_mm"].iloc[0]
    temp_row = summary[summary["column"] == "temperature_c"].iloc[0]

    assert rain_row["missing_count"] == 1
    assert rain_row["missing_pct"] == pytest.approx(16.67, abs=0.05)
    assert "Recommended" in rain_row["recommended_action"]
    assert temp_row["missing_count"] == 0
    assert temp_row["severity"] == "Complete"


@pytest.mark.parametrize("strategy", ["none", "mean", "median", "interpolate", "drop"])
def test_impute_missing_values_strategies(strategy: str) -> None:
    df = standardize_columns(_make_sample_df())
    out, report = impute_missing_values(df, strategy=strategy, columns=["rainfall_mm", "soil_ph"])
    if strategy == "none":
        assert report["missing_after"] == report["missing_before"]
    elif strategy == "drop":
        assert report["missing_after"] == 0
        assert report["rows_removed"] > 0
        assert len(out) < len(df)
    else:
        assert report["missing_after"] == 0
        assert report["cells_filled"] > 0
        assert len(out) == len(df)


def test_detect_and_handle_outliers_iqr_and_zscore() -> None:
    # Build a clean series with one unmistakable extreme spike
    df = pd.DataFrame(
        {
            "year": list(range(2015, 2025)),
            "region": ["Nashik"] * 10,
            "crop": ["Soybean"] * 10,
            "season": ["Kharif"] * 10,
            "rainfall_mm": [710.0, 725.0, 730.0, 718.0, 742.0, 728.0, 735.0, 720.0, 732.0, 3200.0],
        }
    )

    ann_iqr, sum_iqr = detect_outliers(df, column="rainfall_mm", method="iqr")
    assert sum_iqr["outlier_count"] == 1
    assert bool(ann_iqr.loc[9, "is_outlier"]) is True

    ann_z, sum_z = detect_outliers(df, column="rainfall_mm", method="zscore", z_threshold=2.5)
    assert sum_z["outlier_count"] == 1
    assert bool(ann_z.loc[9, "is_outlier"]) is True

    capped_df, cap_sum = handle_outliers(df, column="rainfall_mm", action="cap", method="iqr")
    assert len(capped_df) == len(df)
    assert capped_df["rainfall_mm"].max() < 1000.0
    assert cap_sum["rows_affected"] == 1

    removed_df, rem_sum = handle_outliers(df, column="rainfall_mm", action="remove", method="iqr")
    assert len(removed_df) == len(df) - 1
    assert rem_sum["rows_affected"] == 1
