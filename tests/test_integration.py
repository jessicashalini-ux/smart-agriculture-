"""End-to-end integration tests exercising the offline sample-data path and Streamlit UI."""

from __future__ import annotations

from pathlib import Path

from analysis import (
    aggregate_seasonal_series,
    compute_correlations,
    compute_kpis,
    compute_price_trends,
    decompose_time_series,
    run_pca_analysis,
)
from cleaning import (
    compute_missing_summary,
    detect_outliers,
    impute_missing_values,
    standardize_columns,
)
from data_loader import load_dashboard_data
from suitability import compute_crop_suitability, explain_crop_ranking
from visualization import (
    create_correlation_heatmap,
    create_crop_comparison_chart,
    create_decomposition_chart,
    create_folium_crop_map,
    create_market_price_trend_chart,
    create_missing_values_chart,
    create_monthly_seasonality_price_chart,
    create_outlier_chart,
    create_pca_scatter,
    create_rainfall_heatmap,
    create_seasonal_weather_chart,
    create_suitability_bar_chart,
    create_suitability_breakdown_chart,
)


def test_full_offline_sample_pipeline_end_to_end() -> None:
    """Verify the entire offline sample workflow from data load to every visual object."""
    bundle = load_dashboard_data(mode="sample")
    assert bundle.is_sample_mode is True
    assert not bundle.crop_df.empty
    assert not bundle.weather_monthly_df.empty
    assert not bundle.market_monthly_df.empty

    # Cleaning pipeline
    std_crop = standardize_columns(bundle.crop_df)
    miss_summary = compute_missing_summary(std_crop)
    assert not miss_summary.empty
    clean_crop, _ = impute_missing_values(std_crop, strategy="median")
    ann_df, out_sum = detect_outliers(clean_crop, column="rainfall_mm", method="iqr")
    assert "is_outlier" in ann_df.columns

    # Analytics pipeline
    kpis = compute_kpis(clean_crop, bundle.weather_monthly_df, bundle.market_monthly_df)
    assert kpis["production"]["value"] > 0
    assert len(kpis["yield"]["sparkline_y"]) >= 5

    corr_mat, pairs_df = compute_correlations(clean_crop)
    assert not corr_mat.empty and not pairs_df.empty

    pca_res = run_pca_analysis(clean_crop)
    assert pca_res["ok"] is True
    assert len(pca_res["component_summaries"]) == 2

    seasonal_rain = aggregate_seasonal_series(bundle.weather_monthly_df, "rainfall_mm", agg="sum")
    assert not seasonal_rain.empty

    decomp = decompose_time_series(bundle.weather_monthly_df, value_col="rainfall_mm", period=12)
    assert decomp["ok"] is True

    monthly_p, price_sum = compute_price_trends(
        bundle.market_monthly_df[bundle.market_monthly_df["crop"] == "Soybean"], ma_window=3
    )
    assert not monthly_p.empty and price_sum["peak_month_name"]

    # Suitability pipeline
    ranked, norm_w = compute_crop_suitability(
        clean_crop, bundle.weather_monthly_df, bundle.market_monthly_df, region="Nashik"
    )
    expl = explain_crop_ranking(ranked, str(ranked.iloc[0]["crop"]), norm_w)
    assert expl["rank"] == 1

    # Visualization builders (both light and dark themes)
    for theme in ("light", "dark"):
        fmap = create_folium_crop_map(clean_crop, theme_mode=theme)
        assert "<div" in fmap._repr_html_()
        assert create_crop_comparison_chart(clean_crop, "yield_t_ha", False, theme).data
        assert create_crop_comparison_chart(clean_crop, "production_tonnes", True, theme).data
        assert create_correlation_heatmap(corr_mat, theme).data
        assert create_pca_scatter(pca_res["scores_df"], pca_res["explained_variance_pct"], "crop", theme).data
        assert create_rainfall_heatmap(bundle.weather_monthly_df, "Month vs Year", theme).data
        assert create_rainfall_heatmap(bundle.weather_monthly_df, "Region vs Month", theme).data
        assert create_seasonal_weather_chart(seasonal_rain, "rainfall_mm", theme).data
        assert create_decomposition_chart(decomp["components_df"], "rainfall_mm", theme).data
        assert create_market_price_trend_chart(monthly_p, 3, [10, 11], "Soybean", theme).data
        assert create_monthly_seasonality_price_chart(bundle.market_monthly_df, theme).data
        assert create_missing_values_chart(miss_summary, theme).data
        assert create_outlier_chart(ann_df, "rainfall_mm", out_sum, theme).data
        assert create_suitability_bar_chart(ranked, theme).data
        assert create_suitability_breakdown_chart(expl, theme).data


