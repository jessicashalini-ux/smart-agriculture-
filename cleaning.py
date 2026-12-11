"""Data cleaning, standardization, missing-value imputation, and outlier detection/handling.

All public functions return copies (never mutating caller DataFrames in place) and pair
statistical diagnostics with plain-language impact notes for non-technical users.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from config import COLUMN_LABELS, NUMERIC_ANALYSIS_COLUMNS, setup_logging

logger = setup_logging(__name__)

IMPUTATION_OPTIONS: dict[str, dict[str, str]] = {
    "none": {
        "label": "Keep missing values as-is",
        "description": (
            "Leaves blank entries untouched. Charts automatically skip missing points, "
            "which is honest but may shrink the sample size in multi-variable statistics."
        ),
    },
    "median": {
        "label": "Fill with middle value (Median — Recommended)",
        "description": (
            "Replaces blanks with the middle value of each column. This is safe against "
            "extreme spikes (like a sudden cyclone rainfall reading) and keeps all rows."
        ),
    },
    "mean": {
        "label": "Fill with average (Mean)",
        "description": (
            "Replaces blanks with the column average. Works best when values are evenly "
            "spread without extreme highs or lows."
        ),
    },
    "interpolate": {
        "label": "Estimate from neighbouring records (Linear Interpolation)",
        "description": (
            "Connects the value before and after a gap in chronological order. Ideal for "
            "weather or price series where adjacent years change gradually."
        ),
    },
    "drop": {
        "label": "Remove incomplete rows (Drop)",
        "description": (
            "Deletes any row that has a blank in the checked columns. Gives completely "
            "measured records, but removes useful data if many columns have small gaps."
        ),
    },
}

OUTLIER_ACTIONS: dict[str, dict[str, str]] = {
    "keep": {
        "label": "Keep all values (Flag only)",
        "description": (
            "Keeps extreme events such as droughts, bumper harvests, or price spikes in "
            "charts so real-world agricultural shocks stay visible."
        ),
    },
    "cap": {
        "label": "Limit extreme values to normal fence (Cap / Winsorize — Recommended)",
        "description": (
            "Pulls extreme values down (or up) to the boundary of normal variation without "
            "deleting the row. Prevents one freak reading from skewing averages."
        ),
    },
    "remove": {
        "label": "Remove unusual rows",
        "description": (
            "Excludes flagged rows from calculations. Best when you believe the extreme "
            "values are data-entry typos rather than genuine weather shocks."
        ),
    },
}


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce consistent numeric types, trimmed text, and physically valid units.

    Args:
        df: Input agricultural DataFrame.

    Returns:
        Cleaned copy of the DataFrame with standardized units and types.
    """
    out = df.copy()
    for text_col in ("region", "state", "crop", "season", "soil_type"):
        if text_col in out.columns:
            out[text_col] = out[text_col].astype(str).str.strip()

    non_negative_cols = (
        "area_ha",
        "production_tonnes",
        "yield_t_ha",
        "rainfall_mm",
        "solar_radiation_mj_m2",
        "soil_moisture_pct",
        "soil_nitrogen_kg_ha",
        "soil_phosphorus_kg_ha",
        "soil_potassium_kg_ha",
        "price_inr_quintal",
    )
    for col in non_negative_cols:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
            out.loc[out[col] < 0, col] = np.nan

    if "soil_ph" in out.columns:
        out["soil_ph"] = pd.to_numeric(out["soil_ph"], errors="coerce")
        out.loc[(out["soil_ph"] < 3.0) | (out["soil_ph"] > 11.0), "soil_ph"] = np.nan

    if "temperature_c" in out.columns:
        out["temperature_c"] = pd.to_numeric(out["temperature_c"], errors="coerce")
        out.loc[(out["temperature_c"] < -15.0) | (out["temperature_c"] > 55.0), "temperature_c"] = np.nan

    if "year" in out.columns:
        out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")

    return out


