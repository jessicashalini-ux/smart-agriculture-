"""Unit tests for the 0-100 crop suitability scoring and explanation engine."""

from __future__ import annotations

import pytest

from data_loader import generate_sample_data
from suitability import (
    DEFAULT_WEIGHTS,
    FACTOR_KEYS,
    compute_crop_suitability,
    explain_crop_ranking,
    normalize_weights,
    score_band_fit,
    simulate_weight_what_if,
)


def test_normalize_weights_sums_to_100() -> None:
    norm = normalize_weights(
        {"rainfall_fit": 60, "temperature_fit": 20, "yield_stability": 10, "price_trend": 10}
    )
    assert sum(norm.values()) == pytest.approx(100.0, abs=0.01)
    assert norm["rainfall_fit"] == pytest.approx(60.0)

    # All-zero edge case falls back safely to equal weights
    zero_norm = normalize_weights({k: 0 for k in FACTOR_KEYS})
    assert sum(zero_norm.values()) == pytest.approx(100.0, abs=0.01)
    for k in FACTOR_KEYS:
        assert zero_norm[k] == pytest.approx(25.0)


def test_score_band_fit_monotonic_and_bounded() -> None:
    center = score_band_fit(750.0, opt_low=600.0, opt_high=900.0, tol_low=400.0, tol_high=1200.0)
    edge = score_band_fit(600.0, opt_low=600.0, opt_high=900.0, tol_low=400.0, tol_high=1200.0)
    marginal = score_band_fit(450.0, opt_low=600.0, opt_high=900.0, tol_low=400.0, tol_high=1200.0)
    extreme = score_band_fit(50.0, opt_low=600.0, opt_high=900.0, tol_low=400.0, tol_high=1200.0)

    assert 95.0 <= center <= 100.0
    assert 89.0 <= edge < center
    assert 25.0 <= marginal < edge
    assert 0.0 <= extreme < marginal


def test_compute_crop_suitability_and_explanation_consistency() -> None:
    crop_df, weather_df, market_df = generate_sample_data(seed=42, inject_quality_issues=False)
    ranked, norm_w = compute_crop_suitability(
        crop_df, weather_df, market_df, region="Nashik", weights=DEFAULT_WEIGHTS
    )

    assert not ranked.empty
    assert list(ranked["rank"]) == list(range(1, len(ranked) + 1))
    assert (ranked["suitability_score"] >= 0.0).all()
    assert (ranked["suitability_score"] <= 100.0).all()
    assert ranked["suitability_score"].is_monotonic_decreasing

    top_crop = str(ranked.iloc[0]["crop"])
    explanation = explain_crop_ranking(ranked, top_crop, norm_w)
    assert explanation["rank"] == 1
    assert len(explanation["factors"]) == 4

    summed_points = sum(f["weighted_points"] for f in explanation["factors"])
    assert summed_points == pytest.approx(explanation["suitability_score"], abs=0.2)
    assert top_crop in explanation["summary_sentence"]


def test_simulate_weight_what_if_returns_valid_comparison() -> None:
    crop_df, weather_df, market_df = generate_sample_data(seed=42, inject_quality_issues=False)
    sim = simulate_weight_what_if(
        crop_df,
        weather_df,
        market_df,
        region="Nashik",
        base_weights=DEFAULT_WEIGHTS,
        boost_factor="price_trend",
        boost_amount=40.0,
    )
    assert sim["weight_after"] > sim["weight_before"]
    assert "Nashik" in sim["headline"]
    assert not sim["comparison_df"].empty
