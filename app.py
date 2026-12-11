"""Main Streamlit entrypoint for the Smart Agriculture & Crop Yield Intelligence Dashboard.

Coordinates sidebar controls, data loading with graceful fallbacks, cleaning transforms,
and the 9 beginner-friendly analytical tabs.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from analysis import (
    aggregate_seasonal_series,
    compute_correlations,
    compute_kpis,
    compute_price_trends,
    decompose_time_series,
    run_pca_analysis,
)
from cleaning import (
    IMPUTATION_OPTIONS,
    OUTLIER_ACTIONS,
    compute_missing_summary,
    detect_outliers,
    handle_outliers,
    impute_missing_values,
    standardize_columns,
)
from config import (
    APP_NAME,
    APP_SHORT_NAME,
    COLUMN_LABELS,
    CROP_PROFILES,
    NUMERIC_ANALYSIS_COLUMNS,
    REGIONS,
    SEASONS,
    TAB_NAMES,
    UI_STRINGS,
    setup_logging,
)
from data_loader import DataBundle, load_dashboard_data
from explanations import (
    generate_correlation_insights,
    generate_crop_comparison_insights,
    generate_market_insights,
    generate_overview_insights,
    generate_weather_insights,
    search_glossary,
)
from suitability import (
    DEFAULT_WEIGHTS,
    FACTOR_KEYS,
    FACTOR_LABELS,
    compute_crop_suitability,
    explain_crop_ranking,
    normalize_weights,
    simulate_weight_what_if,
)
from ui_components import (
    inject_theme_css,
    render_causation_notice,
    render_empty_state,
    render_friendly_error_banner,
    render_insight_strip,
    render_kpi_cards,
    render_onboarding_and_tour,
    render_sample_data_banner,
    render_sidebar_glossary,
    render_tab_intro,
    render_top_header,
)
from visualization import (
    create_correlation_heatmap,
    create_crop_comparison_chart,
    create_decomposition_chart,
    create_folium_crop_map,
    create_market_price_trend_chart,
    create_missing_values_chart,
    create_monthly_seasonality_price_chart,
    create_outlier_chart,
    create_pairplot_matrix,
    create_pca_scatter,
    create_rainfall_heatmap,
    create_seasonal_weather_chart,
    create_suitability_bar_chart,
    create_suitability_breakdown_chart,
    create_yield_vs_rainfall_scatter,
)

logger = setup_logging("agri_app")

st.set_page_config(
    page_title=APP_NAME,
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_session_state() -> None:
    """Initialize persistent UI defaults in `st.session_state`."""
    defaults: dict[str, Any] = {
        "theme_mode": "light",
        "data_mode": "sample",
        "imputation_strategy": "none",
        "outlier_column": "rainfall_mm",
        "outlier_method": "iqr",
        "outlier_action": "keep",
        "outlier_iqr_mult": 1.5,
        "outlier_z_thresh": 3.0,
        "uploaded_kaggle_bytes": None,
        "uploaded_kaggle_name": None,
        "onboarding_dismissed": False,
        "tour_active": False,
        "tour_step": 0,
        "preset_regions": None,
        "preset_crops": None,
        "status_toast": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _reset_all_filters(
    all_regions: list[str],
    all_crops: list[str],
    all_seasons: list[str],
    year_bounds: tuple[int, int],
) -> None:
    """Callback to safely restore all sidebar filter widgets before rerun instantiation."""
    st.session_state["filter_regions"] = list(all_regions)
    st.session_state["filter_crops"] = list(all_crops)
    st.session_state["filter_seasons"] = list(all_seasons)
    st.session_state["filter_years"] = year_bounds
    st.session_state["status_toast"] = "All filters restored to full dataset."


def _start_sample_tour(
    all_regions: list[str],
    all_crops: list[str],
    all_seasons: list[str],
    year_bounds: tuple[int, int],
) -> None:
    """Callback to switch to offline sample data, reset filters, and open the 4-step tour."""
    st.session_state["data_mode"] = "sample"
    st.session_state["uploaded_kaggle_bytes"] = None
    st.session_state["uploaded_kaggle_name"] = None
    st.session_state["preset_regions"] = list(all_regions)
    st.session_state["preset_crops"] = list(all_crops)
    st.session_state["filter_seasons"] = list(all_seasons)
    st.session_state["filter_years"] = year_bounds
    st.session_state["tour_active"] = True
    st.session_state["tour_step"] = 0
    st.session_state["status_toast"] = "Sample data loaded! Follow the 4-step tour banner at the top."


def _apply_nashik_scenario() -> None:
    """Callback to filter to Nashik comparing Soybean and Cotton."""
    st.session_state["preset_regions"] = ["Nashik"]
    st.session_state["preset_crops"] = ["Soybean", "Cotton"]
    st.session_state["status_toast"] = (
        "Filtered to Nashik (Soybean vs Cotton)! Open the Overview, Market Prices, or Crop Suitability tab."
    )


def _reset_suitability_weights() -> None:
    """Callback to safely reset all four crop suitability weight sliders to defaults."""
    for fkey in FACTOR_KEYS:
        st.session_state[f"suit_weight_{fkey}"] = int(DEFAULT_WEIGHTS[fkey])
    st.session_state["status_toast"] = "Suitability weights reset to recommended defaults (30/25/25/20%)."


def _apply_filters(
    bundle: DataBundle,
    selected_regions: list[str],
    selected_crops: list[str],
    year_range: tuple[int, int],
    selected_seasons: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Filter crop, weather, and market DataFrames cleanly according to global sidebar selections."""
    y_min, y_max = year_range

    crop_df = bundle.crop_df
    crop_mask = (
        crop_df["region"].isin(selected_regions)
        & crop_df["crop"].isin(selected_crops)
        & crop_df["year"].between(y_min, y_max)
        & crop_df["season"].isin(selected_seasons)
    )
    f_crop = crop_df.loc[crop_mask].copy()

    w_df = bundle.weather_monthly_df
    w_mask = (
        w_df["region"].isin(selected_regions)
        & w_df["year"].between(y_min, y_max)
        & w_df["season"].isin(selected_seasons)
    )
    f_weather = w_df.loc[w_mask].copy()

    m_df = bundle.market_monthly_df
    m_mask = (
        m_df["region"].isin(selected_regions)
        & m_df["crop"].isin(selected_crops)
        & m_df["year"].between(y_min, y_max)
    )
    f_market = m_df.loc[m_mask].copy()
    return f_crop, f_weather, f_market