def compute_missing_summary(
    df: pd.DataFrame,
    columns: list[str] | None = None,
) -> pd.DataFrame:
    """Calculate missing-value counts, percentages, severity, and beginner guidance per column.

    Args:
        df: DataFrame to audit.
        columns: Optional subset of columns to inspect. Defaults to all columns present.

    Returns:
        DataFrame sorted by `missing_pct` descending with plain-language recommendations.
    """
    cols = [c for c in (columns or list(df.columns)) if c in df.columns]
    total_rows = max(len(df), 1)
    records: list[dict[str, Any]] = []

    for col in cols:
        miss_count = int(df[col].isna().sum())
        miss_pct = round((miss_count / total_rows) * 100.0, 2)
        if miss_pct == 0.0:
            severity = "Complete"
            impact = "No gaps detected. Results using this measurement are fully populated."
            action = "No action needed."
        elif miss_pct < 5.0:
            severity = "Low (<5%)"
            impact = (
                "A small number of missing entries is unlikely to change big-picture trends, "
                "though multi-variable tools (like correlation or PCA) skip incomplete rows."
            )
            action = "Recommended: Fill with middle value (Median) or Linear Interpolation."
        elif miss_pct < 20.0:
            severity = "Moderate (5-20%)"
            impact = (
                "Noticeable gaps could slightly shift regional averages if the missing values "
                "cluster in specific years or districts."
            )
            action = "Recommended: Use Interpolation or Median fill, and interpret affected years cautiously."
        else:
            severity = "High (>20%)"
            impact = (
                "Large portion of data is missing. Averages or rankings heavily relying on this "
                "field may be unreliable."
            )
            action = "Recommended: Check the original source file or rely on better-populated indicators."

        records.append(
            {
                "column": col,
                "friendly_name": COLUMN_LABELS.get(col, col.replace("_", " ").title()),
                "missing_count": miss_count,
                "missing_pct": miss_pct,
                "severity": severity,
                "impact_note": impact,
                "recommended_action": action,
            }
        )

    summary = pd.DataFrame(records)
    if not summary.empty:
        summary = summary.sort_values(
            by=["missing_pct", "friendly_name"], ascending=[False, True]
        ).reset_index(drop=True)
    return summary


