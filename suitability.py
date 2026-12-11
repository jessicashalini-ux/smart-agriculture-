"""Crop Suitability Scoring Model with 0-100 indicator normalization and explainable rankings.

Ranks crops for a chosen region across four transparent dimensions:
1. Rainfall Fit (0-100)
2. Temperature Fit (0-100)
3. Historical Yield Stability (0-100)
4. Market Price Trend (0-100)

User weights are automatically normalized to sum to 100%. Every score includes an exact
factor-by-factor point breakdown ("Why is this crop ranked here?") and a live What-If
sensitivity comparison.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from config import CROP_PROFILES, REGIONS, setup_logging

logger = setup_logging(__name__)

FACTOR_KEYS: list[str] = [
    "rainfall_fit",
    "temperature_fit",
    "yield_stability",
    "price_trend",
]

FACTOR_LABELS: dict[str, str] = {
    "rainfall_fit": "Rainfall Match",
    "temperature_fit": "Temperature Match",
    "yield_stability": "Reliable Harvest (Yield Stability)",
    "price_trend": "Market Price Strength",
}

DEFAULT_WEIGHTS: dict[str, float] = {
    "rainfall_fit": 30.0,
    "temperature_fit": 25.0,
    "yield_stability": 25.0,
    "price_trend": 20.0,
}


def normalize_weights(raw_weights: dict[str, float]) -> dict[str, float]:
    """Normalize arbitrary non-negative user weights so they sum to exactly 100.0%.

    Args:
        raw_weights: Mapping from factor key to slider weight (>= 0).

    Returns:
        Dictionary with the same keys summing to 100.0 (rounded cleanly).
    """
    cleaned = {k: max(0.0, float(raw_weights.get(k, 0.0))) for k in FACTOR_KEYS}
    total = sum(cleaned.values())
    if total <= 0.0:
        equal = round(100.0 / len(FACTOR_KEYS), 2)
        return {k: equal for k in FACTOR_KEYS}

    normalized = {k: round((v / total) * 100.0, 2) for k, v in cleaned.items()}
    # Adjust rounding drift on the largest factor so sum is strictly 100.00
    drift = round(100.0 - sum(normalized.values()), 2)
    if abs(drift) > 0:
        top_key = max(normalized, key=lambda k: normalized[k])
        normalized[top_key] = round(normalized[top_key] + drift, 2)
    return normalized


def score_band_fit(
    observed: float,
    opt_low: float,
    opt_high: float,
    tol_low: float,
    tol_high: float,
) -> float:
    """Map an environmental measurement to a 0-100 suitability score against ideal bands.

    - Inside `[opt_low, opt_high]`: scores 90 to 100 (peaking at midpoint).
    - Between optimal and tolerable limits: tapers linearly from 90 down to 25.
    - Beyond tolerable limits: tapers gently from 25 down to 0.

    Args:
        observed: Measured rainfall (mm) or temperature (°C).
        opt_low: Lower edge of optimal growing band.
        opt_high: Upper edge of optimal growing band.
        tol_low: Lower survival/tolerable threshold.
        tol_high: Upper survival/tolerable threshold.

    Returns:
        Suitability sub-score bounded strictly between 0.0 and 100.0.
    """
    if pd.isna(observed):
        return 50.0

    if opt_low <= observed <= opt_high:
        midpoint = (opt_low + opt_high) / 2.0
        half_width = max((opt_high - opt_low) / 2.0, 1e-6)
        closeness = 1.0 - abs(observed - midpoint) / half_width
        return round(float(90.0 + 10.0 * closeness), 1)

    if observed < opt_low:
        if observed >= tol_low:
            span = max(opt_low - tol_low, 1e-6)
            frac = (observed - tol_low) / span
            return round(float(25.0 + 65.0 * frac), 1)
        excess = tol_low - observed
        margin = max(opt_low - tol_low, 1.0)
        return round(float(max(0.0, 25.0 * (1.0 - excess / margin))), 1)

    # observed > opt_high
    if observed <= tol_high:
        span = max(tol_high - opt_high, 1e-6)
        frac = (tol_high - observed) / span
        return round(float(25.0 + 65.0 * frac), 1)
    excess = observed - tol_high
    margin = max(tol_high - opt_high, 1.0)
    return round(float(max(0.0, 25.0 * (1.0 - excess / margin))), 1)


def _suitability_tier(score: float) -> str:
    """Convert a 0-100 numeric suitability score into a beginner-friendly rating badge."""
    if score >= 80.0:
        return "Excellent Fit"
    if score >= 65.0:
        return "Good Fit"
    if score >= 50.0:
        return "Moderate Fit"
    return "Challenging Fit"


def compute_crop_suitability(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
    region: str,
    weights: dict[str, float] | None = None,
    candidate_crops: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Compute 0-100 suitability scores and rankings for crops in a selected region.

    Args:
        crop_df: Historical seasonal crop production DataFrame.
        weather_df: Monthly weather DataFrame.
        market_df: Monthly market price DataFrame.
        region: Target region/district name to evaluate.
        weights: Optional dict of user weights (auto-normalized to 100%).
        candidate_crops: Optional subset of crops to evaluate; defaults to all crops in
            `CROP_PROFILES` or present in `crop_df`.

    Returns:
        Tuple of `(ranked_df, normalized_weights)`.
    """
    norm_weights = normalize_weights(weights or DEFAULT_WEIGHTS)
    rinfo = REGIONS.get(region, {})

    reg_weather = weather_df[weather_df["region"] == region] if not weather_df.empty else pd.DataFrame()
    reg_crops = crop_df[crop_df["region"] == region] if not crop_df.empty else pd.DataFrame()
    reg_market = market_df[market_df["region"] == region] if not market_df.empty else pd.DataFrame()

    # Determine list of crops to score
    if candidate_crops:
        crops_to_eval = sorted(set(candidate_crops))
    else:
        known = set(CROP_PROFILES.keys())
        if not reg_crops.empty:
            known |= set(reg_crops["crop"].dropna().unique().tolist())
        crops_to_eval = sorted(known)

    # Regional baseline annual rainfall & temperature by season
    if not reg_weather.empty:
        annual_rain_avg = float(reg_weather.groupby("year")["rainfall_mm"].sum().mean())
        season_rain_avg = (
            reg_weather.groupby(["year", "season"])["rainfall_mm"]
            .sum()
            .groupby("season")
            .mean()
            .to_dict()
        )
        season_temp_avg = reg_weather.groupby("season")["temperature_c"].mean().to_dict()
        overall_temp_avg = float(reg_weather["temperature_c"].mean())
    else:
        annual_rain_avg = float(rinfo.get("annual_rainfall_mm", 820.0))
        season_rain_avg = {"Kharif": annual_rain_avg * 0.78, "Rabi": annual_rain_avg * 0.14, "Zaid": annual_rain_avg * 0.08}
        overall_temp_avg = float(rinfo.get("mean_temp_c", 26.0))
        season_temp_avg = {"Kharif": overall_temp_avg + 1.0, "Rabi": overall_temp_avg - 3.5, "Zaid": overall_temp_avg + 4.5}

    rows: list[dict[str, Any]] = []
    for crop in crops_to_eval:
        cprof = CROP_PROFILES.get(
            crop,
            {
                "seasons": ["Kharif"],
                "opt_rainfall_mm": (550.0, 950.0),
                "tol_rainfall_mm": (300.0, 1400.0),
                "opt_temp_c": (20.0, 29.0),
                "tol_temp_c": (14.0, 36.0),
                "base_yield_t_ha": 2.5,
                "base_price_inr_q": 3000.0,
                "price_annual_growth": 0.04,
                "water_need": "Moderate",
                "description": "Regional agricultural crop.",
            },
        )
        primary_season = cprof["seasons"][0]

        # 1. Rainfall Fit (0-100)
        seasonal_rain = float(season_rain_avg.get(primary_season, annual_rain_avg * 0.6))
        if primary_season == "Rabi":
            eff_rain = max(seasonal_rain, annual_rain_avg * 0.42)
        elif primary_season == "Zaid":
            eff_rain = max(seasonal_rain, annual_rain_avg * 0.34)
        else:
            eff_rain = seasonal_rain

        rain_score = score_band_fit(
            eff_rain,
            cprof["opt_rainfall_mm"][0],
            cprof["opt_rainfall_mm"][1],
            cprof["tol_rainfall_mm"][0],
            cprof["tol_rainfall_mm"][1],
        )

        # 2. Temperature Fit (0-100)
        eff_temp = float(season_temp_avg.get(primary_season, overall_temp_avg))
        temp_score = score_band_fit(
            eff_temp,
            cprof["opt_temp_c"][0],
            cprof["opt_temp_c"][1],
            cprof["tol_temp_c"][0],
            cprof["tol_temp_c"][1],
        )

        # 3. Historical Yield Stability (0-100)
        crop_hist = reg_crops[reg_crops["crop"] == crop] if not reg_crops.empty else pd.DataFrame()
        if len(crop_hist) >= 2 and crop_hist["yield_t_ha"].notna().sum() >= 2:
            y_vals = crop_hist["yield_t_ha"].dropna()
            mean_y = float(y_vals.mean())
            std_y = float(y_vals.std(ddof=0))
            cv = std_y / max(mean_y, 1e-6)
            # Low CV (<0.08) -> high stability; also reward beating national crop baseline
            stability_part = float(np.clip((1.0 - cv * 2.2) * 100.0, 20.0, 100.0))
            benchmark = float(cprof["base_yield_t_ha"])
            level_ratio = mean_y / max(benchmark, 1e-6)
            level_part = float(np.clip(50.0 + (level_ratio - 0.85) * 120.0, 20.0, 100.0))
            yield_stability_score = round(0.55 * stability_part + 0.45 * level_part, 1)
            avg_yield_disp = round(mean_y, 2)
            has_local_history = True
        else:
            # No local history for this crop in this district: conservative estimate from climate fit
            yield_stability_score = round(float(np.clip(0.45 * rain_score + 0.45 * temp_score - 8.0, 20.0, 78.0)), 1)
            avg_yield_disp = float(cprof["base_yield_t_ha"])
            has_local_history = False

        # 4. Market Price Trend (0-100)
        price_hist = reg_market[reg_market["crop"] == crop] if not reg_market.empty else pd.DataFrame()
        if price_hist.empty and not market_df.empty:
            price_hist = market_df[market_df["crop"] == crop]

        if not price_hist.empty and price_hist["year"].nunique() >= 2:
            yearly_p = price_hist.groupby("year")["price_inr_quintal"].mean().sort_index()
            n_yrs = max(1, int(yearly_p.index[-1] - yearly_p.index[0]))
            p_start = float(yearly_p.iloc[0])
            p_end = float(yearly_p.iloc[-1])
            cagr = ((p_end / max(p_start, 1.0)) ** (1.0 / n_yrs) - 1.0) * 100.0
            # Map 0% to 8% annual growth -> 45 to 96, penalized slightly for extreme swings
            monthly_cv = float(price_hist["price_inr_quintal"].std() / max(price_hist["price_inr_quintal"].mean(), 1.0))
            growth_component = float(np.clip(48.0 + cagr * 7.5, 15.0, 100.0))
            calm_component = float(np.clip((1.0 - monthly_cv * 1.4) * 100.0, 25.0, 100.0))
            price_trend_score = round(0.68 * growth_component + 0.32 * calm_component, 1)
            avg_price_disp = round(float(price_hist["price_inr_quintal"].mean()), 0)
            cagr_disp = round(cagr, 1)
        else:
            cagr_disp = round(float(cprof["price_annual_growth"]) * 100.0, 1)
            price_trend_score = round(float(np.clip(48.0 + cagr_disp * 7.0, 30.0, 90.0)), 1)
            avg_price_disp = float(cprof["base_price_inr_q"])

        # Weighted contributions (each = subscore * weight_pct / 100)
        c_rain = round(rain_score * norm_weights["rainfall_fit"] / 100.0, 2)
        c_temp = round(temp_score * norm_weights["temperature_fit"] / 100.0, 2)
        c_yield = round(yield_stability_score * norm_weights["yield_stability"] / 100.0, 2)
        c_price = round(price_trend_score * norm_weights["price_trend"] / 100.0, 2)
        total_score = round(float(np.clip(c_rain + c_temp + c_yield + c_price, 0.0, 100.0)), 1)

        rows.append(
            {
                "crop": crop,
                "region": region,
                "suitability_score": total_score,
                "suitability_tier": _suitability_tier(total_score),
                "rainfall_fit": rain_score,
                "temperature_fit": temp_score,
                "yield_stability": yield_stability_score,
                "price_trend": price_trend_score,
                "contrib_rainfall": c_rain,
                "contrib_temperature": c_temp,
                "contrib_yield_stability": c_yield,
                "contrib_price_trend": c_price,
                "avg_yield_t_ha": avg_yield_disp,
                "avg_price_inr_quintal": avg_price_disp,
                "price_cagr_pct": cagr_disp,
                "effective_rainfall_mm": round(eff_rain, 0),
                "effective_temp_c": round(eff_temp, 1),
                "primary_seasons": ", ".join(cprof["seasons"]),
                "water_need": cprof["water_need"],
                "has_local_history": has_local_history,
                "crop_note": cprof["description"],
            }
        )

    ranked_df = (
        pd.DataFrame(rows)
        .sort_values(by=["suitability_score", "yield_stability", "crop"], ascending=[False, False, True])
        .reset_index(drop=True)
    )
    ranked_df.insert(0, "rank", range(1, len(ranked_df) + 1))
    logger.info("Computed crop suitability for %s (%d crops). Top crop: %s (%.1f)", region, len(ranked_df), ranked_df.iloc[0]["crop"] if not ranked_df.empty else "None", ranked_df.iloc[0]["suitability_score"] if not ranked_df.empty else 0.0)
    return ranked_df, norm_weights