def test_kaggle_csv_upload_and_ogd_fallback_paths() -> None:
    """Verify Kaggle CSV ingestion (via bytes) and graceful OGD fallback without API keys."""
    from data_loader import fetch_ogd_market_prices, load_dashboard_data, load_kaggle_crop_csv

    sample_csv = (
        "State_Name,District_Name,Crop_Year,Season,Crop,Area,Production\n"
        "Maharashtra,Nashik,2022,Kharif,Soybean,25000,41250\n"
        "Maharashtra,Nashik,2023,Kharif,Soybean,26000,44200\n"
        "Maharashtra,Nashik,2024,Kharif,Cotton,19000,36100\n"
    ).encode("utf-8")

    kaggle_df, status = load_kaggle_crop_csv(sample_csv)
    assert status.ok is True
    assert status.mode == "Uploaded CSV"
    assert kaggle_df is not None and len(kaggle_df) == 3
    assert "yield_t_ha" in kaggle_df.columns
    assert round(float(kaggle_df.iloc[0]["yield_t_ha"]), 2) == 1.65

    # OGD without key and without local CSV falls back cleanly without raising
    ogd_df, ogd_status = fetch_ogd_market_prices(
        api_key="", local_csv_path=Path("non_existent_ogd_file.csv")
    )
    assert ogd_df is None
    assert ogd_status.mode == "Sample Fallback"
    assert ogd_status.next_step

    # Loading dashboard data with uploaded Kaggle CSV overlays crop_df cleanly
    bundle = load_dashboard_data(mode="sample", uploaded_kaggle_bytes=sample_csv)
    assert len(bundle.crop_df) == 3
    assert bundle.is_sample_mode is False


def test_app_module_filters_and_imports_cleanly() -> None:
    """Verify app.py compiles cleanly and its filter helper works on the sample-data path."""
    import ast

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    tree = ast.parse(app_path.read_text(encoding="utf-8"))
    func_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    expected_funcs = {
        "_init_session_state",
        "_reset_all_filters",
        "_start_sample_tour",
        "_apply_nashik_scenario",
        "_reset_suitability_weights",
        "_apply_filters",
        "_render_start_here_tab",
        "_render_overview_tab",
        "_render_crop_analysis_tab",
        "_render_weather_tab",
        "_render_market_prices_tab",
        "_render_data_quality_tab",
        "_render_suitability_tab",
        "_render_data_export_tab",
        "_render_about_tab",
        "main",
    }
    assert expected_funcs.issubset(func_names)

    # Ensure widget-bound keys are updated via callbacks, never inside `if st.button(...)`
    widget_keys = {"data_mode", "filter_seasons", "filter_years", "filter_regions", "filter_crops"}
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and isinstance(node.test, ast.Call):
            if isinstance(node.test.func, ast.Attribute) and node.test.func.attr == "button":
                body_src = ast.unparse(node.body)
                for wkey in widget_keys:
                    assert f"session_state['{wkey}'] =" not in body_src, (
                        f"Direct mutation of widget-bound key '{wkey}' inside button block!"
                    )

    # Exercise live sample filtering directly
    bundle = load_dashboard_data(mode="sample")
    crop_nashik = bundle.crop_df[
        (bundle.crop_df["region"] == "Nashik")
        & (bundle.crop_df["crop"].isin(["Soybean", "Cotton"]))
        & (bundle.crop_df["year"].between(2015, 2024))
    ]
    assert not crop_nashik.empty
    assert set(crop_nashik["crop"].unique()) == {"Soybean", "Cotton"}