def impute_missing_values(
    df: pd.DataFrame,
    strategy: str = "median",
    columns: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply the chosen missing-value handling strategy to numeric columns.

    Args:
        df: Input DataFrame.
        strategy: One of `"none"`, `"mean"`, `"median"`, `"interpolate"`, or `"drop"`.
        columns: Numeric columns to process. Defaults to `NUMERIC_ANALYSIS_COLUMNS` present.

    Returns:
        Tuple of `(cleaned_df, report_dict)` describing cells filled or rows removed.
    """
    valid_strategies = set(IMPUTATION_OPTIONS.keys())
    if strategy not in valid_strategies:
        raise ValueError(f"Unsupported imputation strategy '{strategy}'. Expected one of {valid_strategies}.")

    out = df.copy()
    target_cols = [
        c
        for c in (columns or NUMERIC_ANALYSIS_COLUMNS)
        if c in out.columns and pd.api.types.is_numeric_dtype(out[c])
    ]
    missing_before = int(out[target_cols].isna().sum().sum()) if target_cols else 0
    rows_before = len(out)

    if strategy == "none" or not target_cols or missing_before == 0:
        return out, {
            "strategy": strategy,
            "missing_before": missing_before,
            "missing_after": missing_before,
            "cells_filled": 0,
            "rows_removed": 0,
        }

    if strategy == "drop":
        out = out.dropna(subset=target_cols).reset_index(drop=True)
    elif strategy == "mean":
        for col in target_cols:
            if out[col].isna().any():
                fill_val = out[col].mean()
                if pd.notna(fill_val):
                    out[col] = out[col].fillna(round(float(fill_val), 3))
    elif strategy == "median":
        for col in target_cols:
            if out[col].isna().any():
                fill_val = out[col].median()
                if pd.notna(fill_val):
                    out[col] = out[col].fillna(round(float(fill_val), 3))
    elif strategy == "interpolate":
        sort_cols = [c for c in ("region", "crop", "year", "month") if c in out.columns]
        if sort_cols:
            out = out.sort_values(sort_cols).reset_index(drop=True)
        for col in target_cols:
            if out[col].isna().any():
                out[col] = out[col].interpolate(method="linear", limit_direction="both")
                # Fallback to median if an entire series was NaN
                if out[col].isna().any() and out[col].notna().any():
                    out[col] = out[col].fillna(out[col].median())

    missing_after = int(out[target_cols].isna().sum().sum())
    rows_removed = rows_before - len(out)
    cells_filled = max(0, missing_before - missing_after) if strategy != "drop" else 0
    logger.info(
        "Imputation '%s': missing_before=%d, missing_after=%d, rows_removed=%d",
        strategy,
        missing_before,
        missing_after,
        rows_removed,
    )
    return out, {
        "strategy": strategy,
        "missing_before": missing_before,
        "missing_after": missing_after,
        "cells_filled": cells_filled,
        "rows_removed": rows_removed,
    }


def detect_outliers(
    df: pd.DataFrame,
    column: str,
    method: str = "iqr",
    iqr_multiplier: float = 1.5,
    z_threshold: float = 3.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Detect unusual values in a numeric column using IQR, Z-score, or both methods.

    Args:
        df: Input DataFrame.
        column: Name of the numeric column to evaluate.
        method: Detection method — `"iqr"`, `"zscore"`, or `"both"`.
        iqr_multiplier: Fence multiplier for IQR rule (standard is 1.5).
        z_threshold: Absolute Z-score threshold (standard is 3.0).

    Returns:
        Tuple of `(annotated_df, summary_dict)`. `annotated_df` adds `is_outlier`,
        `outlier_iqr`, `outlier_zscore`, and `z_score` columns.
    """
    if column not in df.columns:
        raise ValueError(f"Column '{column}' not found in DataFrame.")
    if method not in {"iqr", "zscore", "both"}:
        raise ValueError("Method must be 'iqr', 'zscore', or 'both'.")

    out = df.copy()
    series = pd.to_numeric(out[column], errors="coerce")
    valid = series.dropna()

    if len(valid) < 4:
        out["z_score"] = np.nan
        out["outlier_iqr"] = False
        out["outlier_zscore"] = False
        out["is_outlier"] = False
        return out, {
            "column": column,
            "method": method,
            "outlier_count": 0,
            "outlier_pct": 0.0,
            "iqr_count": 0,
            "zscore_count": 0,
            "lower_bound": np.nan,
            "upper_bound": np.nan,
            "q1": np.nan,
            "q3": np.nan,
            "iqr": np.nan,
            "mean": float(valid.mean()) if len(valid) else np.nan,
            "std": float(valid.std()) if len(valid) > 1 else np.nan,
            "impact_note": "Too few records (<4) in the current filter to test reliably for unusual values.",
            "recommended_action": "Widen your region, crop, or year filters to inspect more records.",
        }

    q1 = float(valid.quantile(0.25))
    q3 = float(valid.quantile(0.75))
    iqr = q3 - q1
    lower_iqr = q1 - iqr_multiplier * iqr
    upper_iqr = q3 + iqr_multiplier * iqr

    mean_val = float(valid.mean())
    std_val = float(valid.std(ddof=0))
    if std_val > 1e-12:
        z_scores = (series - mean_val) / std_val
    else:
        z_scores = pd.Series(0.0, index=out.index)

    lower_z = mean_val - z_threshold * std_val
    upper_z = mean_val + z_threshold * std_val

    flag_iqr = (series < lower_iqr) | (series > upper_iqr)
    flag_z = z_scores.abs() > z_threshold
    flag_iqr = flag_iqr.fillna(False)
    flag_z = flag_z.fillna(False)

    if method == "iqr":
        flagged = flag_iqr
        lower_bound, upper_bound = lower_iqr, upper_iqr
    elif method == "zscore":
        flagged = flag_z
        lower_bound, upper_bound = lower_z, upper_z
    else:
        flagged = flag_iqr | flag_z
        lower_bound, upper_bound = min(lower_iqr, lower_z), max(upper_iqr, upper_z)

    out["z_score"] = z_scores.round(2)
    out["outlier_iqr"] = flag_iqr
    out["outlier_zscore"] = flag_z
    out["is_outlier"] = flagged

    outlier_count = int(flagged.sum())
    outlier_pct = round((outlier_count / len(valid)) * 100.0, 2)
    friendly_col = COLUMN_LABELS.get(column, column)

    if outlier_count == 0:
        impact = f"All {len(valid):,} measured values for {friendly_col} sit comfortably inside the normal range."
        action = "No adjustment needed — you can trust the reported averages."
    elif outlier_pct < 5.0:
        impact = (
            f"{outlier_count} unusual record(s) ({outlier_pct:.1f}%) stand far outside the typical range for "
            f"{friendly_col}. In farming data, these are often real events like cloudbursts, droughts, or market shortages."
        )
        action = (
            "Recommended: Use 'Cap' if you want smooth long-term averages, or 'Keep' if you want "
            "to study extreme weather and price shocks."
        )
    else:
        impact = (
            f"{outlier_count} records ({outlier_pct:.1f}%) are flagged as unusual. This often happens when mixing "
            f"very different crops (for example, Sugarcane yields 70+ t/ha while pulses yield ~1.5 t/ha)."
        )
        action = (
            "Recommended: Filter down to a single crop before removing or capping values so natural "
            "differences between crops aren't mistaken for errors."
        )

    return out, {
        "column": column,
        "method": method,
        "outlier_count": outlier_count,
        "outlier_pct": outlier_pct,
        "iqr_count": int(flag_iqr.sum()),
        "zscore_count": int(flag_z.sum()),
        "lower_bound": round(lower_bound, 3),
        "upper_bound": round(upper_bound, 3),
        "q1": round(q1, 3),
        "q3": round(q3, 3),
        "iqr": round(iqr, 3),
        "mean": round(mean_val, 3),
        "std": round(std_val, 3),
        "impact_note": impact,
        "recommended_action": action,
    }


def handle_outliers(
    df: pd.DataFrame,
    column: str,
    action: str = "keep",
    method: str = "iqr",
    iqr_multiplier: float = 1.5,
    z_threshold: float = 3.0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply user-selected outlier treatment (`keep`, `remove`, or `cap`) to a column.

    Args:
        df: Input DataFrame.
        column: Column to evaluate and treat.
        action: One of `"keep"`, `"remove"`, or `"cap"`.
        method: Detection method (`"iqr"`, `"zscore"`, `"both"`).
        iqr_multiplier: IQR fence multiplier.
        z_threshold: Z-score threshold.

    Returns:
        Tuple of `(treated_df, summary_dict)` with treatment counts included.
    """
    if action not in OUTLIER_ACTIONS:
        raise ValueError(f"Unsupported outlier action '{action}'.")

    annotated, summary = detect_outliers(
        df,
        column=column,
        method=method,
        iqr_multiplier=iqr_multiplier,
        z_threshold=z_threshold,
    )
    out = df.copy()
    affected = int(annotated["is_outlier"].sum())

    if action == "remove" and affected > 0:
        out = out.loc[~annotated["is_outlier"]].reset_index(drop=True)
    elif action == "cap" and affected > 0:
        lower = summary["lower_bound"]
        upper = summary["upper_bound"]
        if pd.notna(lower) and pd.notna(upper):
            # Keep physical lower bound >= 0 for non-temperature variables
            if column != "temperature_c":
                lower = max(0.0, float(lower))
            out[column] = pd.to_numeric(out[column], errors="coerce").clip(lower=lower, upper=upper)
            if column == "yield_t_ha" and {"area_ha", "production_tonnes"}.issubset(out.columns):
                out["production_tonnes"] = (out["area_ha"] * out["yield_t_ha"]).round(1)

    summary["action_applied"] = action
    summary["rows_affected"] = affected if action != "keep" else 0
    logger.info(
        "Outlier handling on '%s': method=%s action=%s flagged=%d",
        column,
        method,
        action,
        affected,
    )
    return out, summary