def explain_crop_ranking(
    ranked_df: pd.DataFrame,
    crop_name: str,
    normalized_weights: dict[str, float],
) -> dict[str, Any]:
    """Generate the 'Why is this crop ranked here?' factor breakdown for one crop.

    Args:
        ranked_df: Output DataFrame from `compute_crop_suitability`.
        crop_name: Selected crop to inspect.
        normalized_weights: Auto-normalized weight dictionary summing to 100%.

    Returns:
        Dictionary with rank, total score, factor breakdown rows, plain-language summary,
        top strength, and main watch-out.
    """
    match = ranked_df[ranked_df["crop"] == crop_name]
    if match.empty:
        return {}
    row = match.iloc[0]

    factor_rows = [
        {
            "factor_key": "rainfall_fit",
            "factor_label": FACTOR_LABELS["rainfall_fit"],
            "raw_score": float(row["rainfall_fit"]),
            "weight_pct": float(normalized_weights["rainfall_fit"]),
            "weighted_points": float(row["contrib_rainfall"]),
            "context": (
                f"Region averages ~{row['effective_rainfall_mm']:.0f} mm effective moisture "
                f"({row['water_need']} water need)."
            ),
        },
        {
            "factor_key": "temperature_fit",
            "factor_label": FACTOR_LABELS["temperature_fit"],
            "raw_score": float(row["temperature_fit"]),
            "weight_pct": float(normalized_weights["temperature_fit"]),
            "weighted_points": float(row["contrib_temperature"]),
            "context": f"Seasonal mean temperature is ~{row['effective_temp_c']:.1f}°C.",
        },
        {
            "factor_key": "yield_stability",
            "factor_label": FACTOR_LABELS["yield_stability"],
            "raw_score": float(row["yield_stability"]),
            "weight_pct": float(normalized_weights["yield_stability"]),
            "weighted_points": float(row["contrib_yield_stability"]),
            "context": (
                f"Historical regional yield averages {row['avg_yield_t_ha']:.2f} t/ha."
                if row["has_local_history"]
                else f"Estimated from climate fit (limited local records; typical yield ~{row['avg_yield_t_ha']:.2f} t/ha)."
            ),
        },
        {
            "factor_key": "price_trend",
            "factor_label": FACTOR_LABELS["price_trend"],
            "raw_score": float(row["price_trend"]),
            "weight_pct": float(normalized_weights["price_trend"]),
            "weighted_points": float(row["contrib_price_trend"]),
            "context": (
                f"Average price ₹{row['avg_price_inr_quintal']:,.0f}/quintal "
                f"({row['price_cagr_pct']:+.1f}%/yr trend)."
            ),
        },
    ]

    best_factor = max(factor_rows, key=lambda x: x["raw_score"])
    weakest_factor = min(factor_rows, key=lambda x: x["raw_score"])

    summary_sentence = (
        f"**{crop_name}** ranks **#{int(row['rank'])} of {len(ranked_df)}** in **{row['region']}** "
        f"with a score of **{row['suitability_score']:.1f} / 100** (*{row['suitability_tier']}*). "
        f"Its biggest advantage is **{best_factor['factor_label']}** ({best_factor['raw_score']:.0f}/100, "
        f"contributing +{best_factor['weighted_points']:.1f} points), while the main area to watch is "
        f"**{weakest_factor['factor_label']}** ({weakest_factor['raw_score']:.0f}/100)."
    )

    return {
        "crop": crop_name,
        "region": str(row["region"]),
        "rank": int(row["rank"]),
        "total_crops": len(ranked_df),
        "suitability_score": float(row["suitability_score"]),
        "suitability_tier": str(row["suitability_tier"]),
        "factors": factor_rows,
        "best_factor": best_factor,
        "weakest_factor": weakest_factor,
        "summary_sentence": summary_sentence,
        "crop_note": str(row["crop_note"]),
    }


