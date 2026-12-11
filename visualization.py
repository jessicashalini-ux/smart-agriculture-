"""Unified Plotly and Folium visualization builders with consistent agriculture theming.

Every chart shares a single theme layout (`apply_chart_theme`), colorblind-safe palette,
unit-formatted hover tooltips, descriptive titles, and clean accessibility-friendly design.
"""

from __future__ import annotations

from typing import Any

import folium
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from config import COLUMN_LABELS, COLUMN_UNITS, THEMES

MONTH_ABBR: list[str] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]


def get_theme(theme_mode: str = "light") -> dict[str, Any]:
    """Return the active theme color token dictionary."""
    return THEMES.get(theme_mode, THEMES["light"])


def apply_chart_theme(
    fig: go.Figure,
    theme_mode: str = "light",
    title: str | None = None,
    height: int = 420,
    show_legend: bool = True,
) -> go.Figure:
    """Apply the shared dashboard Plotly template, typography, margins, and colors.

    Args:
        fig: Plotly Figure to style.
        theme_mode: `"light"` or `"dark"`.
        title: Optional chart title displayed in clean left-aligned typography.
        height: Chart height in pixels.
        show_legend: Whether to display the unified horizontal legend.

    Returns:
        Styled Plotly Figure.
    """
    t = get_theme(theme_mode)
    fig.update_layout(
        title={
            "text": title or (fig.layout.title.text if fig.layout.title else ""),
            "x": 0.0,
            "xanchor": "left",
            "font": {"size": 16, "color": t["text"], "family": "Inter, Segoe UI, sans-serif"},
        },
        font={"family": "Inter, Segoe UI, sans-serif", "size": 12.5, "color": t["text"]},
        paper_bgcolor=t["surface"],
        plot_bgcolor=t["surface"],
        height=height,
        margin={"l": 56, "r": 24, "t": 58, "b": 48},
        showlegend=show_legend,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1.0,
            "bgcolor": "rgba(0,0,0,0)",
            "font": {"size": 11.5, "color": t["text_muted"]},
        },
        hoverlabel={
            "bgcolor": t["surface_alt"],
            "bordercolor": t["border"],
            "font": {"color": t["text"], "size": 12, "family": "Inter, Segoe UI, sans-serif"},
        },
        colorway=t["chart_palette"],
    )
    fig.update_xaxes(
        showgrid=False,
        linecolor=t["border"],
        tickfont={"color": t["text_muted"]},
        title_font={"color": t["text"], "size": 12.5},
        zeroline=False,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor=t["grid"],
        gridwidth=1,
        linecolor=t["border"],
        tickfont={"color": t["text_muted"]},
        title_font={"color": t["text"], "size": 12.5},
        zeroline=False,
    )
    return fig


def build_svg_sparkline(
    values: list[float],
    stroke_color: str,
    fill_color: str,
    width: int = 160,
    height: int = 38,
) -> str:
    """Render a crisp, accessible inline SVG sparkline for Overview KPI cards.

    Args:
        values: Ordered numeric sequence (e.g., yearly values).
        stroke_color: Line hex color.
        fill_color: Translucent area fill color.
        width: SVG width in pixels.
        height: SVG height in pixels.

    Returns:
        Inline HTML `<svg>` string.
    """
    clean = [float(v) for v in values if pd.notna(v)]
    if len(clean) < 2:
        return ""
    min_v = min(clean)
    max_v = max(clean)
    span = max(max_v - min_v, 1e-6)
    pad = 4.0
    xs = [pad + (i / (len(clean) - 1)) * (width - 2 * pad) for i in range(len(clean))]
    ys = [height - pad - ((v - min_v) / span) * (height - 2 * pad) for v in clean]

    points = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area_points = f"{xs[0]:.1f},{height - pad:.1f} {points} {xs[-1]:.1f},{height - pad:.1f}"
    last_x, last_y = xs[-1], ys[-1]

    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'role="img" aria-label="Multi-year trend sparkline" style="display:block;margin-top:6px;">'
        f'<polygon points="{area_points}" fill="{fill_color}" />'
        f'<polyline points="{points}" fill="none" stroke="{stroke_color}" '
        f'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" />'
        f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="3.2" fill="{stroke_color}" />'
        f"</svg>"
    )