def _render_sidebar(bundle: DataBundle) -> dict[str, Any]:
    """Render sidebar controls (theme, data mode, global filters, glossary) and return selections."""
    st.sidebar.markdown(f"### {APP_SHORT_NAME}")
    st.sidebar.caption(UI_STRINGS["sidebar_title"])

    # Theme toggle (Light / Dark)
    theme_choice = st.sidebar.radio(
        UI_STRINGS["theme_label"],
        options=["light", "dark"],
        format_func=lambda v: "Light Mode" if v == "light" else "Dark Mode",
        horizontal=True,
        key="theme_mode",
        help=UI_STRINGS["theme_help"],
    )

    # Data source mode
    data_mode = st.sidebar.selectbox(
        UI_STRINGS["data_mode_label"],
        options=["sample", "live"],
        format_func=lambda v: (
            "Offline Sample Data (Instant)" if v == "sample" else "Live APIs + Local CSVs"
        ),
        key="data_mode",
        help=UI_STRINGS["data_mode_help"],
    )

    st.sidebar.divider()
    st.sidebar.markdown("#### Global Filters")

    all_regions = sorted(bundle.crop_df["region"].dropna().unique().tolist())
    all_crops = sorted(bundle.crop_df["crop"].dropna().unique().tolist())
    all_seasons = [s for s in SEASONS if s in bundle.crop_df["season"].unique()] or SEASONS
    min_year = int(bundle.crop_df["year"].min()) if not bundle.crop_df.empty else 2015
    max_year = int(bundle.crop_df["year"].max()) if not bundle.crop_df.empty else 2024

    # Handle one-click presets (e.g., Nashik Soybean vs Cotton walkthrough)
    if st.session_state.get("preset_regions") is not None:
        st.session_state["filter_regions"] = [
            r for r in st.session_state["preset_regions"] if r in all_regions
        ] or all_regions
        st.session_state["preset_regions"] = None
    if st.session_state.get("preset_crops") is not None:
        st.session_state["filter_crops"] = [
            c for c in st.session_state["preset_crops"] if c in all_crops
        ] or all_crops
        st.session_state["preset_crops"] = None

    if "filter_regions" not in st.session_state:
        st.session_state["filter_regions"] = list(all_regions)
    else:
        valid_r = [r for r in st.session_state["filter_regions"] if r in all_regions]
        if valid_r != st.session_state["filter_regions"]:
            st.session_state["filter_regions"] = valid_r

    if "filter_crops" not in st.session_state:
        st.session_state["filter_crops"] = list(all_crops)
    else:
        valid_c = [c for c in st.session_state["filter_crops"] if c in all_crops]
        if valid_c != st.session_state["filter_crops"]:
            st.session_state["filter_crops"] = valid_c

    if "filter_seasons" not in st.session_state:
        st.session_state["filter_seasons"] = list(all_seasons)
    else:
        valid_s = [s for s in st.session_state["filter_seasons"] if s in all_seasons]
        if valid_s != st.session_state["filter_seasons"]:
            st.session_state["filter_seasons"] = valid_s

    if "filter_years" not in st.session_state:
        st.session_state["filter_years"] = (min_year, max_year)
    else:
        cur_y0, cur_y1 = st.session_state["filter_years"]
        st.session_state["filter_years"] = (
            max(min_year, min(cur_y0, max_year)),
            min(max_year, max(cur_y1, min_year)),
        )

    selected_regions = st.sidebar.multiselect(
        UI_STRINGS["region_filter_label"],
        options=all_regions,
        key="filter_regions",
        placeholder="Pick one or more regions...",
        help=UI_STRINGS["region_filter_help"],
    )
    selected_crops = st.sidebar.multiselect(
        UI_STRINGS["crop_filter_label"],
        options=all_crops,
        key="filter_crops",
        placeholder="Pick one or more crops...",
        help=UI_STRINGS["crop_filter_help"],
    )
    if min_year < max_year:
        year_range = st.sidebar.slider(
            UI_STRINGS["year_filter_label"],
            min_value=min_year,
            max_value=max_year,
            key="filter_years",
            help=UI_STRINGS["year_filter_help"],
        )
    else:
        year_range = (min_year, max_year)

    selected_seasons = st.sidebar.multiselect(
        UI_STRINGS["season_filter_label"],
        options=all_seasons,
        key="filter_seasons",
        placeholder="Pick Kharif, Rabi, or Zaid...",
        help=UI_STRINGS["season_filter_help"],
    )

    col_reset, col_tour = st.sidebar.columns(2)
    with col_reset:
        st.button(
            "Reset Filters",
            width="stretch",
            help="Restore all regions, crops, seasons, and years.",
            on_click=_reset_all_filters,
            args=(all_regions, all_crops, all_seasons, (min_year, max_year)),
        )
    with col_tour:
        if st.button("Quick Tour", width="stretch", help="Replay the 4-step beginner walkthrough."):
            st.session_state["tour_active"] = True
            st.session_state["tour_step"] = 0
            st.rerun()

    st.sidebar.divider()
    render_sidebar_glossary()

    return {
        "theme_mode": theme_choice,
        "data_mode": data_mode,
        "regions": selected_regions,
        "crops": selected_crops,
        "year_range": year_range,
        "seasons": selected_seasons,
        "all_regions": all_regions,
        "all_crops": all_crops,
        "all_seasons": all_seasons,
        "year_bounds": (min_year, max_year),
    }


