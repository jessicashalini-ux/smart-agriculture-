"""Statistical, multivariate, correlation, and time-series analysis functions.

Provides KPI aggregations, Pearson correlation rankings, Principal Component Analysis (PCA),
monthly/seasonal time-series resampling, seasonal decomposition, and market moving averages.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.seasonal import seasonal_decompose

from config import COLUMN_LABELS, SEASON_MONTH_MAP, setup_logging

logger = setup_logging(__name__)

DEFAULT_CORR_COLUMNS: list[str] = [
    "yield_t_ha",
    "rainfall_mm",
    "temperature_c",
    "solar_radiation_mj_m2",
    "soil_moisture_pct",
    "soil_ph",
    "soil_nitrogen_kg_ha",
    "price_inr_quintal",
]

DEFAULT_PCA_COLUMNS: list[str] = [
    "yield_t_ha",
    "rainfall_mm",
    "temperature_c",
    "solar_radiation_mj_m2",
    "soil_moisture_pct",
    "soil_nitrogen_kg_ha",
    "price_inr_quintal",
]

MONTH_NAMES: dict[int, str] = {
    1: "January",
    2: "February",
    3: "March",
    4: "April",
    5: "May",
    6: "June",
    7: "July",
    8: "August",
    9: "September",
    10: "October",
    11: "November",
    12: "December",
}


def _compute_delta_pct(series_by_year: pd.Series) -> tuple[float | None, str]:
    """Compare the latest year's value against the immediately preceding year."""
    clean = series_by_year.dropna().sort_index()
    if len(clean) < 2:
        return None, "Need 2+ years for comparison"
    latest_yr = int(clean.index[-1])
    prev_yr = int(clean.index[-2])
    latest_val = float(clean.iloc[-1])
    prev_val = float(clean.iloc[-2])
    if abs(prev_val) < 1e-9:
        return None, f"vs {prev_yr}"
    pct = ((latest_val - prev_val) / abs(prev_val)) * 100.0
    return round(pct, 1), f"vs {prev_yr} ({latest_yr})"


def compute_kpis(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame | None = None,
    market_df: pd.DataFrame | None = None,
) -> dict[str, dict[str, Any]]:
    """Compute top-level Overview KPIs, period-over-period deltas, and yearly sparklines.

    Args:
        crop_df: Filtered seasonal crop production DataFrame.
        weather_df: Optional filtered monthly weather DataFrame.
        market_df: Optional filtered monthly market price DataFrame.

    Returns:
        Dictionary keyed by `"production"`, `"yield"`, `"rainfall"`, and `"price"`.
    """
    if crop_df.empty:
        empty_entry = {"value": 0.0, "delta_pct": None, "delta_label": "", "sparkline_x": [], "sparkline_y": []}
        return {
            "production": dict(empty_entry),
            "yield": dict(empty_entry),
            "rainfall": dict(empty_entry),
            "price": dict(empty_entry),
        }

    # Yearly series for sparklines and deltas
    yearly_prod = crop_df.groupby("year")["production_tonnes"].sum()
    yearly_yield = crop_df.groupby("year")["yield_t_ha"].mean()

    if weather_df is not None and not weather_df.empty:
        # Annual rainfall averaged across selected regions per year
        yearly_rain = (
            weather_df.groupby(["year", "region"])["rainfall_mm"]
            .sum()
            .groupby("year")
            .mean()
        )
        avg_rain = float(crop_df["rainfall_mm"].mean()) if crop_df["rainfall_mm"].notna().any() else float(yearly_rain.mean())
    else:
        yearly_rain = crop_df.groupby("year")["rainfall_mm"].mean()
        avg_rain = float(crop_df["rainfall_mm"].mean())

    if market_df is not None and not market_df.empty:
        yearly_price = market_df.groupby("year")["price_inr_quintal"].mean()
        avg_price = float(market_df["price_inr_quintal"].mean())
    else:
        yearly_price = crop_df.groupby("year")["price_inr_quintal"].mean()
        avg_price = float(crop_df["price_inr_quintal"].mean())

    prod_delta, prod_lbl = _compute_delta_pct(yearly_prod)
    yield_delta, yield_lbl = _compute_delta_pct(yearly_yield)
    rain_delta, rain_lbl = _compute_delta_pct(yearly_rain)
    price_delta, price_lbl = _compute_delta_pct(yearly_price)

    return {
        "production": {
            "value": float(crop_df["production_tonnes"].sum()),
            "delta_pct": prod_delta,
            "delta_label": prod_lbl,
            "sparkline_x": [int(y) for y in yearly_prod.index.tolist()],
            "sparkline_y": [round(float(v), 1) for v in yearly_prod.values.tolist()],
        },
        "yield": {
            "value": float(crop_df["yield_t_ha"].mean()),
            "delta_pct": yield_delta,
            "delta_label": yield_lbl,
            "sparkline_x": [int(y) for y in yearly_yield.index.tolist()],
            "sparkline_y": [round(float(v), 2) for v in yearly_yield.values.tolist()],
        },
        "rainfall": {
            "value": 0.0 if pd.isna(avg_rain) else float(avg_rain),
            "delta_pct": rain_delta,
            "delta_label": rain_lbl,
            "sparkline_x": [int(y) for y in yearly_rain.index.tolist()],
            "sparkline_y": [round(float(v), 1) for v in yearly_rain.values.tolist()],
        },
        "price": {
            "value": 0.0 if pd.isna(avg_price) else float(avg_price),
            "delta_pct": price_delta,
            "delta_label": price_lbl,
            "sparkline_x": [int(y) for y in yearly_price.index.tolist()],
            "sparkline_y": [round(float(v), 1) for v in yearly_price.values.tolist()],
        },
    }


