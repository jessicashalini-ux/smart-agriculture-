"""Reusable Streamlit UI components: CSS theme engine, KPI cards, banners, onboarding, and tooltips.

All components respect the active Light/Dark theme from `config.THEMES`, maintain high
text contrast, avoid technical jargon, and stack cleanly on narrow screens.
"""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import streamlit as st

from config import APP_NAME, APP_SUBTITLE, APP_VERSION, THEMES, UI_STRINGS
from data_loader import DataBundle
from explanations import get_tab_guide, search_glossary
from visualization import build_svg_sparkline


def inject_theme_css(theme_mode: str = "light") -> None:
    """Inject responsive Light/Dark mode CSS variables and clean typography into Streamlit.

    Args:
        theme_mode: `"light"` or `"dark"`.
    """
    t = THEMES.get(theme_mode, THEMES["light"])
    css = f"""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        :root {{
            --agri-primary: {t["primary"]};
            --agri-primary-mid: {t["primary_mid"]};
            --agri-primary-soft: {t["primary_soft"]};
            --agri-terracotta: {t["accent_terracotta"]};
            --agri-ochre: {t["accent_ochre"]};
            --agri-bg: {t["bg"]};
            --agri-surface: {t["surface"]};
            --agri-surface-alt: {t["surface_alt"]};
            --agri-text: {t["text"]};
            --agri-muted: {t["text_muted"]};
            --agri-border: {t["border"]};
            --agri-pos: {t["positive"]};
            --agri-neg: {t["negative"]};
            --agri-warn-bg: {t["warning_bg"]};
            --agri-info-bg: {t["info_bg"]};
            --agri-err-bg: {t["error_bg"]};
        }}

        html, body, [class*="stApp"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background-color: var(--agri-bg) !important;
            color: var(--agri-text) !important;
            line-height: 1.6;
        }}

        /* Sidebar surface & contrast (avoid overriding BaseWeb multiselect pills/buttons) */
        section[data-testid="stSidebar"] {{
            background-color: var(--agri-surface-alt) !important;
            border-right: 1px solid var(--agri-border);
        }}
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] p,
        section[data-testid="stSidebar"] h1,
        section[data-testid="stSidebar"] h2,
        section[data-testid="stSidebar"] h3,
        section[data-testid="stSidebar"] h4 {{
            color: var(--agri-text);
        }}

        /* Main content container breathing room */
        .block-container {{
            padding-top: 1.4rem !important;
            padding-bottom: 2.5rem !important;
            max-width: 1320px;
        }}

        /* Headings */
        h1, h2, h3, h4 {{
            color: var(--agri-text) !important;
            letter-spacing: -0.01em;
        }}

        /* Top Dashboard Header */
        .agri-header {{
            background: var(--agri-surface);
            border: 1px solid var(--agri-border);
            border-left: 5px solid var(--agri-primary);
            border-radius: 12px;
            padding: 1.05rem 1.35rem;
            margin-bottom: 1rem;
            box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
        }}
        .agri-header-top {{
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: flex-start;
            gap: 0.75rem;
        }}
        .agri-title {{
            font-size: 1.55rem;
            font-weight: 700;
            color: var(--agri-primary);
            margin: 0;
            line-height: 1.25;
        }}
        .agri-subtitle {{
            font-size: 0.93rem;
            color: var(--agri-muted);
            margin: 0.25rem 0 0 0;
        }}
        .agri-meta-row {{
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.5rem;
            margin-top: 0.7rem;
            font-size: 0.82rem;
        }}
        .agri-pill {{
            display: inline-flex;
            align-items: center;
            gap: 0.35rem;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            font-weight: 600;
            font-size: 0.78rem;
            border: 1px solid var(--agri-border);
            background: var(--agri-surface-alt);
            color: var(--agri-text);
        }}
        .agri-pill-live {{
            background: var(--agri-primary-soft);
            color: var(--agri-primary);
            border-color: var(--agri-primary-mid);
        }}
        .agri-pill-sample {{
            background: var(--agri-warn-bg);
            color: var(--agri-text);
            border-color: var(--agri-ochre);
        }}

        /* Sample Data & Onboarding Banners */
        .agri-banner {{
            border-radius: 10px;
            padding: 0.85rem 1.1rem;
            margin-bottom: 0.95rem;
            border: 1px solid var(--agri-border);
            font-size: 0.92rem;
        }}
        .agri-banner-sample {{
            background: var(--agri-warn-bg);
            border-left: 4px solid var(--agri-ochre);
            color: var(--agri-text);
        }}
        .agri-banner-welcome {{
            background: var(--agri-info-bg);
            border-left: 4px solid var(--agri-primary);
            color: var(--agri-text);
        }}
        .agri-banner-error {{
            background: var(--agri-err-bg);
            border-left: 4px solid var(--agri-neg);
            color: var(--agri-text);
        }}

        /* Tab Intro ("What am I looking at?") */
        .agri-tab-intro {{
            background: var(--agri-surface);
            border: 1px solid var(--agri-border);
            border-radius: 10px;
            padding: 0.9rem 1.15rem;
            margin-bottom: 0.85rem;
        }}
        .agri-tab-intro-label {{
            font-size: 0.78rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--agri-primary);
            margin-bottom: 0.25rem;
        }}
        .agri-tab-intro-body {{
            font-size: 0.94rem;
            color: var(--agri-text);
            margin: 0;
        }}

        /* Insight Strip above main charts */
        .agri-insight-box {{
            background: var(--agri-primary-soft);
            border-left: 4px solid var(--agri-primary-mid);
            border-radius: 8px;
            padding: 0.75rem 1rem;
            margin: 0.5rem 0 0.9rem 0;
            font-size: 0.92rem;
            color: var(--agri-text);
        }}
        .agri-insight-box ul {{
            margin: 0.25rem 0 0 1.1rem;
            padding: 0;
        }}
        .agri-insight-box li {{
            margin-bottom: 0.22rem;
        }}

        /* KPI Cards */
        .agri-kpi-card {{
            background: var(--agri-surface);
            border: 1px solid var(--agri-border);
            border-radius: 12px;
            padding: 1rem 1.1rem;
            height: 100%;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }}
        .agri-kpi-label {{
            font-size: 0.84rem;
            font-weight: 600;
            color: var(--agri-muted);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .agri-kpi-value {{
            font-size: 1.65rem;
            font-weight: 700;
            color: var(--agri-text);
            margin: 0.3rem 0 0.15rem 0;
            line-height: 1.15;
        }}
        .agri-kpi-unit {{
            font-size: 0.85rem;
            font-weight: 500;
            color: var(--agri-muted);
            margin-left: 4px;
        }}
        .agri-kpi-delta {{
            font-size: 0.82rem;
            font-weight: 600;
            margin-bottom: 0.2rem;
        }}
        .agri-delta-pos {{ color: var(--agri-pos); }}
        .agri-delta-neg {{ color: var(--agri-neg); }}
        .agri-delta-neu {{ color: var(--agri-muted); }}
        .agri-kpi-caption {{
            font-size: 0.80rem;
            color: var(--agri-muted);
            margin-top: 0.45rem;
            line-height: 1.38;
        }}

        /* Step cards on Start Here tab */
        .agri-step-card {{
            background: var(--agri-surface);
            border: 1px solid var(--agri-border);
            border-top: 4px solid var(--agri-primary-mid);
            border-radius: 10px;
            padding: 1rem 1.1rem;
            height: 100%;
        }}
        .agri-step-num {{
            display: inline-block;
            background: var(--agri-primary);
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.78rem;
            padding: 0.15rem 0.55rem;
            border-radius: 999px;
            margin-bottom: 0.45rem;
        }}

        /* Tabs styling */
        button[data-baseweb="tab"] {{
            font-weight: 600 !important;
            color: var(--agri-muted) !important;
        }}
        button[data-baseweb="tab"][aria-selected="true"] {{
            color: var(--agri-primary) !important;
            border-bottom-color: var(--agri-primary) !important;
        }}

        /* Expander & DataFrames dark-mode contrast safety */
        div[data-testid="stExpander"] {{
            background: var(--agri-surface);
            border: 1px solid var(--agri-border);
            border-radius: 10px;
        }}

        /* Responsive stacking on smaller viewports */
        @media (max-width: 768px) {{
            .agri-title {{ font-size: 1.25rem; }}
            .agri-kpi-value {{ font-size: 1.38rem; }}
            .block-container {{ padding-left: 0.8rem !important; padding-right: 0.8rem !important; }}
        }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)


def render_top_header(
    bundle: DataBundle,
    active_filter_summary: str,
) -> None:
    """Render the persistent top dashboard header with status pills and last-updated timestamp."""
    status_pills: list[str] = []
    if bundle.is_sample_mode:
        status_pills.append('<span class="agri-pill agri-pill-sample">Mode: Offline Sample Data</span>')
    else:
        status_pills.append('<span class="agri-pill agri-pill-live">Mode: Live APIs / Local CSVs</span>')

    for src in bundle.source_statuses:
        pill_cls = "agri-pill-live" if src.mode in ("Live API", "Local CSV", "Uploaded CSV") else "agri-pill"
        status_pills.append(
            f'<span class="agri-pill {pill_cls}" title="{html.escape(src.message)}">'
            f'{html.escape(src.name)}: {html.escape(src.mode)}</span>'
        )

    pills_html = "".join(status_pills)
    st.markdown(
        f"""
        <div class="agri-header">
            <div class="agri-header-top">
                <div>
                    <div class="agri-title">{html.escape(APP_NAME)}</div>
                    <p class="agri-subtitle">{html.escape(APP_SUBTITLE)}</p>
                </div>
                <div style="text-align:right;font-size:0.80rem;color:var(--agri-muted);">
                    <div><strong>Last updated:</strong> {html.escape(bundle.last_updated)}</div>
                    <div>Version {html.escape(APP_VERSION)}</div>
                </div>
            </div>
            <div class="agri-meta-row">
                {pills_html}
            </div>
            <div style="margin-top:0.55rem;font-size:0.83rem;color:var(--agri-muted);">
                <strong>Active view:</strong> {html.escape(active_filter_summary)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sample_data_banner() -> None:
    """Display a clear, friendly notice whenever built-in sample data is active."""
    st.markdown(
        f'<div class="agri-banner agri-banner-sample">'
        f'<strong>Demo / Offline Sample Data Active:</strong> {html.escape(UI_STRINGS["sample_banner"])}'
        f"</div>",
        unsafe_allow_html=True,
    )


def render_onboarding_and_tour() -> None:
    """Render first-visit dismissible welcome card and optional 4-step interactive tour."""
    if "onboarding_dismissed" not in st.session_state:
        st.session_state["onboarding_dismissed"] = False
    if "tour_active" not in st.session_state:
        st.session_state["tour_active"] = False
    if "tour_step" not in st.session_state:
        st.session_state["tour_step"] = 0

    if not st.session_state["onboarding_dismissed"] and not st.session_state["tour_active"]:
        st.markdown(
            """
            <div class="agri-banner agri-banner-welcome">
                <strong>Welcome! First time here?</strong>
                This dashboard turns crop harvests, weather records, soil profiles, and mandi market prices
                into clear, everyday answers — no statistics background needed.
            </div>
            """,
            unsafe_allow_html=True,
        )
        c1, c2, _ = st.columns([1.4, 1.1, 4.5])
        with c1:
            if st.button("Take a quick tour (4 steps)", key="btn_start_tour", type="primary"):
                st.session_state["tour_active"] = True
                st.session_state["tour_step"] = 0
                st.rerun()
        with c2:
            if st.button("Dismiss welcome", key="btn_dismiss_welcome"):
                st.session_state["onboarding_dismissed"] = True
                st.rerun()

    if st.session_state["tour_active"]:
        steps = UI_STRINGS["tour_steps"]
        idx = max(0, min(int(st.session_state["tour_step"]), len(steps) - 1))
        step = steps[idx]

        st.markdown(
            f"""
            <div class="agri-banner agri-banner-welcome">
                <div style="font-weight:700;font-size:1.0rem;margin-bottom:0.25rem;">
                    Quick Tour — {html.escape(step["title"])}
                </div>
                <div>{html.escape(step["body"])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        t1, t2, t3, _ = st.columns([1, 1, 1.1, 4])
        with t1:
            if idx > 0 and st.button("Previous", key="tour_prev"):
                st.session_state["tour_step"] = idx - 1
                st.rerun()
        with t2:
            if idx < len(steps) - 1:
                if st.button("Next step", key="tour_next", type="primary"):
                    st.session_state["tour_step"] = idx + 1
                    st.rerun()
            else:
                if st.button("Finish tour", key="tour_finish", type="primary"):
                    st.session_state["tour_active"] = False
                    st.session_state["onboarding_dismissed"] = True
                    st.rerun()
        with t3:
            if st.button("Close tour", key="tour_close"):
                st.session_state["tour_active"] = False
                st.session_state["onboarding_dismissed"] = True
                st.rerun()


def render_tab_intro(
    tab_key: str,
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
) -> None:
    """Render the mandatory 'What am I looking at?' summary and worked 'How to read this chart' guide."""
    guide = get_tab_guide(tab_key, crop_df, weather_df, market_df)
    st.markdown(
        f"""
        <div class="agri-tab-intro">
            <div class="agri-tab-intro-label">What am I looking at?</div>
            <p class="agri-tab-intro-body">{html.escape(guide["summary"])}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("How to read this chart (worked example using your current filters)", expanded=False):
        st.markdown(guide["how_to_read"])


def render_insight_strip(insights: list[str], heading: str = "Key takeaway from your current view") -> None:
    """Display 1-2 plain-language insight sentences right above a main chart."""
    if not insights:
        return
    # Convert lightweight **bold** markdown inside plain insight strings into <strong> tags safely
    items_html = []
    for sentence in insights:
        safe = html.escape(sentence)
        # Restore **bold** markers safely
        parts = safe.split("**")
        formatted = "".join(
            f"<strong>{p}</strong>" if i % 2 == 1 else p for i, p in enumerate(parts)
        )
        items_html.append(f"<li>{formatted}</li>")

    st.markdown(
        f"""
        <div class="agri-insight-box">
            <div style="font-weight:700;font-size:0.82rem;text-transform:uppercase;letter-spacing:0.04em;color:var(--agri-primary);">
                {html.escape(heading)}
            </div>
            <ul>{"".join(items_html)}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_cards(kpis: dict[str, dict[str, Any]], theme_mode: str = "light") -> None:
    """Render the four Overview KPI cards with delta indicators, SVG sparklines, and plain captions."""
    t = THEMES.get(theme_mode, THEMES["light"])
    meta = UI_STRINGS["kpi_meta"]
    fill_rgba = "rgba(46, 125, 50, 0.14)" if theme_mode == "light" else "rgba(102, 187, 106, 0.16)"

    def _fmt(key: str, val: float) -> str:
        if key == "production":
            if val >= 1_000_000:
                return f"{val / 1_000_000:,.2f}M"
            if val >= 1_000:
                return f"{val / 1_000:,.1f}K"
            return f"{val:,.0f}"
        if key == "yield":
            return f"{val:.2f}"
        if key == "rainfall":
            return f"{val:,.0f}"
        if key == "price":
            return f"₹{val:,.0f}"
        return f"{val:,.1f}"

    cols = st.columns(4)
    card_specs = [
        ("production", t["primary_mid"]),
        ("yield", t["accent_water"]),
        ("rainfall", t["primary"]),
        ("price", t["accent_ochre"]),
    ]

    for col_obj, (key, stroke_color) in zip(cols, card_specs):
        data = kpis[key]
        info = meta[key]
        delta_pct = data.get("delta_pct")
        delta_label = data.get("delta_label", "")

        if delta_pct is None:
            delta_html = f'<div class="agri-kpi-delta agri-delta-neu">{html.escape(delta_label)}</div>'
        elif delta_pct >= 0:
            delta_html = (
                f'<div class="agri-kpi-delta agri-delta-pos">'
                f"▲ +{delta_pct:.1f}% {html.escape(delta_label)}</div>"
            )
        else:
            delta_html = (
                f'<div class="agri-kpi-delta agri-delta-neg">'
                f"▼ {delta_pct:.1f}% {html.escape(delta_label)}</div>"
            )

        spark_svg = build_svg_sparkline(
            data.get("sparkline_y", []),
            stroke_color=stroke_color,
            fill_color=fill_rgba,
        )

        with col_obj:
            st.markdown(
                f"""
                <div class="agri-kpi-card" title="{html.escape(info['help'])}">
                    <div>
                        <div class="agri-kpi-label">
                            <span>{html.escape(info['label'])}</span>
                            <span style="cursor:help;opacity:0.75;" title="{html.escape(info['help'])}">ⓘ</span>
                        </div>
                        <div class="agri-kpi-value">
                            {_fmt(key, float(data['value']))}
                            <span class="agri-kpi-unit">{html.escape(info['unit'])}</span>
                        </div>
                        {delta_html}
                    </div>
                    <div>
                        {spark_svg}
                        <div class="agri-kpi-caption">{html.escape(info['caption'])}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_empty_state() -> None:
    """Render a friendly empty-state notice when active filters match zero records."""
    st.markdown(
        f"""
        <div class="agri-banner agri-banner-sample" style="padding:1.25rem;text-align:center;">
            <div style="font-size:1.1rem;font-weight:700;margin-bottom:0.35rem;">
                {html.escape(UI_STRINGS["empty_state_title"])}
            </div>
            <div style="max-width:680px;margin:0 auto;">
                {html.escape(UI_STRINGS["empty_state_body"])}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_friendly_error_banner(
    title: str,
    message: str,
    likely_cause: str = "",
    next_step: str = "",
    technical_detail: str = "",
) -> None:
    """Display a non-technical error or API fallback notice with hidden technical details."""
    cause_html = f"<div><strong>Likely cause:</strong> {html.escape(likely_cause)}</div>" if likely_cause else ""
    step_html = f"<div><strong>Suggested next step:</strong> {html.escape(next_step)}</div>" if next_step else ""

    st.markdown(
        f"""
        <div class="agri-banner agri-banner-error">
            <div style="font-weight:700;margin-bottom:0.2rem;">{html.escape(title)}</div>
            <div style="margin-bottom:0.25rem;">{html.escape(message)}</div>
            {cause_html}
            {step_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
    if technical_detail:
        with st.expander(f"Technical details ({title})", expanded=False):
            st.code(technical_detail, language="text")


def render_causation_notice() -> None:
    """Display the required 'correlation does not prove cause' reminder beside correlation results."""
    st.info(
        "**Important reminder: Correlation does not prove cause.** "
        "Even when two numbers move closely together (like rainfall and yield, or temperature and price), "
        "another factor — such as irrigation access, seed variety, fertilizer use, or government policy — "
        "may be driving the change. Use correlations as clues to investigate, not final proof."
    )


def render_sidebar_glossary() -> None:
    """Render a compact searchable glossary expander inside the sidebar for quick reference."""
    with st.sidebar.expander("Quick Glossary (Plain-English Terms)", expanded=False):
        q = st.text_input(
            "Look up a term",
            placeholder="e.g., Kharif, IQR, PCA, quintal...",
            key="sidebar_glossary_q",
            help="Type any farming or statistics term to read a one-sentence explanation and example.",
        )
        matches = search_glossary(query=q)
        if not matches:
            st.caption("No matching term found. Try 'Kharif', 'yield', 'correlation', or 'suitability'.")
        else:
            for entry in matches[:5]:
                st.markdown(f"**{entry['term']}**")
                st.caption(f"{entry['definition']} *Example:* {entry['example']}")
            if len(matches) > 5:
                st.caption(f"Showing 5 of {len(matches)} matches. Open the **About** tab for the full glossary.")
