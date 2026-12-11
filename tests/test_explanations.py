"""Unit tests for plain-language explanations, tab guides, and searchable glossary."""

from __future__ import annotations

from analysis import compute_correlations, compute_price_trends
from data_loader import generate_sample_data
from explanations import (
    GLOSSARY,
    generate_correlation_insights,
    generate_crop_comparison_insights,
    generate_market_insights,
    generate_overview_insights,
    generate_weather_insights,
    get_tab_guide,
    search_glossary,
)


def test_glossary_contains_all_required_terms_and_search_works() -> None:
    required_keywords = [
        "kharif",
        "rabi",
        "zaid",
        "yield",
        "iqr",
        "z-score",
        "correlation",
        "moving average",
        "seasonal decomposition",
        "pca",
        "suitability score",
    ]
    all_terms_blob = " ".join(item["term"].lower() for item in GLOSSARY)
    for kw in required_keywords:
        assert kw in all_terms_blob, f"Missing required glossary term: {kw}"

    kharif_hits = search_glossary("Kharif")
    assert len(kharif_hits) >= 1
    assert kharif_hits[0]["definition"]
    assert kharif_hits[0]["example"]


def test_plain_language_insight_generators_produce_real_numbers() -> None:
    crop_df, weather_df, market_df = generate_sample_data(seed=42)

    overview_lines = generate_overview_insights(crop_df, weather_df, market_df)
    assert len(overview_lines) == 2
    assert any("Nagpur (Vidarbha)" in line and "2024" in line for line in overview_lines)

    crop_lines = generate_crop_comparison_insights(crop_df)
    assert len(crop_lines) >= 1
    assert "tonnes" in crop_lines[0]

    weather_lines = generate_weather_insights(weather_df, crop_df)
    assert len(weather_lines) == 2
    assert "mm" in weather_lines[0]

    _, price_summary = compute_price_trends(market_df[market_df["crop"] == "Soybean"], ma_window=3)
    market_lines = generate_market_insights(price_summary, crop_label="Soybean")
    assert len(market_lines) == 2
    assert "₹" in market_lines[0]

    _, ranked_pairs = compute_correlations(crop_df)
    corr_lines = generate_correlation_insights(ranked_pairs)
    assert len(corr_lines) >= 1
    assert "correlation does not prove cause" in " ".join(corr_lines).lower()


def test_get_tab_guide_covers_every_analytical_tab() -> None:
    crop_df, weather_df, market_df = generate_sample_data(seed=42)
    tab_keys = [
        "overview",
        "crop_analysis",
        "weather",
        "market",
        "data_quality",
        "suitability",
        "data_export",
        "about",
    ]
    for key in tab_keys:
        guide = get_tab_guide(key, crop_df, weather_df, market_df)
        assert len(guide["summary"]) > 40
        assert len(guide["how_to_read"]) > 40