def simulate_weight_what_if(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
    region: str,
    base_weights: dict[str, float],
    boost_factor: str = "price_trend",
    boost_amount: float = 35.0,
) -> dict[str, Any]:
    """Run a live What-If example showing how boosting one slider shifts the crop ranking.

    Args:
        crop_df: Crop production DataFrame.
        weather_df: Monthly weather DataFrame.
        market_df: Monthly market price DataFrame.
        region: Region being scored.
        base_weights: Current user weights.
        boost_factor: Factor key to boost in the live demonstration.
        boost_amount: Raw slider points added to `boost_factor`.

    Returns:
        Dictionary summarizing before/after weights, top-3 crop changes, and an explanatory note.
    """
    base_ranked, base_norm = compute_crop_suitability(
        crop_df, weather_df, market_df, region=region, weights=base_weights
    )
    shifted = dict(base_weights)
    shifted[boost_factor] = float(shifted.get(boost_factor, 25.0)) + boost_amount
    new_ranked, new_norm = compute_crop_suitability(
        crop_df, weather_df, market_df, region=region, weights=shifted
    )

    old_top = base_ranked.iloc[0]["crop"] if not base_ranked.empty else "N/A"
    new_top = new_ranked.iloc[0]["crop"] if not new_ranked.empty else "N/A"

    # Find the crop whose rank moved up the most
    merged = base_ranked[["crop", "rank", "suitability_score"]].merge(
        new_ranked[["crop", "rank", "suitability_score"]],
        on="crop",
        suffixes=("_before", "_after"),
    )
    merged["rank_gain"] = merged["rank_before"] - merged["rank_after"]
    merged["score_gain"] = (merged["suitability_score_after"] - merged["suitability_score_before"]).round(1)
    biggest_mover = merged.sort_values(["rank_gain", "score_gain"], ascending=[False, False]).iloc[0]

    factor_name = FACTOR_LABELS.get(boost_factor, boost_factor)
    if old_top != new_top:
        headline = (
            f"If you raise **{factor_name}** from {base_norm[boost_factor]:.0f}% to "
            f"{new_norm[boost_factor]:.0f}%, the #1 recommended crop in {region} changes from "
            f"**{old_top}** to **{new_top}**."
        )
    elif int(biggest_mover["rank_gain"]) > 0:
        headline = (
            f"If you raise **{factor_name}** from {base_norm[boost_factor]:.0f}% to "
            f"{new_norm[boost_factor]:.0f}%, **{old_top}** stays #1, while "
            f"**{biggest_mover['crop']}** climbs from #{int(biggest_mover['rank_before'])} to "
            f"#{int(biggest_mover['rank_after'])} ({biggest_mover['score_gain']:+.1f} points)."
        )
    else:
        headline = (
            f"If you raise **{factor_name}** from {base_norm[boost_factor]:.0f}% to "
            f"{new_norm[boost_factor]:.0f}%, **{old_top}** remains #1 in {region}, and "
            f"**{biggest_mover['crop']}** gains {biggest_mover['score_gain']:+.1f} points."
        )

    return {
        "boost_factor": boost_factor,
        "factor_label": factor_name,
        "weight_before": base_norm[boost_factor],
        "weight_after": new_norm[boost_factor],
        "old_top_crop": old_top,
        "new_top_crop": new_top,
        "headline": headline,
        "comparison_df": merged.sort_values("rank_after").reset_index(drop=True),
    }