# ---------------------------------------------------------------------------
# Tab Renderers
# ---------------------------------------------------------------------------
def _render_start_here_tab(
    all_regions: list[str],
    all_crops: list[str],
    all_seasons: list[str],
    year_bounds: tuple[int, int],
    filtered_crop_df: pd.DataFrame,
) -> None:
    """Tab 1: Start Here — friendly welcome, live filter preview, 3-step guide & presets."""
    st.markdown("### Welcome to the Smart Agriculture & Crop Yield Intelligence Dashboard")
    st.markdown(
        "Whether you are a **farmer planning next season's sowing**, an **agronomist studying monsoon impacts**, "
        "or a **policy analyst tracking regional food supply**, this dashboard turns historical harvest, weather, "
        "soil, and wholesale mandi price records into clear visual answers — **no data science background required**."
    )

    # Live Filter Preview so changes in the sidebar give immediate visual feedback even on Tab 1
    st.markdown("#### Live Preview of Your Current Sidebar Filters")
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Matching Crop Records", f"{len(filtered_crop_df):,}")
    with m2:
        n_reg = int(filtered_crop_df["region"].nunique()) if not filtered_crop_df.empty else 0
        st.metric("Active Regions", f"{n_reg} of {len(all_regions)}")
    with m3:
        n_crop = int(filtered_crop_df["crop"].nunique()) if not filtered_crop_df.empty else 0
        st.metric("Active Crops", f"{n_crop} of {len(all_crops)}")
    with m4:
        avg_y = float(filtered_crop_df["yield_t_ha"].mean()) if not filtered_crop_df.empty else 0.0
        st.metric("Avg Yield in Selection", f"{avg_y:.2f} t/ha")

    if filtered_crop_df.empty:
        st.warning(
            "Your current sidebar filters match 0 records. Pick at least one Region, Crop, and matching Season "
            "(or click **Reset Filters** in the left sidebar)."
        )
    else:
        st.caption(
            "Tip: Now click the **Overview**, **Crop Analysis**, **Weather and Rainfall**, **Market Prices**, "
            "or **Crop Suitability** tabs above to explore interactive maps and charts for this selection."
        )

    st.markdown("#### Practical Questions You Can Answer Here")
    q1, q2, q3 = st.columns(3)
    with q1:
        st.info("**Which crops suit my region?**\n\nOpen **Crop Suitability** to see every crop ranked 0 to 100 for your district and adjust priorities with sliders.")
    with q2:
        st.info("**How does rainfall affect yield?**\n\nOpen **Crop Analysis** and **Weather and Rainfall** to compare monsoon dips against harvest output per hectare.")
    with q3:
        st.info("**When do prices usually peak?**\n\nOpen **Market Prices** to spot typical harvest-month dips and the highest-paying months to sell.")

    st.markdown("#### How to Use This Dashboard in 3 Simple Steps")
    s1, s2, s3 = st.columns(3)
    with s1:
        st.markdown(
            """
            <div class="agri-step-card">
                <span class="agri-step-num">Step 1</span>
                <h4 style="margin:0.2rem 0 0.4rem 0;">Choose Your Filters</h4>
                <p style="font-size:0.9rem;margin:0;">
                    Use the left sidebar to pick your <strong>Region</strong>, <strong>Crops</strong>,
                    <strong>Year Range</strong>, and <strong>Growing Season</strong> (Kharif, Rabi, or Zaid).
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s2:
        st.markdown(
            """
            <div class="agri-step-card">
                <span class="agri-step-num">Step 2</span>
                <h4 style="margin:0.2rem 0 0.4rem 0;">Read the Overview</h4>
                <p style="font-size:0.9rem;margin:0;">
                    Open the <strong>Overview</strong> tab to check the four plain-language summary cards,
                    multi-year trend lines, and the interactive India map.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s3:
        st.markdown(
            """
            <div class="agri-step-card">
                <span class="agri-step-num">Step 3</span>
                <h4 style="margin:0.2rem 0 0.4rem 0;">Explore a Topic Tab</h4>
                <p style="font-size:0.9rem;margin:0;">
                    Jump into <strong>Weather</strong>, <strong>Market Prices</strong>, <strong>Data Quality</strong>,
                    or <strong>Crop Suitability</strong> — every tab starts with a plain-English guide.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("---")
    b1, b2, _ = st.columns([1.8, 2.2, 2.0])
    with b1:
        st.button(
            "Load Sample Data for a Quick Tour",
            type="primary",
            width="stretch",
            help="Loads the full 10-year offline sample dataset and opens the 4-step guided tour.",
            on_click=_start_sample_tour,
            args=(all_regions, all_crops, all_seasons, year_bounds),
        )
    with b2:
        st.button(
            "Try Sample Scenario: Nashik (Soybean vs Cotton)",
            width="stretch",
            help="Filters the dashboard to Nashik district comparing Soybean and Cotton — matching the worked scenario in USER_GUIDE.md.",
            on_click=_apply_nashik_scenario,
        )


def _render_overview_tab(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
    theme_mode: str,
) -> None:
    """Tab 2: Overview — KPI cards with sparklines + interactive Folium geographic map."""
    render_tab_intro("overview", crop_df, weather_df, market_df)
    if crop_df.empty:
        render_empty_state()
        return

    kpis = compute_kpis(crop_df, weather_df, market_df)
    render_kpi_cards(kpis, theme_mode=theme_mode)

    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    overview_insights = generate_overview_insights(crop_df, weather_df, market_df)
    render_insight_strip(overview_insights, heading="Plain-Language Snapshot")

    st.markdown("#### Geographical Crop Production & Yield Map")
    folium_map = create_folium_crop_map(crop_df, theme_mode=theme_mode)
    components.html(folium_map._repr_html_(), height=460)
    st.caption(
        "Map description (alt text): Interactive bubble map of selected Indian agricultural districts. "
        "Larger circles indicate higher total crop tonnage (tonnes), and deeper green shading indicates higher "
        "average yield per hectare (t/ha). Hover or click any circle for soil type, rainfall, and price details."
    )

    # Compact regional comparison table below map
    with st.expander("View Regional Summary Table", expanded=False):
        reg_summary = (
            crop_df.groupby(["region", "state", "soil_type"], as_index=False)
            .agg(
                total_production_tonnes=("production_tonnes", "sum"),
                avg_yield_t_ha=("yield_t_ha", "mean"),
                avg_rainfall_mm=("rainfall_mm", "mean"),
                avg_price_inr_quintal=("price_inr_quintal", "mean"),
            )
            .sort_values("total_production_tonnes", ascending=False)
        )
        reg_summary.columns = [
            "Region",
            "State",
            "Soil Type",
            "Total Production (tonnes)",
            "Avg Yield (t/ha)",
            "Avg Rainfall (mm)",
            "Avg Price (INR/quintal)",
        ]
        st.dataframe(reg_summary, width="stretch", hide_index=True)


def _render_crop_analysis_tab(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
    theme_mode: str,
) -> None:
    """Tab 3: Crop Analysis — sorted comparisons, rainfall-yield link, correlations & PCA/pairplot."""
    render_tab_intro("crop_analysis", crop_df, weather_df, market_df)
    if crop_df.empty:
        render_empty_state()
        return

    render_insight_strip(generate_crop_comparison_insights(crop_df), heading="Crop Performance Highlights")

    c1, c2 = st.columns([2, 1.5])
    with c1:
        metric_choice = st.selectbox(
            "Compare crops by",
            options=["yield_t_ha", "production_tonnes", "area_ha"],
            format_func=lambda m: COLUMN_LABELS[m],
            help="Yield (t/ha) measures output per hectare of land; Production measures total weight; Area measures total land planted.",
        )
    with c2:
        split_season = st.checkbox(
            "Split bars by growing season (Kharif / Rabi / Zaid)",
            value=False,
            help="Turn on to compare each crop's performance across India's three growing seasons side by side.",
        )

    fig_comp = create_crop_comparison_chart(
        crop_df, metric=metric_choice, group_by_season=split_season, theme_mode=theme_mode
    )
    st.plotly_chart(
        fig_comp,
        width="stretch",
        theme=None,
        alt=f"Bar chart ranking crops by {COLUMN_LABELS[metric_choice]} from highest to lowest.",
    )
    st.caption(
        f"Chart description: Crops are sorted highest-first by {COLUMN_LABELS[metric_choice]}. "
        "Hover over any bar to inspect exact figures and units."
    )

    st.markdown("---")
    st.markdown("#### Rainfall vs. Crop Yield Relationship")
    fig_scatter = create_yield_vs_rainfall_scatter(crop_df, theme_mode=theme_mode)
    st.plotly_chart(
        fig_scatter,
        width="stretch",
        theme=None,
        alt="Scatter plot showing seasonal rainfall in millimetres against crop yield in tonnes per hectare.",
    )
    st.caption(
        "Chart description: Each dot represents one crop in one district and season. "
        "Notice how different crops peak in different rainfall bands rather than always preferring maximum rain."
    )

    st.markdown("---")
    st.markdown("#### How Weather, Soil & Yield Move Together (Correlation Analysis)")
    corr_matrix, ranked_pairs = compute_correlations(crop_df)
    if corr_matrix.empty:
        st.info("Add more regions, crops, or years in the sidebar to compute correlations across factors.")
    else:
        render_insight_strip(generate_correlation_insights(ranked_pairs), heading="Strongest Patterns Found")
        col_hm, col_list = st.columns([1.35, 1.0])
        with col_hm:
            fig_corr = create_correlation_heatmap(corr_matrix, theme_mode=theme_mode)
            st.plotly_chart(
                fig_corr,
                width="stretch",
                theme=None,
                alt="Correlation heatmap comparing yield, rainfall, temperature, sunlight, soil moisture, soil pH, nitrogen, and price.",
            )
            st.caption(
                "Chart description: Green cells (+1.0) move together; rust-red cells (-1.0) move in opposite directions; "
                "near-zero cells show little straight-line link."
            )
        with col_list:
            render_causation_notice()
            st.markdown("**Top Relationships (Ranked by Strength)**")
            display_pairs = ranked_pairs[
                ["variable_1", "variable_2", "correlation_r", "strength", "direction"]
            ].head(8).rename(
                columns={
                    "variable_1": "Factor A",
                    "variable_2": "Factor B",
                    "correlation_r": "Score (r)",
                    "strength": "Strength",
                    "direction": "Pattern",
                }
            )
            st.dataframe(display_pairs, width="stretch", hide_index=True)

    st.markdown("---")
    st.markdown("#### Multi-Variable Pattern Summary (PCA & Pairwise Grid)")
    mv_mode = st.radio(
        "Choose multivariate view",
        options=["pca", "pairplot"],
        format_func=lambda v: (
            "Key Pattern Map (Principal Component Analysis — PCA)"
            if v == "pca"
            else "Pairwise Comparison Grid (Pairplot)"
        ),
        horizontal=True,
        help="PCA blends 7 weather, soil, and yield numbers into 2 summary axes. Pairplot compares 4 factors two at a time.",
    )
    if mv_mode == "pca":
        pca_res = run_pca_analysis(crop_df)
        if not pca_res["ok"]:
            st.info(pca_res["reason"])
        else:
            color_choice = st.selectbox(
                "Color points on the pattern map by",
                options=["crop", "region", "season"],
                format_func=lambda c: COLUMN_LABELS.get(c, c.title()),
                help="Color points to see whether records group more strongly by Crop, Region, or Growing Season.",
            )
            st.markdown(
                f"Together, the two main patterns below capture **{pca_res['total_variance_pct']:.1f}%** "
                f"of the overall differences across weather, soil, price, and yield:"
            )
            for summary_line in pca_res["component_summaries"]:
                st.markdown(f"- {summary_line}")

            fig_pca = create_pca_scatter(
                pca_res["scores_df"],
                pca_res["explained_variance_pct"],
                color_by=color_choice,
                theme_mode=theme_mode,
            )
            st.plotly_chart(
                fig_pca,
                width="stretch",
                theme=None,
                alt="2D Principal Component Analysis scatter plot summarizing environmental and crop yield patterns.",
            )
            with st.expander("View exact factor weights behind Pattern 1 (PC1) and Pattern 2 (PC2)"):
                st.dataframe(
                    pca_res["loadings_df"].drop(columns=["column"]),
                    width="stretch",
                )
    else:
        pair_cols = ["rainfall_mm", "temperature_c", "soil_moisture_pct", "yield_t_ha"]
        fig_pair = create_pairplot_matrix(crop_df, columns=pair_cols, theme_mode=theme_mode)
        st.plotly_chart(
            fig_pair,
            width="stretch",
            theme=None,
            alt="Pairplot grid comparing rainfall, temperature, soil moisture, and crop yield.",
        )
        st.caption(
            "Chart description: Each small panel plots two measurements against each other, colored by growing season."
        )


def _render_weather_tab(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
    theme_mode: str,
) -> None:
    """Tab 4: Weather and Rainfall — heatmaps (mm), seasonal resampling, and seasonal decomposition."""
    render_tab_intro("weather", crop_df, weather_df, market_df)
    if weather_df.empty:
        render_empty_state()
        return

    render_insight_strip(generate_weather_insights(weather_df, crop_df), heading="Weather & Monsoon Highlights")

    hm_view = st.radio(
        "Rainfall heatmap layout",
        options=["Month vs Year", "Region vs Month"],
        horizontal=True,
        help="Switch between comparing monsoon timing across years or comparing wetter vs drier districts side by side.",
    )
    fig_hm = create_rainfall_heatmap(weather_df, view_mode=hm_view, theme_mode=theme_mode)
    st.plotly_chart(
        fig_hm,
        width="stretch",
        theme=None,
        alt=f"Rainfall heatmap showing precipitation in millimetres ({hm_view}).",
    )
    st.caption(
        "Chart description: Darker green cells represent heavier rainfall in millimetres (mm). "
        "Hover any square for the exact monthly total."
    )

    st.markdown("---")
    st.markdown("#### Seasonal Weather Aggregates (Kharif, Rabi & Zaid)")
    w_metric = st.selectbox(
        "Choose weather or soil measurement",
        options=["rainfall_mm", "temperature_c", "solar_radiation_mj_m2", "soil_moisture_pct"],
        format_func=lambda c: COLUMN_LABELS[c],
        help="Resamples monthly weather into India's three agricultural seasons: Kharif (monsoon), Rabi (winter), and Zaid (summer).",
    )
    agg_mode = "sum" if w_metric == "rainfall_mm" else "mean"
    seasonal_df = aggregate_seasonal_series(weather_df, value_col=w_metric, agg=agg_mode)
    if not seasonal_df.empty:
        fig_seas = create_seasonal_weather_chart(seasonal_df, value_col=w_metric, theme_mode=theme_mode)
        st.plotly_chart(
            fig_seas,
            width="stretch",
            theme=None,
            alt=f"Grouped seasonal bar chart of {COLUMN_LABELS[w_metric]} across Kharif, Rabi, and Zaid.",
        )

    st.markdown("---")
    st.markdown("#### Seasonal Pattern Breakdown (Seasonal Decomposition)")
    decomp_col = st.selectbox(
        "Decompose monthly time series for",
        options=["rainfall_mm", "temperature_c", "soil_moisture_pct"],
        format_func=lambda c: COLUMN_LABELS[c],
        key="weather_decomp_col",
        help="Splits a multi-year monthly chart into long-term direction, repeating calendar rhythm, and unexpected shocks.",
    )
    decomp_res = decompose_time_series(
        weather_df,
        date_col="date",
        value_col=decomp_col,
        period=12,
        agg="mean",
    )
    if not decomp_res["ok"]:
        st.info(decomp_res["reason"])
    else:
        fig_decomp = create_decomposition_chart(
            decomp_res["components_df"], value_col=decomp_col, theme_mode=theme_mode
        )
        st.plotly_chart(
            fig_decomp,
            width="stretch",
            theme=None,
            alt=f"Four-panel seasonal decomposition chart for {COLUMN_LABELS[decomp_col]}.",
        )
        st.markdown("**What each of the four lines means in plain language:**")
        for key in ("observed", "trend", "seasonal", "residual"):
            st.markdown(f"- {decomp_res['explanations'][key]}")


def _render_market_prices_tab(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
    theme_mode: str,
) -> None:
    """Tab 5: Market Prices — moving averages, shaded harvest windows, and peak-month analysis."""
    render_tab_intro("market", crop_df, weather_df, market_df)
    if market_df.empty:
        render_empty_state()
        return

    avail_crops = sorted(market_df["crop"].dropna().unique().tolist())
    c1, c2 = st.columns([2, 1.5])
    with c1:
        focus_options = ["All Selected Crops (Combined Average)"] + avail_crops
        default_idx = 1 if len(avail_crops) >= 1 else 0
        focus_crop = st.selectbox(
            "Inspect price trend for",
            options=focus_options,
            index=default_idx,
            help="Selecting a single crop gives exact INR/quintal levels and highlights its specific harvest months.",
        )
    with c2:
        ma_window = st.slider(
            "Smoothing window (Moving Average months)",
            min_value=2,
            max_value=12,
            value=3,
            help="Higher numbers make the trend line smoother by averaging more months together. 3 months works well for seasonal tracking.",
        )

    if focus_crop == "All Selected Crops (Combined Average)":
        sub_market = market_df
        harvest_months = [10, 11]
        crop_label = "All Selected Crops"
    else:
        sub_market = market_df[market_df["crop"] == focus_crop]
        harvest_months = CROP_PROFILES.get(focus_crop, {}).get("harvest_months", [10, 11])
        crop_label = focus_crop

    monthly_prices, price_summary = compute_price_trends(sub_market, ma_window=ma_window)
    render_insight_strip(
        generate_market_insights(price_summary, crop_label=crop_label),
        heading="When Do Mandi Prices Usually Peak?",
    )

    fig_trend = create_market_price_trend_chart(
        monthly_prices,
        ma_window=ma_window,
        harvest_months=harvest_months,
        crop_label=crop_label,
        theme_mode=theme_mode,
    )
    st.plotly_chart(
        fig_trend,
        width="stretch",
        theme=None,
        alt=f"Monthly mandi price line chart with {ma_window}-month moving average and shaded harvest windows for {crop_label}.",
    )
    st.caption(
        "Chart description: Amber shaded columns mark typical harvest months when fresh supply arrives at mandis. "
        "The thick green line shows the smoothed moving-average trend in INR per quintal."
    )

    st.markdown("---")
    fig_month_bar = create_monthly_seasonality_price_chart(sub_market, theme_mode=theme_mode)
    st.plotly_chart(
        fig_month_bar,
        width="stretch",
        theme=None,
        alt=f"Bar chart of average monthly mandi prices for {crop_label} highlighting the peak and low months.",
    )
    st.caption(
        "Chart description: Green marks the calendar month with the highest historical average price; "
        "terracotta marks the lowest-price harvest month."
    )


def _render_data_quality_tab(
    raw_filtered_crop: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
    theme_mode: str,
) -> None:
    """Tab 6: Data Quality — missing-value analysis/imputation and IQR/Z-score outlier controls."""
    render_tab_intro("data_quality", raw_filtered_crop, weather_df, market_df)
    if raw_filtered_crop.empty:
        render_empty_state()
        return

    # Section 1: Missing Values
    st.markdown("#### 1. Missing Data Check (Completeness Audit)")
    missing_summary = compute_missing_summary(raw_filtered_crop, columns=NUMERIC_ANALYSIS_COLUMNS)
    total_missing = int(missing_summary["missing_count"].sum())
    total_cells = max(len(raw_filtered_crop) * len(NUMERIC_ANALYSIS_COLUMNS), 1)
    overall_miss_pct = (total_missing / total_cells) * 100.0

    render_insight_strip(
        [
            f"Across **{len(raw_filtered_crop):,}** filtered records, **{total_missing:,}** measurements are missing "
            f"(**{overall_miss_pct:.2f}%** of numeric cells). "
            + (
                "Your dataset is complete — no gap-filling is required."
                if total_missing == 0
                else "Using **Median fill** safely closes these small gaps without distorting averages."
            )
        ],
        heading="Data Completeness Summary",
    )

    q_col1, q_col2 = st.columns([1.35, 1.0])
    with q_col1:
        fig_miss = create_missing_values_chart(missing_summary, theme_mode=theme_mode)
        st.plotly_chart(
            fig_miss,
            width="stretch",
            theme=None,
            alt="Horizontal bar chart displaying percentage of missing values for each agricultural measurement.",
        )
    with q_col2:
        st.markdown("**How would you like to handle missing gaps across the dashboard?**")
        imp_choice = st.radio(
            "Gap-handling strategy (Imputation)",
            options=list(IMPUTATION_OPTIONS.keys()),
            format_func=lambda k: IMPUTATION_OPTIONS[k]["label"],
            key="imputation_strategy",
            help="Changes here are applied live across Overview, Crop Analysis, and Export tables.",
        )
        st.info(IMPUTATION_OPTIONS[imp_choice]["description"])

    with st.expander("See column-by-column impact notes & recommended actions", expanded=False):
        st.dataframe(
            missing_summary[
                ["friendly_name", "missing_count", "missing_pct", "severity", "impact_note", "recommended_action"]
            ].rename(
                columns={
                    "friendly_name": "Measurement",
                    "missing_count": "Blank Count",
                    "missing_pct": "Missing %",
                    "severity": "Level",
                    "impact_note": "What This Means",
                    "recommended_action": "Recommended Action",
                }
            ),
            width="stretch",
            hide_index=True,
        )

    # Preview imputed data before outlier check
    imputed_preview, imp_report = impute_missing_values(raw_filtered_crop, strategy=imp_choice)
    if imp_report["cells_filled"] > 0 or imp_report["rows_removed"] > 0:
        st.success(
            f"Active cleaning effect: Filled **{imp_report['cells_filled']:,}** blank cell(s) and "
            f"removed **{imp_report['rows_removed']:,}** incomplete row(s)."
        )

    st.markdown("---")
    # Section 2: Outlier Detection & Handling
    st.markdown("#### 2. Unusual Value Check (IQR & Z-Score Outlier Detection)")
    o1, o2, o3 = st.columns([1.4, 1.2, 1.2])
    with o1:
        out_col = st.selectbox(
            "Measurement to inspect",
            options=[c for c in NUMERIC_ANALYSIS_COLUMNS if c in imputed_preview.columns],
            format_func=lambda c: COLUMN_LABELS[c],
            key="outlier_column",
            help="Choose which column to scan for extreme highs or lows.",
        )
    with o2:
        out_method = st.selectbox(
            "Detection rule",
            options=["iqr", "zscore", "both"],
            format_func=lambda m: {
                "iqr": "Middle-Range Fence (IQR — Recommended)",
                "zscore": "Distance from Average (Z-score)",
                "both": "Flag if caught by Either (IQR + Z-score)",
            }[m],
            key="outlier_method",
            help="IQR checks the middle 50% range (resistant to extremes); Z-score measures standard steps from the average.",
        )
    with o3:
        if out_method == "zscore":
            z_thresh = st.slider(
                "Z-score cutoff",
                min_value=2.0,
                max_value=4.0,
                step=0.25,
                key="outlier_z_thresh",
                help="Standard cutoff is 3.0. Lower numbers flag more points.",
            )
            iqr_mult = float(st.session_state["outlier_iqr_mult"])
        else:
            iqr_mult = st.slider(
                "IQR fence width",
                min_value=1.0,
                max_value=3.0,
                step=0.25,
                key="outlier_iqr_mult",
                help="Standard fence is 1.5x the middle spread. Larger numbers flag only the most extreme events.",
            )
            z_thresh = float(st.session_state["outlier_z_thresh"])

    annotated, out_summary = detect_outliers(
        imputed_preview,
        column=out_col,
        method=out_method,
        iqr_multiplier=iqr_mult,
        z_threshold=z_thresh,
    )

    render_insight_strip(
        [out_summary["impact_note"], out_summary["recommended_action"]],
        heading="What This Means for Your Conclusions",
    )

    fig_out = create_outlier_chart(annotated, column=out_col, summary=out_summary, theme_mode=theme_mode)
    st.plotly_chart(
        fig_out,
        width="stretch",
        theme=None,
        alt=f"Scatter plot highlighting typical and unusual values for {COLUMN_LABELS[out_col]}.",
    )

    out_action = st.radio(
        "Action for flagged unusual values (applies across dashboard)",
        options=list(OUTLIER_ACTIONS.keys()),
        format_func=lambda k: OUTLIER_ACTIONS[k]["label"],
        key="outlier_action",
        horizontal=False,
        help="Choose whether extreme shocks stay untouched, get capped to the normal fence, or get removed.",
    )
    st.caption(OUTLIER_ACTIONS[out_action]["description"])

    flagged_rows = annotated[annotated["is_outlier"]]
    if not flagged_rows.empty:
        with st.expander(f"Inspect {len(flagged_rows)} flagged unusual record(s)", expanded=False):
            show_cols = [c for c in ("year", "region", "crop", "season", out_col, "z_score") if c in flagged_rows.columns]
            st.dataframe(flagged_rows[show_cols], width="stretch", hide_index=True)


def _render_suitability_tab(
    full_crop_df: pd.DataFrame,
    full_weather_df: pd.DataFrame,
    full_market_df: pd.DataFrame,
    filtered_regions: list[str],
    filtered_crops: list[str],
    year_range: tuple[int, int],
    theme_mode: str,
) -> None:
    """Tab 7: Crop Suitability — 0-100 scoring, auto-normalized sliders, walkthrough & breakdown."""
    y_min, y_max = year_range
    yr_crop_df = full_crop_df[full_crop_df["year"].between(y_min, y_max)].copy()
    yr_weather_df = full_weather_df[full_weather_df["year"].between(y_min, y_max)].copy()
    yr_market_df = full_market_df[full_market_df["year"].between(y_min, y_max)].copy()

    render_tab_intro("suitability", yr_crop_df, yr_weather_df, yr_market_df)

    all_regions = sorted(full_crop_df["region"].dropna().unique().tolist()) or list(REGIONS.keys())
    # Sync default region with sidebar selection whenever sidebar narrows to a specific region
    region_options = [r for r in filtered_regions if r in all_regions] or all_regions
    r_col, c_col = st.columns([2, 1.5])
    with r_col:
        selected_region = st.selectbox(
            "Choose a region / district to rank crops for",
            options=region_options,
            index=0,
            help="Shows your sidebar-selected regions (or all regions if none selected) and scores crops for the chosen Year Range.",
        )
    with c_col:
        limit_to_selected_crops = st.checkbox(
            "Rank only sidebar-selected crops",
            value=False,
            help="Unchecked compares all 8 major crops so you can discover new options; checked ranks only the crops picked in the sidebar.",
        )
    candidate_crops = filtered_crops if (limit_to_selected_crops and filtered_crops) else None

    # Guided Suitability Walkthrough
    with st.expander("Guided Walkthrough: What each slider means & live What-If example", expanded=True):
        w_guides = UI_STRINGS["suitability_weights"]
        g_cols = st.columns(2)
        for idx, fkey in enumerate(FACTOR_KEYS):
            with g_cols[idx % 2]:
                st.markdown(f"**{w_guides[fkey]['label']}** *(Default: {w_guides[fkey]['default']}%)*")
                st.caption(w_guides[fkey]["guide"])

    st.markdown("#### Adjust Your Priorities (Weights Automatically Total 100%)")
    slider_cols = st.columns(4)
    raw_weights: dict[str, float] = {}
    for col_obj, fkey in zip(slider_cols, FACTOR_KEYS):
        meta = UI_STRINGS["suitability_weights"][fkey]
        s_key = f"suit_weight_{fkey}"
        if s_key not in st.session_state:
            st.session_state[s_key] = int(meta["default"])
        with col_obj:
            raw_weights[fkey] = float(
                st.slider(
                    meta["label"],
                    min_value=0,
                    max_value=100,
                    key=s_key,
                    help=meta["help"],
                )
            )

    norm_weights = normalize_weights(raw_weights)
    w_badge_col, reset_col = st.columns([4, 1])
    with w_badge_col:
        st.caption(
            "**Normalized active weights (always 100%):** "
            + " · ".join(f"{FACTOR_LABELS[k]}: **{norm_weights[k]:.0f}%**" for k in FACTOR_KEYS)
        )
    with reset_col:
        st.button(
            "Reset Defaults",
            key="reset_suit_weights",
            width="stretch",
            on_click=_reset_suitability_weights,
        )

    ranked_df, norm_weights = compute_crop_suitability(
        yr_crop_df,
        yr_weather_df,
        yr_market_df,
        region=selected_region,
        weights=raw_weights,
        candidate_crops=candidate_crops,
    )

    if ranked_df.empty:
        render_empty_state()
        return

    top_row = ranked_df.iloc[0]
    second_row = ranked_df.iloc[1] if len(ranked_df) > 1 else None
    insight_lines = [
        f"In **{selected_region}**, **{top_row['crop']}** ranks **#1** with a suitability score of "
        f"**{top_row['suitability_score']:.1f}/100** (*{top_row['suitability_tier']}*, "
        f"grown in {top_row['primary_seasons']})."
    ]
    if second_row is not None:
        insight_lines.append(
            f"**{second_row['crop']}** follows closely at **#{int(second_row['rank'])}** "
            f"(**{second_row['suitability_score']:.1f}/100**). Use the breakdown below to compare why."
        )
    render_insight_strip(insight_lines, heading=f"Top Recommendations for {selected_region}")

    fig_suit = create_suitability_bar_chart(ranked_df, theme_mode=theme_mode)
    st.plotly_chart(
        fig_suit,
        width="stretch",
        theme=None,
        alt=f"Horizontal bar chart ranking crops from 0 to 100 for suitability in {selected_region}.",
    )

    # Ranked Table
    display_cols = [
        "rank",
        "crop",
        "suitability_score",
        "suitability_tier",
        "rainfall_fit",
        "temperature_fit",
        "yield_stability",
        "price_trend",
        "avg_yield_t_ha",
        "avg_price_inr_quintal",
        "water_need",
    ]
    st.dataframe(
        ranked_df[display_cols].rename(
            columns={
                "rank": "Rank",
                "crop": "Crop",
                "suitability_score": "Score (0-100)",
                "suitability_tier": "Rating",
                "rainfall_fit": "Rainfall Fit",
                "temperature_fit": "Temp Fit",
                "yield_stability": "Yield Stability",
                "price_trend": "Price Trend",
                "avg_yield_t_ha": "Typical Yield (t/ha)",
                "avg_price_inr_quintal": "Avg Price (INR/q)",
                "water_need": "Water Need",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    st.markdown("---")
    # "Why is this crop ranked here?" Breakdown
    st.markdown("#### Why Is This Crop Ranked Here? (Factor Contribution Breakdown)")
    inspect_crop = st.selectbox(
        "Pick a crop to inspect its exact score math",
        options=ranked_df["crop"].tolist(),
        help="See how much each of the four factors added to this crop's final score.",
    )
    explanation = explain_crop_ranking(ranked_df, inspect_crop, norm_weights)
    if explanation:
        st.markdown(explanation["summary_sentence"])
        st.caption(f"Agronomic profile: {explanation['crop_note']}")

        b_left, b_right = st.columns([1.35, 1.0])
        with b_left:
            fig_bd = create_suitability_breakdown_chart(explanation, theme_mode=theme_mode)
            st.plotly_chart(
                fig_bd,
                width="stretch",
                theme=None,
                alt=f"Factor contribution bar chart showing why {inspect_crop} earned its suitability score.",
            )
        with b_right:
            st.markdown("**How the score adds up:**")
            for f in explanation["factors"]:
                st.markdown(
                    f"- **{f['factor_label']}:** `{f['raw_score']:.0f}/100` × `{f['weight_pct']:.0f}%` = "
                    f"**+{f['weighted_points']:.1f} points**  \n"
                    f"  *{f['context']}*"
                )
            st.success(
                f"**Total Score:** **{explanation['suitability_score']:.1f} / 100** "
                f"({explanation['suitability_tier']})"
            )

    st.markdown("---")
    # Live What-If Sensitivity Demonstration
    st.markdown("#### Live Example: How Changing One Weight Changes the Ranking")
    what_if_factor = st.selectbox(
        "Simulate raising this priority by +35 slider points",
        options=FACTOR_KEYS,
        index=3,
        format_func=lambda k: FACTOR_LABELS[k],
        help="See in real time how emphasizing a different farm goal reshuffles crop rankings.",
    )
    sim = simulate_weight_what_if(
        yr_crop_df,
        yr_weather_df,
        yr_market_df,
        region=selected_region,
        base_weights=raw_weights,
        boost_factor=what_if_factor,
        boost_amount=35.0,
    )
    st.info(sim["headline"])
    with st.expander("View Before vs. After ranking table for this live example", expanded=False):
        st.dataframe(
            sim["comparison_df"].rename(
                columns={
                    "crop": "Crop",
                    "rank_before": "Rank Before",
                    "rank_after": "Rank After",
                    "suitability_score_before": "Score Before",
                    "suitability_score_after": "Score After",
                    "rank_gain": "Rank Change",
                    "score_gain": "Score Change",
                }
            ),
            width="stretch",
            hide_index=True,
        )


def _render_data_export_tab(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
) -> None:
    """Tab 8: Data and Export — inspect cleaned tables, upload Kaggle CSV, and export CSVs."""
    render_tab_intro("data_export", crop_df, weather_df, market_df)

    st.markdown("#### Upload a Kaggle Crop Production CSV (Optional)")
    uploaded = st.file_uploader(
        "Drop a Kaggle crop production CSV here to analyze your own dataset",
        type=["csv"],
        help="Supports standard Kaggle India Crop Production columns (State_Name, District_Name, Crop_Year, Season, Crop, Area, Production). See data/README.md for details.",
    )
    if uploaded is not None:
        raw_bytes = uploaded.getvalue()
        if raw_bytes != st.session_state.get("uploaded_kaggle_bytes"):
            st.session_state["uploaded_kaggle_bytes"] = raw_bytes
            st.session_state["uploaded_kaggle_name"] = uploaded.name
            st.success(f"Loaded `{uploaded.name}`! Refreshing dashboard tables...")
            st.rerun()

    if st.session_state.get("uploaded_kaggle_bytes") is not None:
        if st.button("Clear uploaded CSV and return to built-in data"):
            st.session_state["uploaded_kaggle_bytes"] = None
            st.session_state["uploaded_kaggle_name"] = None
            st.rerun()

    st.markdown("---")
    st.markdown("#### Inspect & Download Filtered Data")
    dataset_choice = st.radio(
        "Select dataset table to preview",
        options=["crop", "weather", "market"],
        format_func=lambda k: {
            "crop": f"Crop Production, Soil & Yield ({len(crop_df):,} rows)",
            "weather": f"Monthly Weather & Agro-Meteorology ({len(weather_df):,} rows)",
            "market": f"Monthly Mandi Market Prices ({len(market_df):,} rows)",
        }[k],
        horizontal=True,
    )

    table_map = {
        "crop": (crop_df, "smart_agri_crop_yield_cleaned.csv"),
        "weather": (weather_df, "smart_agri_weather_monthly.csv"),
        "market": (market_df, "smart_agri_market_prices.csv"),
    }
    active_df, filename = table_map[dataset_choice]
    if active_df.empty:
        render_empty_state()
        return

    st.dataframe(active_df, width="stretch", hide_index=True)
    csv_bytes = active_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label=f"Download {filename} ({len(active_df):,} rows)",
        data=csv_bytes,
        file_name=filename,
        mime="text/csv",
        type="primary",
        help="Downloads the exact filtered and cleaned table shown above.",
    )


def _render_about_tab(
    bundle: DataBundle,
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
) -> None:
    """Tab 9: About — searchable plain-language glossary, data source status, and methodology."""
    render_tab_intro("about", crop_df, weather_df, market_df)

    st.markdown("#### Searchable Plain-Language Glossary")
    g1, g2 = st.columns([2, 1])
    with g1:
        query = st.text_input(
            "Search any farming or statistics term",
            placeholder="Try: Kharif, Rabi, IQR, z-score, correlation, PCA, suitability...",
            key="about_glossary_search",
            help="Filter glossary entries instantly by keyword.",
        )
    with g2:
        category = st.selectbox(
            "Category",
            options=["All", "Farming & Seasons", "Data Quality", "Statistics & Trends", "Markets & Units"],
            help="Narrow down glossary terms by topic.",
        )

    matches = search_glossary(query=query, category=category)
    if not matches:
        st.info("No glossary entries match that search. Try clearing the search box.")
    else:
        for entry in matches:
            st.markdown(
                f"**{entry['term']}** *({entry['category']})*  \n"
                f"{entry['definition']}  \n"
                f"*Simple example:* {entry['example']}"
            )
            st.markdown("<hr style='margin:0.5rem 0;opacity:0.25;'>", unsafe_allow_html=True)

    st.markdown("#### Connected Free Data Sources & Live Status")
    status_rows = [
        {
            "Data Source": s.name,
            "Current Mode": s.mode,
            "Status": "Ready" if s.ok else "Using Fallback",
            "Notes": s.message,
        }
        for s in bundle.source_statuses
    ]
    st.dataframe(pd.DataFrame(status_rows), width="stretch", hide_index=True)

    st.markdown("#### Project Documentation")
    st.markdown(
        "- **User Guide (`USER_GUIDE.md`):** Step-by-step non-technical guide, worked Nashik Soybean vs. Cotton scenario, and FAQ.\n"
        "- **Methodology (`docs/METHODOLOGY.md`):** Exact data sources, cleaning rules, statistical formulas, and the 0–100 suitability equation.\n"
        "- **Data Dictionary (`docs/DATA_DICTIONARY.md`):** Every column name, unit, source, and valid physical range."
    )


# ---------------------------------------------------------------------------
# Main Application Flow
# ---------------------------------------------------------------------------
def main() -> None:
    """Run the Streamlit dashboard lifecycle."""
    _init_session_state()

    # Load data with spinner feedback
    with st.spinner("Loading agricultural, weather, and market datasets..."):
        bundle = load_dashboard_data(
            mode=st.session_state["data_mode"],
            uploaded_kaggle_bytes=st.session_state.get("uploaded_kaggle_bytes"),
        )

    # Sidebar controls & theme CSS injection
    controls = _render_sidebar(bundle)
    theme_mode = controls["theme_mode"]
    inject_theme_css(theme_mode)

    # Build human-readable active filter summary for top header
    y0, y1 = controls["year_range"]
    reg_txt = (
        "All regions"
        if len(controls["regions"]) == len(controls["all_regions"])
        else ", ".join(controls["regions"][:3]) + (f" +{len(controls['regions']) - 3} more" if len(controls["regions"]) > 3 else "")
    )
    crop_txt = (
        "All crops"
        if len(controls["crops"]) == len(controls["all_crops"])
        else ", ".join(controls["crops"][:3]) + (f" +{len(controls['crops']) - 3} more" if len(controls["crops"]) > 3 else "")
    )
    filter_summary = f"{reg_txt or 'None'} | {crop_txt or 'None'} | {y0}-{y1} | {', '.join(controls['seasons']) or 'No season'}"

    # Top Header & Banners
    if st.session_state.get("status_toast"):
        st.toast(st.session_state["status_toast"])
        st.success(st.session_state["status_toast"])
        st.session_state["status_toast"] = None

    render_top_header(bundle, filter_summary)
    if bundle.is_sample_mode:
        render_sample_data_banner()

    # Show friendly API fallback notices if in live mode and an upstream API timed out
    for notice in bundle.notices:
        render_friendly_error_banner(
            title=notice.get("title", "Data Source Notice"),
            message=notice.get("message", ""),
            likely_cause=notice.get("likely_cause", ""),
            next_step=notice.get("next_step", ""),
            technical_detail=notice.get("technical_detail", ""),
        )

    render_onboarding_and_tour()

    # Filter & apply active Data Quality cleaning choices
    raw_f_crop, f_weather, f_market = _apply_filters(
        bundle,
        selected_regions=controls["regions"],
        selected_crops=controls["crops"],
        year_range=controls["year_range"],
        selected_seasons=controls["seasons"],
    )
    std_crop = standardize_columns(raw_f_crop)
    cleaned_crop, _ = impute_missing_values(
        std_crop, strategy=st.session_state["imputation_strategy"]
    )
    if not cleaned_crop.empty and st.session_state["outlier_action"] != "keep":
        out_col = st.session_state["outlier_column"]
        if out_col in cleaned_crop.columns:
            cleaned_crop, _ = handle_outliers(
                cleaned_crop,
                column=out_col,
                action=st.session_state["outlier_action"],
                method=st.session_state["outlier_method"],
                iqr_multiplier=float(st.session_state["outlier_iqr_mult"]),
                z_threshold=float(st.session_state["outlier_z_thresh"]),
            )

    # Render all 9 tabs
    tabs = st.tabs(TAB_NAMES)

    with tabs[0]:
        _render_start_here_tab(
            controls["all_regions"],
            controls["all_crops"],
            controls["all_seasons"],
            controls["year_bounds"],
            cleaned_crop,
        )
    with tabs[1]:
        _render_overview_tab(cleaned_crop, f_weather, f_market, theme_mode)
    with tabs[2]:
        _render_crop_analysis_tab(cleaned_crop, f_weather, f_market, theme_mode)
    with tabs[3]:
        _render_weather_tab(cleaned_crop, f_weather, f_market, theme_mode)
    with tabs[4]:
        _render_market_prices_tab(cleaned_crop, f_weather, f_market, theme_mode)
    with tabs[5]:
        _render_data_quality_tab(std_crop, f_weather, f_market, theme_mode)
    with tabs[6]:
        _render_suitability_tab(
            bundle.crop_df,
            bundle.weather_monthly_df,
            bundle.market_monthly_df,
            controls["regions"],
            controls["crops"],
            controls["year_range"],
            theme_mode,
        )
    with tabs[7]:
        _render_data_export_tab(cleaned_crop, f_weather, f_market)
    with tabs[8]:
        _render_about_tab(bundle, cleaned_crop, f_weather, f_market)


if __name__ == "__main__":
    main()