# ---------------------------------------------------------------------------
# 1. Geographical Crop Distribution Map (Folium)
# ---------------------------------------------------------------------------
def create_folium_crop_map(
    crop_df: pd.DataFrame,
    theme_mode: str = "light",
) -> folium.Map:
    """Build an interactive Folium bubble map of regional crop production and average yield.

    Circle size represents total harvested production (tonnes) and color intensity represents
    average yield (tonnes/ha), with rich hover tooltips, popups, and an on-map legend.

    Args:
        crop_df: Filtered crop production DataFrame containing `lat`, `lon`, `region`.
        theme_mode: `"light"` or `"dark"`.

    Returns:
        Configured `folium.Map` ready to embed in Streamlit.
    """
    t = get_theme(theme_mode)
    agg = (
        crop_df.groupby(["region", "state", "lat", "lon", "soil_type"], as_index=False)
        .agg(
            total_prod=("production_tonnes", "sum"),
            avg_yield=("yield_t_ha", "mean"),
            avg_rain=("rainfall_mm", "mean"),
            avg_price=("price_inr_quintal", "mean"),
            top_crop=("crop", lambda s: s.value_counts().index[0] if len(s) else "N/A"),
        )
    )

    center_lat = float(agg["lat"].mean()) if not agg.empty else 21.1
    center_lon = float(agg["lon"].mean()) if not agg.empty else 78.9
    zoom = 5 if len(agg) > 1 else 7

    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom,
        tiles=t["folium_tiles"],
        control_scale=True,
    )

    if agg.empty:
        return m

    max_prod = max(float(agg["total_prod"].max()), 1.0)
    min_yield = float(agg["avg_yield"].min())
    max_yield = max(float(agg["avg_yield"].max()), min_yield + 0.1)

    # Accessible 4-step yield color scale (earth-amber to deep forest green)
    scale_colors = (
        ["#C98A2E", "#7CB342", "#2E7D32", "#1B5E20"]
        if theme_mode == "light"
        else ["#E8B752", "#9CCC65", "#66BB6A", "#2E7D32"]
    )

    for row in agg.itertuples(index=False):
        norm_y = (float(row.avg_yield) - min_yield) / (max_yield - min_yield)
        color_idx = min(len(scale_colors) - 1, int(norm_y * len(scale_colors)))
        fill_hex = scale_colors[color_idx]
        radius = 9.0 + 21.0 * np.sqrt(float(row.total_prod) / max_prod)

        tooltip_text = (
            f"<b>{row.region}</b> ({row.state})<br>"
            f"Total Production: {row.total_prod:,.0f} tonnes<br>"
            f"Avg Yield: {row.avg_yield:.2f} t/ha<br>"
            f"Avg Rainfall: {row.avg_rain:,.0f} mm"
        )
        popup_html = f"""
        <div style="font-family:Inter,Segoe UI,sans-serif;min-width:210px;line-height:1.45;">
            <div style="font-weight:700;font-size:14px;color:#1B5E20;margin-bottom:4px;">
                {row.region}, {row.state}
            </div>
            <div><b>Total Production:</b> {row.total_prod:,.0f} tonnes</div>
            <div><b>Average Yield:</b> {row.avg_yield:.2f} t/ha</div>
            <div><b>Average Rainfall:</b> {row.avg_rain:,.0f} mm</div>
            <div><b>Average Mandi Price:</b> ₹{row.avg_price:,.0f} / quintal</div>
            <div><b>Dominant Soil:</b> {row.soil_type}</div>
            <div><b>Frequent Crop:</b> {row.top_crop}</div>
        </div>
        """

        folium.CircleMarker(
            location=[float(row.lat), float(row.lon)],
            radius=float(radius),
            color=t["text"] if theme_mode == "dark" else "#FFFFFF",
            weight=1.8,
            fill=True,
            fill_color=fill_hex,
            fill_opacity=0.82,
            tooltip=folium.Tooltip(tooltip_text, sticky=True),
            popup=folium.Popup(popup_html, max_width=280),
        ).add_to(m)

    # Floating accessible legend box
    legend_bg = "rgba(255,255,255,0.94)" if theme_mode == "light" else "rgba(26,35,29,0.94)"
    legend_txt = t["text"]
    legend_border = t["border"]
    legend_html = f"""
    <div style="
        position: fixed; bottom: 18px; left: 18px; z-index: 9999;
        background: {legend_bg}; color: {legend_txt};
        border: 1px solid {legend_border}; border-radius: 8px;
        padding: 10px 12px; font-family: Inter, Segoe UI, sans-serif;
        font-size: 11.5px; box-shadow: 0 2px 8px rgba(0,0,0,0.14);
    ">
        <div style="font-weight:700;margin-bottom:6px;">Map Legend</div>
        <div style="margin-bottom:4px;"><b>Circle Size:</b> Total Production (tonnes)</div>
        <div style="margin-bottom:4px;"><b>Circle Color:</b> Average Yield (t/ha)</div>
        <div style="display:flex;align-items:center;gap:4px;margin-top:4px;">
            <span>Low ({min_yield:.1f})</span>
            <span style="display:inline-block;width:14px;height:10px;background:{scale_colors[0]};border-radius:2px;"></span>
            <span style="display:inline-block;width:14px;height:10px;background:{scale_colors[1]};border-radius:2px;"></span>
            <span style="display:inline-block;width:14px;height:10px;background:{scale_colors[2]};border-radius:2px;"></span>
            <span style="display:inline-block;width:14px;height:10px;background:{scale_colors[3]};border-radius:2px;"></span>
            <span>High ({max_yield:.1f})</span>
        </div>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
    return m


# ---------------------------------------------------------------------------
# 2. Crop Comparison Charts (Sorted Bar & Grouped Bar)
# ---------------------------------------------------------------------------
def create_crop_comparison_chart(
    crop_df: pd.DataFrame,
    metric: str = "yield_t_ha",
    group_by_season: bool = False,
    theme_mode: str = "light",
) -> go.Figure:
    """Create a sorted bar or grouped bar chart comparing crops by yield, production, or area.

    Args:
        crop_df: Filtered crop production DataFrame.
        metric: One of `"yield_t_ha"`, `"production_tonnes"`, or `"area_ha"`.
        group_by_season: If True, groups bars side-by-side by season (`Kharif`, `Rabi`, `Zaid`).
        theme_mode: `"light"` or `"dark"`.

    Returns:
        Styled Plotly Figure sorted by value descending.
    """
    t = get_theme(theme_mode)
    agg_fn = "mean" if metric == "yield_t_ha" else "sum"
    metric_label = COLUMN_LABELS.get(metric, metric)
    unit = COLUMN_UNITS.get(metric, "")

    totals = crop_df.groupby("crop", as_index=False)[metric].agg(agg_fn).sort_values(metric, ascending=False)
    crop_order = totals["crop"].tolist()

    if group_by_season:
        grouped = (
            crop_df.groupby(["crop", "season"], as_index=False)[metric]
            .agg(agg_fn)
        )
        fig = px.bar(
            grouped,
            x="crop",
            y=metric,
            color="season",
            barmode="group",
            category_orders={"crop": crop_order, "season": ["Kharif", "Rabi", "Zaid"]},
            color_discrete_sequence=t["chart_palette"],
            labels={"crop": "Crop", metric: metric_label, "season": "Growing Season"},
        )
        fig.update_traces(
            hovertemplate=f"<b>%{{x}}</b> (%{{fullData.name}})<br>{metric_label}: %{{y:,.2f}} {unit}<extra></extra>"
        )
        return apply_chart_theme(
            fig,
            theme_mode=theme_mode,
            title=f"Crop Comparison by {metric_label} Across Seasons",
            height=430,
            show_legend=True,
        )

    # Horizontal sorted bar chart (highest at top)
    totals_sorted = totals.sort_values(metric, ascending=True)
    fig = go.Figure(
        go.Bar(
            x=totals_sorted[metric],
            y=totals_sorted["crop"],
            orientation="h",
            marker_color=t["primary_mid"],
            text=[f"{v:,.2f}" if metric == "yield_t_ha" else f"{v:,.0f}" for v in totals_sorted[metric]],
            textposition="outside",
            textfont={"color": t["text"], "size": 11.5},
            hovertemplate=f"<b>%{{y}}</b><br>{metric_label}: %{{x:,.2f}} {unit}<extra></extra>",
        )
    )
    fig.update_xaxes(title_text=metric_label)
    fig.update_yaxes(title_text="", showgrid=False)
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=f"Crops Ranked by {metric_label} (Highest First)",
        height=max(340, 44 * len(totals_sorted) + 110),
        show_legend=False,
    )


def create_yield_vs_rainfall_scatter(
    crop_df: pd.DataFrame,
    theme_mode: str = "light",
) -> go.Figure:
    """Create a rainfall-vs-yield scatter plot colored by crop with formatted hover units."""
    t = get_theme(theme_mode)
    plot_df = crop_df.dropna(subset=["rainfall_mm", "yield_t_ha"]).copy()
    fig = px.scatter(
        plot_df,
        x="rainfall_mm",
        y="yield_t_ha",
        color="crop",
        hover_data={
            "region": True,
            "year": True,
            "season": True,
            "temperature_c": ":.1f",
            "rainfall_mm": ":.0f",
            "yield_t_ha": ":.2f",
        },
        color_discrete_sequence=t["chart_palette"],
        labels={
            "rainfall_mm": "Seasonal Rainfall (mm)",
            "yield_t_ha": "Crop Yield (tonnes/ha)",
            "crop": "Crop",
            "temperature_c": "Temp (°C)",
        },
        opacity=0.82,
    )
    fig.update_traces(marker={"size": 9, "line": {"width": 0.7, "color": t["surface"]}})
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title="How Seasonal Rainfall Relates to Crop Yield",
        height=420,
        show_legend=True,
    )


# ---------------------------------------------------------------------------
# 3. Correlation Heatmap, PCA Scatter & Pairplot Matrix
# ---------------------------------------------------------------------------
def create_correlation_heatmap(
    corr_matrix: pd.DataFrame,
    theme_mode: str = "light",
) -> go.Figure:
    """Render an annotated Pearson correlation matrix heatmap with plain-language axis labels."""
    t = get_theme(theme_mode)
    labels = [COLUMN_LABELS.get(c, c).split(" (")[0] for c in corr_matrix.columns]
    z_vals = corr_matrix.to_numpy(dtype=float)

    fig = go.Figure(
        go.Heatmap(
            z=z_vals,
            x=labels,
            y=labels,
            zmin=-1.0,
            zmax=1.0,
            colorscale=t["heatmap_corr"],
            text=np.round(z_vals, 2),
            texttemplate="%{text:.2f}",
            textfont={"size": 11},
            colorbar={"title": {"text": "Correlation (r)", "side": "right"}},
            hovertemplate="<b>%{x}</b> vs <b>%{y}</b><br>Correlation r = %{z:+.2f}<extra></extra>",
        )
    )
    fig.update_xaxes(tickangle=-30, showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title="How Weather, Soil & Yield Move Together (Correlation Matrix)",
        height=470,
        show_legend=False,
    )


def create_pca_scatter(
    scores_df: pd.DataFrame,
    explained_var_pct: list[float],
    color_by: str = "crop",
    theme_mode: str = "light",
) -> go.Figure:
    """Create a 2D PCA pattern-summary scatter plot with variance-explained axis labels."""
    t = get_theme(theme_mode)
    pc1_pct = explained_var_pct[0] if len(explained_var_pct) > 0 else 0.0
    pc2_pct = explained_var_pct[1] if len(explained_var_pct) > 1 else 0.0
    color_col = color_by if color_by in scores_df.columns else None

    fig = px.scatter(
        scores_df,
        x="PC1",
        y="PC2" if "PC2" in scores_df.columns else "PC1",
        color=color_col,
        hover_data=[c for c in ("region", "crop", "season", "year") if c in scores_df.columns],
        color_discrete_sequence=t["chart_palette"],
        labels={
            "PC1": f"Main Pattern 1 (PC1 — {pc1_pct:.1f}% of variation)",
            "PC2": f"Main Pattern 2 (PC2 — {pc2_pct:.1f}% of variation)",
        },
        opacity=0.82,
    )
    fig.update_traces(marker={"size": 8.5, "line": {"width": 0.6, "color": t["surface"]}})
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title="Multi-Variable Pattern Map (Principal Component Analysis — PCA)",
        height=440,
        show_legend=True,
    )


def create_pairplot_matrix(
    df: pd.DataFrame,
    columns: list[str],
    theme_mode: str = "light",
) -> go.Figure:
    """Create a compact interactive scatter-plot matrix (pairplot) of key numeric indicators."""
    t = get_theme(theme_mode)
    valid_cols = [c for c in columns if c in df.columns][:4]
    plot_df = df.dropna(subset=valid_cols).copy()
    if len(plot_df) > 400:
        plot_df = plot_df.sample(400, random_state=42)

    labels = {c: COLUMN_LABELS.get(c, c).split(" (")[0] for c in valid_cols}
    fig = px.scatter_matrix(
        plot_df,
        dimensions=valid_cols,
        color="season" if "season" in plot_df.columns else None,
        labels=labels,
        color_discrete_sequence=t["chart_palette"],
        opacity=0.68,
    )
    fig.update_traces(diagonal_visible=False, marker={"size": 5})
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title="Pairwise Comparison Grid (Environmental Factors vs Yield)",
        height=560,
        show_legend=True,
    )


# ---------------------------------------------------------------------------
# 4. Rainfall Heatmap & Weather Time-Series Decomposition
# ---------------------------------------------------------------------------
def create_rainfall_heatmap(
    weather_df: pd.DataFrame,
    view_mode: str = "Month vs Year",
    theme_mode: str = "light",
) -> go.Figure:
    """Create a rainfall heatmap (Month vs Year OR Region vs Month) with scale labeled in mm.

    Args:
        weather_df: Filtered monthly weather DataFrame.
        view_mode: `"Month vs Year"` or `"Region vs Month"`.
        theme_mode: `"light"` or `"dark"`.

    Returns:
        Styled Plotly Heatmap Figure.
    """
    t = get_theme(theme_mode)

    if view_mode == "Region vs Month":
        pivot = (
            weather_df.pivot_table(
                index="region", columns="month", values="rainfall_mm", aggfunc="mean"
            )
            .reindex(columns=list(range(1, 13)))
            .fillna(0.0)
        )
        x_labels = MONTH_ABBR
        y_labels = pivot.index.tolist()
        title = "Average Monthly Rainfall by Region (mm)"
        y_title = "Region / District"
    else:
        pivot = (
            weather_df.pivot_table(
                index="year", columns="month", values="rainfall_mm", aggfunc="mean"
            )
            .reindex(columns=list(range(1, 13)))
            .fillna(0.0)
        )
        x_labels = MONTH_ABBR
        y_labels = [str(y) for y in pivot.index.tolist()]
        title = "Monthly Rainfall Pattern Across Years (mm)"
        y_title = "Year"

    z_vals = np.round(pivot.to_numpy(dtype=float), 0)
    fig = go.Figure(
        go.Heatmap(
            z=z_vals,
            x=x_labels,
            y=y_labels,
            colorscale=t["heatmap_rainfall"],
            text=z_vals,
            texttemplate="%{text:.0f}",
            textfont={"size": 10.5},
            colorbar={"title": {"text": "Rainfall (mm)", "side": "right"}},
            hovertemplate="<b>%{y} — %{x}</b><br>Rainfall: %{z:,.0f} mm<extra></extra>",
        )
    )
    fig.update_xaxes(title_text="Month of Year", showgrid=False)
    fig.update_yaxes(title_text=y_title, showgrid=False, type="category")
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=title,
        height=max(360, 34 * len(y_labels) + 120),
        show_legend=False,
    )


def create_seasonal_weather_chart(
    seasonal_df: pd.DataFrame,
    value_col: str = "rainfall_mm",
    theme_mode: str = "light",
) -> go.Figure:
    """Plot seasonal (Kharif, Rabi, Zaid) aggregated rainfall or temperature across years."""
    t = get_theme(theme_mode)
    label = COLUMN_LABELS.get(value_col, value_col)
    unit = COLUMN_UNITS.get(value_col, "")

    fig = px.bar(
        seasonal_df,
        x="year",
        y=value_col,
        color="season",
        barmode="group",
        category_orders={"season": ["Kharif", "Rabi", "Zaid"]},
        color_discrete_sequence=t["chart_palette"],
        labels={"year": "Year", value_col: label, "season": "Growing Season"},
    )
    fig.update_traces(
        hovertemplate=f"<b>%{{x}} (%{{fullData.name}})</b><br>{label}: %{{y:,.1f}} {unit}<extra></extra>"
    )
    fig.update_xaxes(dtick=1)
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=f"Seasonal Comparison: {label} (Kharif, Rabi & Zaid)",
        height=400,
        show_legend=True,
    )


def create_decomposition_chart(
    components_df: pd.DataFrame,
    value_col: str = "rainfall_mm",
    theme_mode: str = "light",
) -> go.Figure:
    """Plot the 4 components of additive seasonal decomposition in clear stacked panels."""
    t = get_theme(theme_mode)
    label = COLUMN_LABELS.get(value_col, value_col)
    unit = COLUMN_UNITS.get(value_col, "")

    fig = make_subplots(
        rows=4,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        subplot_titles=(
            f"1. Actual Recorded Values (Observed — {unit})",
            f"2. Long-Term Direction (Trend — {unit})",
            f"3. Repeating Yearly Rhythm (Seasonal Pattern — {unit})",
            f"4. Unexpected Surprises (Residual Noise — {unit})",
        ),
    )

    series_specs = [
        ("observed", t["primary_mid"], "Actual"),
        ("trend", t["accent_terracotta"], "Long-Term Trend"),
        ("seasonal", t["accent_water"], "Seasonal Cycle"),
        ("residual", t["accent_ochre"], "Surprise Residual"),
    ]
    for row_idx, (col_name, color, name) in enumerate(series_specs, start=1):
        fig.add_trace(
            go.Scatter(
                x=components_df["date"],
                y=components_df[col_name],
                mode="lines",
                name=name,
                line={"color": color, "width": 2.1},
                hovertemplate=f"<b>%{{x|%b %Y}}</b><br>{name}: %{{y:,.2f}} {unit}<extra></extra>",
            ),
            row=row_idx,
            col=1,
        )

    fig = apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=f"Seasonal Pattern Breakdown (Seasonal Decomposition) — {label}",
        height=640,
        show_legend=False,
    )
    for annotation in fig.layout.annotations:
        annotation.font.size = 12.5
        annotation.font.color = t["text"]
    return fig


# ---------------------------------------------------------------------------
# 5. Market Price Trends (Moving Averages + Shaded Seasonal Harvest Windows)
# ---------------------------------------------------------------------------
def create_market_price_trend_chart(
    monthly_df: pd.DataFrame,
    ma_window: int = 3,
    harvest_months: list[int] | None = None,
    crop_label: str = "Selected Crops",
    theme_mode: str = "light",
) -> go.Figure:
    """Plot monthly mandi prices with a moving average line and shaded harvest windows.

    Args:
        monthly_df: Monthly aggregated price DataFrame with `date`, `price_inr_quintal`, `moving_avg`.
        ma_window: Moving average window size in months.
        harvest_months: Calendar month numbers (1-12) to shade as harvest windows.
        crop_label: Descriptive crop label for the chart title.
        theme_mode: `"light"` or `"dark"`.

    Returns:
        Styled Plotly Figure.
    """
    t = get_theme(theme_mode)
    fig = go.Figure()

    # Shaded seasonal harvest windows for every year present
    if harvest_months and not monthly_df.empty:
        h_start = min(harvest_months)
        h_end = max(harvest_months)
        shade_color = "rgba(184, 125, 20, 0.14)" if theme_mode == "light" else "rgba(232, 183, 82, 0.14)"
        years = sorted(monthly_df["year"].unique().astype(int).tolist())
        for idx, yr in enumerate(years):
            x0 = pd.Timestamp(year=yr, month=h_start, day=1)
            x1 = pd.Timestamp(year=yr, month=h_end, day=28)
            fig.add_vrect(
                x0=x0,
                x1=x1,
                fillcolor=shade_color,
                line_width=0,
                layer="below",
                annotation_text="Harvest" if idx == len(years) - 1 else None,
                annotation_position="top left",
                annotation_font={"size": 10, "color": t["accent_ochre"]},
            )

    fig.add_trace(
        go.Scatter(
            x=monthly_df["date"],
            y=monthly_df["price_inr_quintal"],
            mode="lines",
            name="Actual Monthly Mandi Price",
            line={"color": t["accent_water"], "width": 1.7},
            opacity=0.75,
            hovertemplate="<b>%{x|%b %Y}</b><br>Monthly Price: ₹%{y:,.0f} / quintal<extra></extra>",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=monthly_df["date"],
            y=monthly_df["moving_avg"],
            mode="lines",
            name=f"Smoothed Trend ({ma_window}-Month Moving Average)",
            line={"color": t["primary_mid"], "width": 3.0},
            hovertemplate=f"<b>%{{x|%b %Y}}</b><br>{ma_window}-Mo Average: ₹%{{y:,.0f}} / quintal<extra></extra>",
        )
    )
    fig.update_xaxes(title_text="Month & Year")
    fig.update_yaxes(title_text="Wholesale Price (INR / quintal)", tickprefix="₹")
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=f"Market Price Trend & Harvest Windows — {crop_label}",
        height=440,
        show_legend=True,
    )


def create_monthly_seasonality_price_chart(
    market_df: pd.DataFrame,
    theme_mode: str = "light",
) -> go.Figure:
    """Bar chart of average mandi price by calendar month highlighting peak & dip months."""
    t = get_theme(theme_mode)
    by_m = (
        market_df.groupby("month", as_index=False)["price_inr_quintal"]
        .mean()
        .sort_values("month")
    )
    by_m["month_name"] = by_m["month"].map(lambda m: MONTH_ABBR[int(m) - 1])
    max_val = float(by_m["price_inr_quintal"].max())
    min_val = float(by_m["price_inr_quintal"].min())

    bar_colors = []
    for v in by_m["price_inr_quintal"]:
        if abs(float(v) - max_val) < 1e-6:
            bar_colors.append(t["primary_mid"])
        elif abs(float(v) - min_val) < 1e-6:
            bar_colors.append(t["accent_terracotta"])
        else:
            bar_colors.append(t["accent_water"])

    fig = go.Figure(
        go.Bar(
            x=by_m["month_name"],
            y=by_m["price_inr_quintal"],
            marker_color=bar_colors,
            text=[f"₹{v:,.0f}" for v in by_m["price_inr_quintal"]],
            textposition="outside",
            textfont={"size": 10.5, "color": t["text"]},
            hovertemplate="<b>%{x}</b><br>Typical Price: ₹%{y:,.0f} / quintal<extra></extra>",
        )
    )
    fig.update_xaxes(title_text="Calendar Month (Green = Typical Peak, Terracotta = Typical Low)")
    fig.update_yaxes(title_text="Average Price (INR / quintal)", tickprefix="₹")
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title="When Do Prices Usually Peak? (Average Price by Month)",
        height=390,
        show_legend=False,
    )


# ---------------------------------------------------------------------------
# 6. Data Quality Charts (Missingness & Outliers)
# ---------------------------------------------------------------------------
def create_missing_values_chart(
    missing_summary: pd.DataFrame,
    theme_mode: str = "light",
) -> go.Figure:
    """Horizontal bar chart showing percentage of missing records per column."""
    t = get_theme(theme_mode)
    plot_df = missing_summary.sort_values("missing_pct", ascending=True)
    colors = [
        t["primary_mid"] if p == 0 else (t["accent_ochre"] if p < 5 else t["negative"])
        for p in plot_df["missing_pct"]
    ]
    fig = go.Figure(
        go.Bar(
            x=plot_df["missing_pct"],
            y=plot_df["friendly_name"],
            orientation="h",
            marker_color=colors,
            text=[f"{p:.1f}% ({c})" for p, c in zip(plot_df["missing_pct"], plot_df["missing_count"])],
            textposition="outside",
            textfont={"size": 11, "color": t["text"]},
            hovertemplate="<b>%{y}</b><br>Missing: %{x:.2f}%<extra></extra>",
        )
    )
    max_x = max(10.0, float(plot_df["missing_pct"].max()) * 1.25) if not plot_df.empty else 10.0
    fig.update_xaxes(title_text="Missing Data (%)", range=[0, min(105.0, max_x)])
    fig.update_yaxes(title_text="", showgrid=False)
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title="Data Completeness Check (Missing Percentage per Measurement)",
        height=max(340, 28 * len(plot_df) + 95),
        show_legend=False,
    )


def create_outlier_chart(
    annotated_df: pd.DataFrame,
    column: str,
    summary: dict[str, Any],
    theme_mode: str = "light",
) -> go.Figure:
    """Plot normal vs flagged unusual values with normal-range fence lines."""
    t = get_theme(theme_mode)
    label = COLUMN_LABELS.get(column, column)
    unit = COLUMN_UNITS.get(column, "")

    work = annotated_df.dropna(subset=[column]).reset_index(drop=True)
    normal = work[~work["is_outlier"]]
    flagged = work[work["is_outlier"]]

    fig = go.Figure()

    lower = summary.get("lower_bound")
    upper = summary.get("upper_bound")
    if pd.notna(lower) and pd.notna(upper):
        shade = "rgba(46, 125, 50, 0.08)" if theme_mode == "light" else "rgba(102, 187, 106, 0.10)"
        fig.add_hrect(y0=max(0.0, float(lower)) if column != "temperature_c" else float(lower), y1=float(upper), fillcolor=shade, line_width=0)
        fig.add_hline(
            y=float(upper),
            line_dash="dash",
            line_color=t["accent_ochre"],
            annotation_text=f"Upper normal fence ({upper:,.1f})",
            annotation_font={"size": 11, "color": t["accent_ochre"]},
        )
        if float(lower) > 0 or column == "temperature_c":
            fig.add_hline(
                y=float(lower),
                line_dash="dash",
                line_color=t["accent_ochre"],
                annotation_text=f"Lower normal fence ({lower:,.1f})",
                annotation_position="bottom right",
                annotation_font={"size": 11, "color": t["accent_ochre"]},
            )

    fig.add_trace(
        go.Scatter(
            x=normal.index,
            y=normal[column],
            mode="markers",
            name="Typical Value",
            marker={"color": t["primary_mid"], "size": 7, "opacity": 0.72},
            customdata=np.stack(
                [normal["region"], normal["crop"], normal["year"]], axis=-1
            )
            if {"region", "crop", "year"}.issubset(normal.columns) and len(normal)
            else None,
            hovertemplate=(
                f"<b>%{{customdata[0]}} — %{{customdata[1]}} (%{{customdata[2]}})</b><br>"
                f"{label}: %{{y:,.2f}} {unit}<extra></extra>"
                if len(normal)
                else f"{label}: %{{y:,.2f}} {unit}<extra></extra>"
            ),
        )
    )
    if not flagged.empty:
        fig.add_trace(
            go.Scatter(
                x=flagged.index,
                y=flagged[column],
                mode="markers",
                name="Flagged Unusual Value (Outlier)",
                marker={
                    "color": t["accent_terracotta"],
                    "size": 11,
                    "symbol": "diamond",
                    "line": {"width": 1.2, "color": t["text"]},
                },
                customdata=np.stack(
                    [flagged["region"], flagged["crop"], flagged["year"], flagged["z_score"]], axis=-1
                )
                if {"region", "crop", "year", "z_score"}.issubset(flagged.columns)
                else None,
                hovertemplate=(
                    f"<b>OUTLIER: %{{customdata[0]}} — %{{customdata[1]}} (%{{customdata[2]}})</b><br>"
                    f"{label}: %{{y:,.2f}} {unit}<br>Z-score: %{{customdata[3]:+.2f}}<extra></extra>"
                ),
            )
        )

    fig.update_xaxes(title_text="Record Sequence")
    fig.update_yaxes(title_text=label)
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=f"Unusual Value Detection ({summary.get('method', 'iqr').upper()}) — {label}",
        height=410,
        show_legend=True,
    )


# ---------------------------------------------------------------------------
# 7. Crop Suitability Ranking & Factor Breakdown Charts
# ---------------------------------------------------------------------------
def create_suitability_bar_chart(
    ranked_df: pd.DataFrame,
    theme_mode: str = "light",
) -> go.Figure:
    """Horizontal sorted bar chart of 0-100 crop suitability scores for a region."""
    t = get_theme(theme_mode)
    plot_df = ranked_df.sort_values("suitability_score", ascending=True)
    colors = [
        t["primary_mid"] if s >= 80 else (t["accent_water"] if s >= 65 else (t["accent_ochre"] if s >= 50 else t["accent_terracotta"]))
        for s in plot_df["suitability_score"]
    ]
    fig = go.Figure(
        go.Bar(
            x=plot_df["suitability_score"],
            y=plot_df["crop"],
            orientation="h",
            marker_color=colors,
            text=[f"{s:.1f} ({tier})" for s, tier in zip(plot_df["suitability_score"], plot_df["suitability_tier"])],
            textposition="outside",
            textfont={"size": 11.5, "color": t["text"]},
            hovertemplate="<b>%{y}</b><br>Suitability Score: %{x:.1f} / 100<extra></extra>",
        )
    )
    fig.add_vline(x=65, line_dash="dot", line_color=t["text_muted"], annotation_text="Good Fit (65+)", annotation_font={"size": 10.5, "color": t["text_muted"]})
    fig.update_xaxes(title_text="Overall Suitability Score (0 to 100)", range=[0, 118])
    fig.update_yaxes(title_text="", showgrid=False)
    region_name = str(plot_df["region"].iloc[0]) if not plot_df.empty else "Selected Region"
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=f"Crop Suitability Ranking for {region_name}",
        height=max(350, 44 * len(plot_df) + 100),
        show_legend=False,
    )


def create_suitability_breakdown_chart(
    explanation: dict[str, Any],
    theme_mode: str = "light",
) -> go.Figure:
    """Create a clear factor-contribution chart answering 'Why is this crop ranked here?'."""
    t = get_theme(theme_mode)
    factors = explanation.get("factors", [])
    labels = [f["factor_label"] for f in factors]
    raw_scores = [f["raw_score"] for f in factors]
    weighted_pts = [f["weighted_points"] for f in factors]
    weights = [f["weight_pct"] for f in factors]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            name="Factor Sub-Score (out of 100)",
            x=labels,
            y=raw_scores,
            marker_color=t["surface_alt"],
            marker_line_color=t["border"],
            marker_line_width=1.2,
            text=[f"{r:.0f}/100" for r in raw_scores],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Sub-Score: %{y:.1f} / 100<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            name="Weighted Points Added to Final Score",
            x=labels,
            y=weighted_pts,
            marker_color=t["primary_mid"],
            text=[f"+{p:.1f} pts ({w:.0f}% wt)" for p, w in zip(weighted_pts, weights)],
            textposition="inside",
            insidetextfont={"color": "#FFFFFF", "size": 11},
            hovertemplate="<b>%{x}</b><br>Weighted Points Added: +%{y:.1f}<extra></extra>",
        )
    )
    fig.update_layout(barmode="overlay")
    fig.update_yaxes(title_text="Score / Points Contributed", range=[0, 114])
    return apply_chart_theme(
        fig,
        theme_mode=theme_mode,
        title=f"Score Breakdown: Why {explanation.get('crop', '')} Scored {explanation.get('suitability_score', 0):.1f}/100",
        height=370,
        show_legend=True,
    )