def compute_correlations(
    df: pd.DataFrame,
    columns: list[str] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute a Pearson correlation matrix and ranked list of strongest variable pairs.

    Args:
        df: DataFrame containing environmental, soil, and yield columns.
        columns: Optional list of numeric columns to include.

    Returns:
        Tuple of `(corr_matrix_df, ranked_pairs_df)`.
    """
    cols = [
        c
        for c in (columns or DEFAULT_CORR_COLUMNS)
        if c in df.columns and pd.api.types.is_numeric_dtype(df[c])
    ]
    if len(cols) < 2 or len(df) < 3:
        return pd.DataFrame(), pd.DataFrame()

    numeric_df = df[cols].dropna(how="all")
    # Drop constant columns (std == 0) which produce NaN correlations
    valid_cols = [c for c in cols if numeric_df[c].nunique(dropna=True) > 1]
    if len(valid_cols) < 2:
        return pd.DataFrame(), pd.DataFrame()

    corr_matrix = numeric_df[valid_cols].corr(method="pearson").round(3)

    pairs: list[dict[str, Any]] = []
    for i, c1 in enumerate(valid_cols):
        for j in range(i + 1, len(valid_cols)):
            c2 = valid_cols[j]
            r = corr_matrix.loc[c1, c2]
            if pd.isna(r):
                continue
            r_val = float(r)
            abs_r = abs(r_val)
            if abs_r >= 0.60:
                strength = "Strong"
            elif abs_r >= 0.35:
                strength = "Moderate"
            elif abs_r >= 0.15:
                strength = "Weak"
            else:
                strength = "Very Weak"

            direction = "Move together (+)" if r_val >= 0 else "Move opposite (-)"
            l1 = COLUMN_LABELS.get(c1, c1)
            l2 = COLUMN_LABELS.get(c2, c2)
            if abs_r < 0.15:
                plain = f"{l1} and {l2} show almost no straight-line relationship here."
            elif r_val > 0:
                plain = f"Higher {l1.lower()} tends to appear alongside higher {l2.lower()}."
            else:
                plain = f"Higher {l1.lower()} tends to appear alongside lower {l2.lower()}."

            pairs.append(
                {
                    "variable_1": l1,
                    "variable_2": l2,
                    "col_1": c1,
                    "col_2": c2,
                    "correlation_r": round(r_val, 3),
                    "abs_r": round(abs_r, 3),
                    "strength": strength,
                    "direction": direction,
                    "plain_meaning": plain,
                }
            )

    ranked_df = pd.DataFrame(pairs)
    if not ranked_df.empty:
        ranked_df = ranked_df.sort_values("abs_r", ascending=False).reset_index(drop=True)
    return corr_matrix, ranked_df


def run_pca_analysis(
    df: pd.DataFrame,
    columns: list[str] | None = None,
    n_components: int = 2,
) -> dict[str, Any]:
    """Run Principal Component Analysis (PCA) on standardized environmental & yield features.

    Args:
        df: Input agricultural DataFrame.
        columns: Numeric columns to combine into principal components.
        n_components: Number of components to extract (default 2).

    Returns:
        Dictionary containing `ok`, `scores_df`, `loadings_df`, `explained_variance_pct`,
        `total_variance_pct`, and plain-language `component_summaries`.
    """
    cols = [
        c
        for c in (columns or DEFAULT_PCA_COLUMNS)
        if c in df.columns and pd.api.types.is_numeric_dtype(df[c])
    ]
    meta_cols = [c for c in ("region", "crop", "season", "year") if c in df.columns]
    work = df[meta_cols + cols].dropna(subset=cols).copy()

    # Keep only non-constant features
    active_cols = [c for c in cols if work[c].nunique() > 1]
    if len(work) < 6 or len(active_cols) < 2:
        return {
            "ok": False,
            "reason": (
                "Need at least 6 complete records and 2 varying measurements to build a "
                "multi-variable summary (PCA). Try widening your filters or filling missing values."
            ),
            "scores_df": pd.DataFrame(),
            "loadings_df": pd.DataFrame(),
            "explained_variance_pct": [],
            "total_variance_pct": 0.0,
            "component_summaries": [],
        }

    k = min(n_components, len(active_cols), len(work))
    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(work[active_cols].to_numpy(dtype=float))

    pca = PCA(n_components=k)
    coords = pca.fit_transform(x_scaled)

    scores_df = work[meta_cols].reset_index(drop=True).copy()
    for idx in range(k):
        scores_df[f"PC{idx + 1}"] = np.round(coords[:, idx], 3)

    loadings = pd.DataFrame(
        pca.components_.T,
        index=[COLUMN_LABELS.get(c, c) for c in active_cols],
        columns=[f"PC{idx + 1}" for idx in range(k)],
    ).round(3)
    loadings.insert(0, "column", active_cols)

    var_pct = [round(float(v) * 100.0, 1) for v in pca.explained_variance_ratio_]

    # Plain-language interpretation of each component based on top absolute loadings
    summaries: list[str] = []
    for idx in range(k):
        pc_name = f"PC{idx + 1}"
        ordered = loadings[pc_name].abs().sort_values(ascending=False)
        top_names = ordered.index[:3].tolist()
        parts: list[str] = []
        for feat_label in top_names:
            val = float(loadings.loc[feat_label, pc_name])
            sign = "higher" if val >= 0 else "lower"
            parts.append(f"{sign} {feat_label.split(' (')[0].lower()}")
        summaries.append(
            f"**Pattern {idx + 1} ({pc_name}, explains {var_pct[idx]:.1f}% of overall variation):** "
            f"Mainly reflects the combination of {', '.join(parts)}."
        )

    logger.info("Completed PCA on %d rows, %d features; total variance=%.1f%%", len(work), len(active_cols), sum(var_pct))
    return {
        "ok": True,
        "scores_df": scores_df,
        "loadings_df": loadings,
        "explained_variance_pct": var_pct,
        "total_variance_pct": round(sum(var_pct), 1),
        "component_summaries": summaries,
    }


def resample_time_series(
    df: pd.DataFrame,
    date_col: str,
    value_col: str,
    freq: str = "ME",
    agg: str = "mean",
) -> pd.DataFrame:
    """Resample a dated series to monthly (`ME`) or annual (`YE`) intervals.

    Args:
        df: DataFrame with a date column and numeric value column.
        date_col: Name of the datetime column.
        value_col: Name of the numeric column to aggregate.
        freq: Pandas offset alias (`"ME"` for month-end, `"QE"` for quarter-end, `"YE"` for year-end).
        agg: Aggregation method (`"mean"` or `"sum"`).

    Returns:
        Resampled DataFrame with `[date_col, value_col, "year", "month", "season"]`.
    """
    if df.empty or date_col not in df.columns or value_col not in df.columns:
        return pd.DataFrame(columns=[date_col, value_col, "year", "month", "season"])

    work = df[[date_col, value_col]].copy()
    work[date_col] = pd.to_datetime(work[date_col], errors="coerce")
    work[value_col] = pd.to_numeric(work[value_col], errors="coerce")
    work = work.dropna(subset=[date_col, value_col]).set_index(date_col).sort_index()
    if work.empty:
        return pd.DataFrame(columns=[date_col, value_col, "year", "month", "season"])

    resampler = work[value_col].resample(freq)
    out_series = resampler.sum() if agg == "sum" else resampler.mean()
    out = out_series.reset_index()
    out["year"] = out[date_col].dt.year.astype(int)
    out["month"] = out[date_col].dt.month.astype(int)
    out["season"] = out["month"].map(SEASON_MONTH_MAP)
    return out


def aggregate_seasonal_series(
    df: pd.DataFrame,
    value_col: str,
    agg: str = "mean",
) -> pd.DataFrame:
    """Aggregate monthly data into Indian agricultural seasons (Kharif, Rabi, Zaid) per year.

    Args:
        df: DataFrame containing `year`, `season`, and `value_col`.
        value_col: Numeric column to aggregate.
        agg: `"sum"` (e.g. total seasonal rainfall) or `"mean"` (e.g. temperature or price).

    Returns:
        Chronologically ordered DataFrame with `year`, `season`, `period_label`, and `value_col`.
    """
    if df.empty or not {"year", "season", value_col}.issubset(df.columns):
        return pd.DataFrame(columns=["year", "season", "period_label", value_col])

    work = df.copy()
    work[value_col] = pd.to_numeric(work[value_col], errors="coerce")
    work = work.dropna(subset=[value_col])
    if work.empty:
        return pd.DataFrame(columns=["year", "season", "period_label", value_col])

    # First aggregate per region if multiple regions exist, then average across regions for fair scale
    if "region" in work.columns and agg == "sum":
        grouped = (
            work.groupby(["year", "season", "region"], as_index=False)[value_col]
            .sum()
            .groupby(["year", "season"], as_index=False)[value_col]
            .mean()
        )
    else:
        grouped = (
            work.groupby(["year", "season"], as_index=False)[value_col].sum()
            if agg == "sum"
            else work.groupby(["year", "season"], as_index=False)[value_col].mean()
        )

    season_order = {"Rabi": 1, "Zaid": 2, "Kharif": 3}
    grouped["_order"] = grouped["season"].map(season_order).fillna(4)
    grouped = grouped.sort_values(["year", "_order"]).drop(columns=["_order"]).reset_index(drop=True)
    grouped["period_label"] = grouped["year"].astype(str) + " " + grouped["season"]
    grouped[value_col] = grouped[value_col].round(2)
    return grouped


def decompose_time_series(
    df: pd.DataFrame,
    date_col: str = "date",
    value_col: str = "rainfall_mm",
    period: int = 12,
    agg: str = "mean",
) -> dict[str, Any]:
    """Perform additive seasonal decomposition and generate plain-language component notes.

    Args:
        df: Monthly (or daily) time-series DataFrame.
        date_col: Datetime column name.
        value_col: Numeric column to decompose.
        period: Seasonality cycle length in months (default 12).
        agg: Aggregation method when multiple regions/crops are combined per month.

    Returns:
        Dictionary with `ok`, `components_df` (date, observed, trend, seasonal, residual),
        and `explanations` dict explaining each component in everyday language.
    """
    monthly = resample_time_series(df, date_col=date_col, value_col=value_col, freq="ME", agg=agg)
    if len(monthly) < period * 2:
        return {
            "ok": False,
            "reason": (
                f"Seasonal breakdown needs at least {period * 2} months (2 full years) of data. "
                f"Your current selection has {len(monthly)} month(s). Expand the year range in the sidebar."
            ),
            "components_df": pd.DataFrame(),
            "explanations": {},
        }

    series = monthly.set_index(date_col)[value_col].interpolate(method="linear").bfill().ffill()
    decomp = seasonal_decompose(series, model="additive", period=period, extrapolate_trend="period")

    comp_df = pd.DataFrame(
        {
            "date": series.index,
            "observed": np.round(decomp.observed.values, 2),
            "trend": np.round(decomp.trend.values, 2),
            "seasonal": np.round(decomp.seasonal.values, 2),
            "residual": np.round(decomp.resid.values, 2),
        }
    )

    # Plain-language interpretation of each component
    trend_start = float(comp_df["trend"].iloc[0])
    trend_end = float(comp_df["trend"].iloc[-1])
    trend_change = trend_end - trend_start
    trend_dir = "rising" if trend_change > 0.02 * abs(trend_start + 1e-6) else (
        "declining" if trend_change < -0.02 * abs(trend_start + 1e-6) else "staying fairly steady"
    )

    seasonal_by_month = comp_df.assign(month=comp_df["date"].dt.month).groupby("month")["seasonal"].mean()
    peak_month = MONTH_NAMES.get(int(seasonal_by_month.idxmax()), "Unknown")
    low_month = MONTH_NAMES.get(int(seasonal_by_month.idxmin()), "Unknown")
    seasonal_swing = float(seasonal_by_month.max() - seasonal_by_month.min())
    resid_std = float(comp_df["residual"].std())

    label = COLUMN_LABELS.get(value_col, value_col)
    explanations = {
        "observed": (
            f"**Actual Recorded Values (Observed):** The real month-by-month {label.lower()} "
            f"measured across your selected filters."
        ),
        "trend": (
            f"**Long-Term Direction (Trend):** Removes monthly ups and downs to show the big multi-year shift. "
            f"Here, the underlying direction is **{trend_dir}** (moving from {trend_start:,.1f} to {trend_end:,.1f})."
        ),
        "seasonal": (
            f"**Repeating Calendar Cycle (Seasonal Pattern):** Shows the regular yearly rhythm. "
            f"Values normally peak in **{peak_month}** and reach their lowest point in **{low_month}** "
            f"(an average seasonal swing of {seasonal_swing:,.1f})."
        ),
        "residual": (
            f"**Unusual Surprises (Residual / Leftover Noise):** Whatever cannot be explained by the long-term "
            f"trend or normal calendar cycle — such as sudden heatwaves, early monsoons, or market shocks "
            f"(typical surprise size: ±{resid_std:,.1f})."
        ),
    }

    return {
        "ok": True,
        "components_df": comp_df,
        "explanations": explanations,
        "peak_month": peak_month,
        "low_month": low_month,
    }


def compute_price_trends(
    market_df: pd.DataFrame,
    ma_window: int = 3,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Aggregate monthly market prices, add moving averages, and detect typical peak/dip months.

    Args:
        market_df: Filtered monthly market price DataFrame.
        ma_window: Number of months in the moving average window (e.g., 3 or 6).

    Returns:
        Tuple of `(monthly_price_df, price_summary_dict)`.
    """
    if market_df.empty:
        return pd.DataFrame(), {}

    monthly = (
        market_df.groupby(["date", "year", "month"], as_index=False)
        .agg(
            price_inr_quintal=("price_inr_quintal", "mean"),
            arrival_tonnes=("arrival_tonnes", "sum"),
        )
        .sort_values("date")
        .reset_index(drop=True)
    )
    monthly["price_inr_quintal"] = monthly["price_inr_quintal"].round(1)
    monthly["moving_avg"] = (
        monthly["price_inr_quintal"]
        .rolling(window=max(1, ma_window), min_periods=1)
        .mean()
        .round(1)
    )

    by_month = monthly.groupby("month")["price_inr_quintal"].mean()
    peak_m = int(by_month.idxmax())
    low_m = int(by_month.idxmin())
    peak_price = float(by_month.max())
    low_price = float(by_month.min())
    spread_pct = ((peak_price - low_price) / max(low_price, 1.0)) * 100.0

    # Overall change from first year to latest year
    by_year = monthly.groupby("year")["price_inr_quintal"].mean().sort_index()
    yoy_growth = 0.0
    if len(by_year) >= 2 and by_year.iloc[0] > 0:
        yoy_growth = ((float(by_year.iloc[-1]) - float(by_year.iloc[0])) / float(by_year.iloc[0])) * 100.0

    summary = {
        "peak_month_num": peak_m,
        "peak_month_name": MONTH_NAMES[peak_m],
        "peak_avg_price": round(peak_price, 1),
        "low_month_num": low_m,
        "low_month_name": MONTH_NAMES[low_m],
        "low_avg_price": round(low_price, 1),
        "seasonal_spread_pct": round(spread_pct, 1),
        "overall_growth_pct": round(yoy_growth, 1),
        "first_year": int(by_year.index[0]),
        "last_year": int(by_year.index[-1]),
    }
    return monthly, summary
