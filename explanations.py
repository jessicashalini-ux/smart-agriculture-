"""Plain-language insight generation, tab walkthroughs, worked examples, and searchable glossary.

Designed so farmers, students, agronomists, and policy analysts without statistical training
can immediately understand every chart, filter, metric, and recommendation.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from analysis import MONTH_NAMES
from config import COLUMN_LABELS

# ---------------------------------------------------------------------------
# Searchable Agricultural & Data Glossary
# ---------------------------------------------------------------------------
GLOSSARY: list[dict[str, str]] = [
    {
        "term": "Kharif",
        "category": "Farming & Seasons",
        "definition": "India's monsoon growing season, sown with the first June-July rains and harvested in October-November.",
        "example": "Rice, Soybean, Cotton, and Maize are classic Kharif crops that rely on monsoon rainfall.",
    },
    {
        "term": "Rabi",
        "category": "Farming & Seasons",
        "definition": "India's cool winter growing season, sown around October-November after the monsoon and harvested in March-April.",
        "example": "Wheat and Chickpea thrive in Rabi because cool nights help grains fill out steadily.",
    },
    {
        "term": "Zaid",
        "category": "Farming & Seasons",
        "definition": "A short summer growing season between April and June, usually supported by irrigation.",
        "example": "Farmers with canal or borewell water grow short-duration Maize, Groundnut, or vegetables in Zaid.",
    },
    {
        "term": "Yield (tonnes per hectare)",
        "category": "Farming & Seasons",
        "definition": "The weight of crop harvested from one single hectare of land, measuring land productivity rather than total farm size.",
        "example": "If a 2-hectare field harvests 7 tonnes of wheat, its yield is 3.5 tonnes/hectare.",
    },
    {
        "term": "Hectare (ha)",
        "category": "Markets & Units",
        "definition": "A standard metric unit of land area equal to 10,000 square metres (about 2.47 acres).",
        "example": "A 100-metre by 100-metre square field — roughly the size of an international football pitch — is 1 hectare.",
    },
    {
        "term": "Quintal",
        "category": "Markets & Units",
        "definition": "A standard wholesale weight unit used across Indian agricultural markets (mandis), equal to 100 kilograms.",
        "example": "A price of ₹4,500 per quintal means ₹45 per kilogram at the wholesale mandi.",
    },
    {
        "term": "IQR (Interquartile Range)",
        "category": "Data Quality",
        "definition": "The spread of the middle 50% of values in a dataset, used to spot unusually high or low numbers without being fooled by extremes.",
        "example": "If typical seasonal rainfall runs from 600 mm to 900 mm (IQR = 300 mm), a 1,500 mm flood stands out as an unusual outlier.",
    },
    {
        "term": "Z-score",
        "category": "Data Quality",
        "definition": "A measure of how many standard steps (standard deviations) a single number sits above or below the average.",
        "example": "A rainfall z-score of +3.2 means that season was more than three typical swings wetter than normal — a rare extreme.",
    },
    {
        "term": "Outlier (Unusual Value)",
        "category": "Data Quality",
        "definition": "A data point that sits far outside the typical range of the rest of the records.",
        "example": "A cloudburst doubling a district's normal rainfall — or a typo adding an extra zero to a price — both appear as outliers.",
    },
    {
        "term": "Imputation (Filling Missing Gaps)",
        "category": "Data Quality",
        "definition": "The process of replacing blank or missing measurements with a sensible estimate such as the middle value (median).",
        "example": "If one weather station missed July soil moisture, filling it with the district's median lets multi-year charts stay complete.",
    },
    {
        "term": "Correlation",
        "category": "Statistics & Trends",
        "definition": "A score from -1 to +1 showing whether two measurements tend to rise together (+), move opposite (-), or have no straight-line link (near 0).",
        "example": "Soil moisture and rainfall have a strong positive correlation (+0.75), though correlation alone never proves one caused the other.",
    },
    {
        "term": "Moving Average",
        "category": "Statistics & Trends",
        "definition": "A smoothed trend line calculated by averaging each month with the preceding few months to hide short-term noise.",
        "example": "A 3-month moving average of soybean prices makes it easy to see whether prices are climbing overall despite weekly bumps.",
    },
    {
        "term": "Seasonal Decomposition",
        "category": "Statistics & Trends",
        "definition": "A method that splits a time chart into three clear pieces: long-term direction (trend), repeating yearly calendar rhythm (seasonal), and surprise shocks (residual).",
        "example": "Splitting monthly mandi prices shows both the 10-year inflation rise and the predictable dip every October when fresh harvest arrives.",
    },
    {
        "term": "PCA (Principal Component Analysis)",
        "category": "Statistics & Trends",
        "definition": "A data summary technique that combines many weather, soil, and yield measurements into two broad 'pattern axes' you can view on a single 2D map.",
        "example": "Instead of checking 7 charts separately, PCA blends rainfall, soil moisture, and temperature into one easy-to-scan scatter plot.",
    },
    {
        "term": "Suitability Score",
        "category": "Statistics & Trends",
        "definition": "A combined 0-to-100 rating showing how well a crop matches a region's rainfall, temperature, past harvest reliability, and market price momentum.",
        "example": "A score of 84/100 for Soybean in Nashik means climate fit, steady harvests, and strong prices all align well for that district.",
    },
    {
        "term": "Soil Moisture (%)",
        "category": "Farming & Seasons",
        "definition": "The percentage of water held in the soil around crop roots, tracked by satellite sources like NASA POWER.",
        "example": "Root-zone moisture around 30-45% gives crops steady drinking water even during a two-week break in monsoon rains.",
    },
    {
        "term": "Solar Radiation (MJ/m²/day)",
        "category": "Farming & Seasons",
        "definition": "The daily amount of sunlight energy reaching a square metre of farmland, driving plant photosynthesis and crop growth.",
        "example": "Clear winter skies often deliver 18-20 MJ/m²/day of sunlight, helping Rabi wheat ripen evenly.",
    },
]


def search_glossary(query: str = "", category: str = "All") -> list[dict[str, str]]:
    """Filter glossary entries by free-text keyword and optional category.

    Args:
        query: Search string matched case-insensitively against term, definition, and example.
        category: Category filter (`"All"` returns every category).

    Returns:
        List of matching glossary entry dictionaries.
    """
    q = (query or "").strip().lower()
    results: list[dict[str, str]] = []
    for item in GLOSSARY:
        if category != "All" and item["category"] != category:
            continue
        haystack = f"{item['term']} {item['definition']} {item['example']}".lower()
        if not q or q in haystack:
            results.append(item)
    return results


# ---------------------------------------------------------------------------
# Dynamic Plain-Language Insight Sentences (Placed Above Charts)
# ---------------------------------------------------------------------------
def generate_overview_insights(
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
) -> list[str]:
    """Generate 2 plain-language summary insights for the Overview tab from live filtered data.

    Args:
        crop_df: Filtered seasonal crop DataFrame.
        weather_df: Filtered monthly weather DataFrame.
        market_df: Filtered monthly market price DataFrame.

    Returns:
        List of 1-2 complete plain-language insight sentences.
    """
    if crop_df.empty:
        return ["No records are available under your current filter selection."]

    insights: list[str] = []

    # Check if we can compute a specific region/year rainfall deviation + yield change story
    years_sorted = sorted(crop_df["year"].dropna().unique().astype(int).tolist())
    latest_year = years_sorted[-1]

    # Look for most notable rainfall deviation in the latest year across selected regions
    if not weather_df.empty and weather_df["year"].nunique() >= 2:
        annual_by_reg = weather_df.groupby(["region", "year"], as_index=False)["rainfall_mm"].sum()
        hist_avg = annual_by_reg.groupby("region")["rainfall_mm"].mean()
        latest_rain = annual_by_reg[annual_by_reg["year"] == latest_year].set_index("region")["rainfall_mm"]

        common_regs = [r for r in latest_rain.index if r in hist_avg.index and hist_avg[r] > 0]
        if common_regs:
            deviations = {
                r: ((float(latest_rain[r]) - float(hist_avg[r])) / float(hist_avg[r])) * 100.0
                for r in common_regs
            }
            # Prefer Nagpur (Vidarbha) if it is in the filter and has a meaningful deviation, else largest |dev|
            if "Nagpur (Vidarbha)" in deviations and abs(deviations["Nagpur (Vidarbha)"]) >= 8.0:
                focus_reg = "Nagpur (Vidarbha)"
            else:
                focus_reg = max(deviations, key=lambda r: abs(deviations[r]))

            dev_pct = deviations[focus_reg]
            n_yrs = int(annual_by_reg["year"].nunique())
            direction = "below" if dev_pct < 0 else "above"

            # Compare a crop's yield in focus_reg in latest_year vs its multi-year mean
            reg_crops = crop_df[crop_df["region"] == focus_reg]
            yield_clause = ""
            if not reg_crops.empty and reg_crops["year"].nunique() >= 2:
                preferred_crop = "Wheat" if "Wheat" in reg_crops["crop"].values else str(reg_crops["crop"].mode().iloc[0])
                c_sub = reg_crops[reg_crops["crop"] == preferred_crop]
                y_latest = c_sub[c_sub["year"] == latest_year]["yield_t_ha"].mean()
                y_prior = c_sub[c_sub["year"] < latest_year]["yield_t_ha"].mean()
                if pd.notna(y_latest) and pd.notna(y_prior) and y_prior > 0:
                    y_diff_pct = ((float(y_latest) - float(y_prior)) / float(y_prior)) * 100.0
                    y_word = "fell" if y_diff_pct < 0 else "rose"
                    yield_clause = (
                        f", and **{preferred_crop}** yield {y_word} by **{abs(y_diff_pct):.0f}%** that season"
                    )

            insights.append(
                f"Rainfall in **{focus_reg}** was **{abs(dev_pct):.0f}% {direction}** its "
                f"{n_yrs}-year average in **{latest_year}**{yield_clause}."
            )

    # Second insight: Top producing region & highest-yielding crop
    top_reg = crop_df.groupby("region")["production_tonnes"].sum().sort_values(ascending=False)
    top_crop_yield = crop_df.groupby("crop")["yield_t_ha"].mean().sort_values(ascending=False)
    if not top_reg.empty and not top_crop_yield.empty:
        reg_name = str(top_reg.index[0])
        reg_share = (float(top_reg.iloc[0]) / max(float(top_reg.sum()), 1.0)) * 100.0
        best_crop = str(top_crop_yield.index[0])
        best_y = float(top_crop_yield.iloc[0])
        insights.append(
            f"**{reg_name}** accounts for **{reg_share:.0f}%** of total selected production, "
            f"while **{best_crop}** delivers the highest average harvest per hectare at **{best_y:.2f} tonnes/ha**."
        )

    return insights[:2]


def generate_crop_comparison_insights(crop_df: pd.DataFrame) -> list[str]:
    """Generate 1-2 plain-language takeaways for the Crop Analysis tab."""
    if crop_df.empty:
        return ["Select at least one crop and region to compare harvest performance."]

    by_crop = (
        crop_df.groupby("crop", as_index=False)
        .agg(
            avg_yield=("yield_t_ha", "mean"),
            total_prod=("production_tonnes", "sum"),
            total_area=("area_ha", "sum"),
        )
        .sort_values("total_prod", ascending=False)
    )
    top_prod_row = by_crop.iloc[0]
    by_yield = by_crop.sort_values("avg_yield", ascending=False)
    top_y_row = by_yield.iloc[0]

    sentences = [
        f"**{top_prod_row['crop']}** leads overall output with **{top_prod_row['total_prod']:,.0f} tonnes** "
        f"grown across **{top_prod_row['total_area']:,.0f} hectares**.",
    ]
    if len(by_yield) >= 2:
        low_y_row = by_yield.iloc[-1]
        sentences.append(
            f"Per hectare of land, **{top_y_row['crop']}** averages **{top_y_row['avg_yield']:.2f} t/ha**, "
            f"compared with **{low_y_row['avg_yield']:.2f} t/ha** for **{low_y_row['crop']}** "
            f"(note: bulky crops like Sugarcane weigh far more per hectare than oilseeds or pulses)."
        )
    return sentences


def generate_weather_insights(weather_df: pd.DataFrame, crop_df: pd.DataFrame) -> list[str]:
    """Generate 1-2 plain-language takeaways for the Weather and Rainfall tab."""
    if weather_df.empty:
        return ["No weather observations match the selected region and year range."]

    monthly_avg = weather_df.groupby("month")["rainfall_mm"].mean()
    wet_month = MONTH_NAMES.get(int(monthly_avg.idxmax()), "July")
    wet_mm = float(monthly_avg.max())
    dry_month = MONTH_NAMES.get(int(monthly_avg.idxmin()), "February")
    dry_mm = float(monthly_avg.min())

    annual_reg = weather_df.groupby(["region", "year"])["rainfall_mm"].sum().groupby("region").mean()
    wettest_reg = str(annual_reg.idxmax())
    wettest_val = float(annual_reg.max())

    avg_temp = float(weather_df["temperature_c"].mean())
    sentences = [
        f"Rain peaks sharply in **{wet_month}** (averaging **{wet_mm:.0f} mm**) and drops to its driest "
        f"point in **{dry_month}** (**{dry_mm:.0f} mm**).",
        f"Among your selected locations, **{wettest_reg}** is the wettest at **{wettest_val:,.0f} mm/year**, "
        f"with an overall average temperature of **{avg_temp:.1f}°C**.",
    ]
    return sentences


def generate_market_insights(price_summary: dict[str, Any], crop_label: str = "selected crops") -> list[str]:
    """Generate plain-language takeaways answering 'When do prices usually peak?'."""
    if not price_summary:
        return ["No market price records match the current selection."]

    return [
        f"For **{crop_label}**, mandi prices typically peak in **{price_summary['peak_month_name']}** "
        f"(averaging **₹{price_summary['peak_avg_price']:,.0f}/quintal**) and dip to their lowest level "
        f"in **{price_summary['low_month_name']}** (**₹{price_summary['low_avg_price']:,.0f}/quintal** — "
        f"a **{price_summary['seasonal_spread_pct']:.1f}%** seasonal gap).",
        f"From **{price_summary['first_year']}** to **{price_summary['last_year']}**, average wholesale prices "
        f"moved by **{price_summary['overall_growth_pct']:+.1f}%** overall.",
    ]


def generate_correlation_insights(ranked_pairs_df: pd.DataFrame) -> list[str]:
    """Summarize the top statistical relationships in plain English with a causation caveat."""
    if ranked_pairs_df.empty:
        return ["Add more regions or years to check how weather, soil, and yield move together."]

    top = ranked_pairs_df.iloc[0]
    r_val = float(top["correlation_r"])
    sentences = [
        f"The strongest pattern in your current filter is between **{top['variable_1']}** and "
        f"**{top['variable_2']}** (correlation **{r_val:+.2f}**, {top['strength'].lower()}). "
        f"{top['plain_meaning']}"
    ]
    if len(ranked_pairs_df) >= 2:
        second = ranked_pairs_df.iloc[1]
        sentences.append(
            f"The next strongest link is between **{second['variable_1']}** and **{second['variable_2']}** "
            f"(**{float(second['correlation_r']):+.2f}**). Remember: **correlation does not prove cause** — "
            f"two measurements can move together because both respond to the same season or region."
        )
    return sentences


# ---------------------------------------------------------------------------
# Per-Tab "What am I looking at?" & Worked "How to read this chart" Guides
# ---------------------------------------------------------------------------
def get_tab_guide(
    tab_key: str,
    crop_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    market_df: pd.DataFrame,
) -> dict[str, str]:
    """Return a plain-language tab summary and a live worked chart-reading example.

    Args:
        tab_key: Identifier for the active tab.
        crop_df: Currently filtered crop DataFrame.
        weather_df: Currently filtered weather DataFrame.
        market_df: Currently filtered market price DataFrame.

    Returns:
        Dictionary with `summary` (2-3 sentences) and `how_to_read` (markdown worked example).
    """
    sample_region = str(crop_df["region"].iloc[0]) if not crop_df.empty else "Nashik"
    sample_crop = str(crop_df["crop"].iloc[0]) if not crop_df.empty else "Soybean"
    sample_year = int(crop_df["year"].max()) if not crop_df.empty else 2024
    sample_yield = float(crop_df["yield_t_ha"].mean()) if not crop_df.empty else 2.5
    sample_rain = float(crop_df["rainfall_mm"].mean()) if not crop_df.empty and crop_df["rainfall_mm"].notna().any() else 650.0
    sample_price = float(market_df["price_inr_quintal"].mean()) if not market_df.empty else 3200.0

    guides: dict[str, dict[str, str]] = {
        "overview": {
            "summary": (
                "This Overview gives you a quick health check of farming across the regions, crops, "
                "and years you picked in the sidebar. The four cards at the top summarize total harvest, "
                "yield per hectare, rainfall, and mandi price, while the map below shows where production is concentrated."
            ),
            "how_to_read": (
                f"**Worked example from your current filter:**\n"
                f"- Look at the **Average Crop Yield** card: it currently reads **{sample_yield:.2f} t/ha**. "
                f"That means every 1 hectare of farmland produced about **{sample_yield:,.2f} metric tonnes** "
                f"({sample_yield * 1000:,.0f} kg) of crop on average.\n"
                f"- The small green or red percentage beside each card compares **{sample_year}** against the year right before it, "
                f"and the mini line (sparkline) shows the multi-year direction at a glance.\n"
                f"- On the **India Map**, larger circles mean higher total tonnage and darker green means stronger average yield. "
                f"Hover or click any circle (such as **{sample_region}**) to inspect its soil and harvest breakdown."
            ),
        },
        "crop_analysis": {
            "summary": (
                "Compare how different crops perform in yield per hectare, total planted area, and overall tonnage, "
                "and see how weather and soil factors relate to stronger harvests. Use this tab to spot which crops "
                "make the best use of land and how environmental conditions group together."
            ),
            "how_to_read": (
                f"**Worked example from your current filter:**\n"
                f"- In the **Crop Comparison Bar Chart**, bars are sorted from highest at the top to lowest at the bottom so "
                f"leaders stand out immediately. Switch between Yield (t/ha), Total Production (tonnes), and Area (ha) to avoid "
                f"confusing heavy crops like Sugarcane with widely planted grains.\n"
                f"- In the **Relationship Heatmap (Correlation)**, dark green (+1.0) means two factors rise together, "
                f"rust-red (-1.0) means one falls when the other rises, and pale white (0) means no straight-line link.\n"
                f"- For example, with **{sample_crop}** in **{sample_region}** averaging **{sample_yield:.2f} t/ha** "
                f"and **{sample_rain:.0f} mm** rainfall, hover any point on the **Key Pattern Map (PCA)** to see which crops share similar climate profiles."
            ),
        },
        "weather": {
            "summary": (
                "Track rainfall, temperature, sunlight, and root-zone soil moisture month by month and across "
                "India's three growing seasons (Kharif, Rabi, Zaid). This tab helps you see when monsoons were strong or weak "
                "and whether a dry spell lined up with lower crop yields."
            ),
            "how_to_read": (
                f"**Worked example from your current filter:**\n"
                f"- On the **Rainfall Heatmap**, each square is one month (labeled in **mm** of rain). "
                f"Dark green squares (200+ mm) mark peak monsoon months, while pale cream squares (<20 mm) mark dry winter or summer months.\n"
                f"- In the **Seasonal Pattern Breakdown (Seasonal Decomposition)** below, read the 4 stacked lines from top to bottom: "
                f"1) Real recorded weather, 2) Long-term multi-year direction, 3) Predictable repeating yearly rhythm, and "
                f"4) Unexpected weather surprises (such as the dry anomaly in {sample_year})."
            ),
        },
        "market": {
            "summary": (
                "See how wholesale mandi prices (in INR per quintal) move across months and years, and spot the "
                "typical seasonal price dip during harvest versus the off-season peak. Use this tab to answer "
                "'When do prices usually peak?' and plan storage or selling windows."
            ),
            "how_to_read": (
                f"**Worked example from your current filter:**\n"
                f"- The thinner line shows actual monthly mandi prices (currently averaging **₹{sample_price:,.0f}/quintal**), "
                f"while the bold smoother line (**Moving Average**) hides short monthly jitters so the true direction is clear.\n"
                f"- **Shaded vertical bands** highlight typical harvest months when fresh supply enters local mandis — prices "
                f"frequently dip inside these bands and climb 4 to 6 months later.\n"
                f"- Hover any month to compare the exact price per quintal against the smoothed trend line."
            ),
        },
        "data_quality": {
            "summary": (
                "Real-world agricultural data often contains blank sensor readings or unusual extreme spikes from floods, "
                "droughts, or typos. This tab checks data completeness and flags unusual values so you can decide how to clean "
                "them before drawing conclusions."
            ),
            "how_to_read": (
                "**Worked example from your current filter:**\n"
                "- **Missing Data Bars:** Any bar above 0% means some records lacked that measurement. Under 5% is minor; "
                "choosing *Fill with middle value (Median)* safely fills those gaps without distorting averages.\n"
                "- **Unusual Value Chart (IQR & Z-score):** Green dots sit inside the normal fence; orange diamond markers sit "
                "outside it. For instance, if a single district had an extreme rainfall reading far above the dashed upper fence, "
                "you can keep it (to study floods), cap it (for steadier averages), or remove it."
            ),
        },
        "suitability": {
            "summary": (
                "Answer 'Which crops suit my region best?' with a transparent 0-to-100 score built from rainfall fit, "
                "temperature fit, reliable historical harvests, and market price momentum. Move the four sliders to match "
                "your farm's real priorities — the percentages automatically rebalance to 100%."
            ),
            "how_to_read": (
                f"**Worked example from your current filter:**\n"
                f"- Every crop in **{sample_region}** receives a score out of 100: **80+** is an *Excellent Fit*, "
                f"**65-79** is a *Good Fit*, **50-64** is *Moderate*, and **under 50** is *Challenging*.\n"
                f"- Pick any crop in the **'Why is this crop ranked here?'** box to see the exact points earned from each "
                f"of the four factors (for example, `Rainfall score 92 × 30% weight = +27.6 points`)."
            ),
        },
        "data_export": {
            "summary": (
                "Inspect the exact tables behind every chart, upload your own Kaggle crop CSV file, or download the "
                "cleaned filtered dataset as a CSV spreadsheet to share with colleagues, farmers, or policy teams."
            ),
            "how_to_read": (
                "**Worked example:**\n"
                "- Use the search and sort headers inside the preview table to verify specific districts or years "
                f"(such as **{sample_region}** in **{sample_year}**).\n"
                "- Click any **Download CSV** button to save exactly what your current sidebar filters and Data Quality "
                "cleaning choices have produced."
            ),
        },
        "about": {
            "summary": (
                "Explore the searchable plain-language Glossary, verify which free data sources power this dashboard, "
                "and review how scores, weather records, and prices are processed."
            ),
            "how_to_read": (
                "**How to use the Glossary:**\n"
                "- Type any unfamiliar word (such as *Kharif*, *IQR*, *PCA*, or *quintal*) into the search box below "
                "to get a one-sentence definition and a simple farming example."
            ),
        },
    }
    return guides.get(
        tab_key,
        {
            "summary": "Explore agricultural production, weather, and market insights for your selected filters.",
            "how_to_read": "Hover over any chart element to see exact numbers and units.",
        },
    )
