# User Guide (Non-Technical Edition)

Welcome! This guide walks you through every part of the **Smart Agriculture & Crop Yield Intelligence Dashboard** in plain everyday language — **no coding or statistics background needed**.

---

## Quick Orientation: The Screen Layout

1. **Left Sidebar (Controls):**
   - Switch between **Light Mode** (bright rooms) and **Dark Mode** (low light).
   - Switch between **Offline Sample Data** (works anytime without internet) and **Live APIs + Local CSVs**.
   - Filter by **Regions / Districts**, **Crops**, **Year Range**, and **Growing Seasons** (`Kharif`, `Rabi`, `Zaid`).
   - Open **Quick Glossary** at the bottom of the sidebar whenever you see an unfamiliar word.
2. **Top Header:** Shows whether you are viewing Sample Data or Live Feeds, when data was last refreshed, and a one-line summary of your active filters.
3. **Nine Topic Tabs Across the Top:** Each tab begins with a **"What am I looking at?"** box and an expandable **"How to read this chart"** example calculated from your current filters.

---

## Tab-by-Tab Instructions

### 1. Start Here
- **Best for:** First-time visitors.
- **What to do:** Read the three-step guide, click **Load Sample Data for a Quick Tour** for a 4-step walkthrough, or click **Try Sample Scenario: Nashik (Soybean vs Cotton)** to jump straight into a real decision example.

### 2. Overview
- **Best for:** Seeing the big picture in 30 seconds.
- **What to look at:**
  - **Four KPI Cards** at the top: Total Crop Production (`tonnes`), Average Crop Yield (`tonnes/ha`), Average Seasonal Rainfall (`mm`), and Average Market Price (`INR/quintal`). Each card includes a green/red arrow comparing the latest year to the previous year, a mini trend line, and a one-line explanation.
  - **India Crop Map:** Larger circles mean higher total tonnage; darker green circles mean stronger yield per hectare. Hover or click any district circle to see its soil type, rainfall, and top crop.

### 3. Crop Analysis
- **Best for:** Comparing crops side by side and understanding what environmental factors go hand-in-hand with stronger yields.
- **What to do:**
  - Use the dropdown to rank crops by **Yield (t/ha)**, **Total Production (tonnes)**, or **Planted Area (ha)**. Turn on *Split bars by growing season* to compare Kharif vs. Rabi vs. Zaid.
  - Scroll down to **How Weather, Soil & Yield Move Together (Correlation)** to see the color-coded matrix and ranked list of strongest patterns. Always keep the reminder in mind: *correlation does not prove cause*.
  - Switch between **Key Pattern Map (PCA)** and **Pairwise Grid** to see how crops cluster by climate and soil.

### 4. Weather and Rainfall
- **Best for:** Checking monsoon strength, dry spells, temperatures, sunlight, and soil moisture.
- **What to do:**
  - Toggle the **Rainfall Heatmap** between **Month vs Year** (spot drought years vs wet monsoons) and **Region vs Month** (compare dry vs wet districts). All values are shown in **millimetres (mm)**.
  - Inspect the **Seasonal Weather Aggregates** across Kharif, Rabi, and Zaid.
  - View **Seasonal Pattern Breakdown (Seasonal Decomposition)** to separate real weather into four easy lines: Actual Recorded, Long-Term Direction, Repeating Yearly Rhythm, and Unexpected Surprises.

### 5. Market Prices
- **Best for:** Answering *"When do prices usually peak?"*
- **What to do:**
  - Pick a specific crop (for example, **Soybean** or **Cotton**) so the rupee scale and harvest shading match that crop accurately.
  - Look at the amber shaded vertical bands — these are **harvest windows** when fresh crop floods local mandis and prices often dip.
  - Check the bottom bar chart (**Average Price by Month**): the green bar marks the historically highest-paying month, and the terracotta bar marks the lowest harvest-time month.

### 6. Data Quality
- **Best for:** Making sure blank entries or extreme weather spikes aren't silently distorting your averages.
- **What to do:**
  - Review the **Missing Data** bars. If small gaps exist (<5%), select **Fill with middle value (Median — Recommended)**.
  - Inspect **Unusual Value Check (IQR & Z-score)**. Orange diamonds mark unusual highs or lows (such as a cloudburst or price shock). Choose **Keep** (to study extremes), **Cap** (for steadier averages), or **Remove**.

### 7. Crop Suitability
- **Best for:** Answering *"Which crops suit my region best?"*
- **What to do:**
  - Pick your district (e.g., **Nashik**).
  - Read the **Guided Walkthrough** to understand what each slider controls, then move the four sliders (**Rainfall Match**, **Temperature Match**, **Reliable Harvest**, **Market Price Strength**) to reflect your farm's priorities. They automatically rebalance to 100%.
  - Select any crop under **"Why is this crop ranked here?"** to see the exact points earned from each factor.
  - Try the **Live What-If Example** at the bottom to see how changing a single priority shifts the rankings.

### 8. Data and Export
- **Best for:** Downloading spreadsheets or testing your own Kaggle CSV file.
- **What to do:** Drop a Kaggle CSV file into the uploader, or click **Download CSV** to save the cleaned, filtered table for Excel or Google Sheets.

### 9. About
- **Best for:** Looking up terms in the full searchable **Glossary** and checking which free data sources are currently connected.

---

## Worked Sample Scenario: A Farmer in Nashik Choosing Between Soybean and Cotton

Imagine **Ramesh**, a farmer near **Nashik (Maharashtra)** with medium black (Regur) soil and rain-fed Kharif fields. He wants to decide whether to plant **Soybean** or **Cotton** this monsoon.

1. **Filter to Nashik + Soybean & Cotton:**
   - Open the **Start Here** tab and click **Try Sample Scenario: Nashik (Soybean vs Cotton)** (or select `Nashik` and `Soybean, Cotton` in the left sidebar).
2. **Check the Overview Tab:**
   - Review the average seasonal rainfall in Nashik (~780 mm/year, mostly in June–September) and confirm that both crops are well-established in the district.
3. **Compare Yield & Weather Sensitivity (Crop Analysis & Weather Tabs):**
   - On **Crop Analysis**, compare average yield per hectare (`Soybean ~1.6 t/ha` vs `Cotton ~1.8–1.9 t/ha`).
   - On **Weather and Rainfall**, inspect the **Month vs Year** rainfall heatmap to notice how dry years (like 2015, 2018, or 2023) affected monsoon totals.
4. **Check When to Sell (Market Prices Tab):**
   - Select **Soybean** first, then **Cotton**. Notice how prices dip inside the amber October–December harvest windows and typically climb 10–15% higher around **March–May** if Ramesh has safe dry storage.
5. **Run the Suitability Scorer (Crop Suitability Tab):**
   - Pick **Nashik** in the region dropdown.
   - Because Ramesh's farm is **rain-fed**, he raises **Rainfall Match** to `40` and **Reliable Harvest** to `30`, leaving **Temperature Match** at `15` and **Market Price Strength** at `15`.
   - Under **"Why is this crop ranked here?"**, he compares **Soybean** and **Cotton** side by side:
     - **Soybean** scores very strongly on Rainfall Match and Reliable Harvest, requires a shorter growing season (allowing a second Rabi crop like Wheat or Chickpea afterward), and naturally adds nitrogen back to his black soil.
     - **Cotton** offers a higher per-quintal mandi price (₹6,400+/q vs ₹4,450+/q) when Ramesh emphasizes **Market Price Strength**, making it attractive if he can tolerate slightly warmer conditions and longer field duration.
6. **Decision:** Using both tabs together, Ramesh might plant **65% Soybean** (steady monsoon fit + Rabi double-cropping option) and **35% Cotton** (higher cash upside), while planning to hold part of his harvest past the November mandi dip.

---

## Plain-Language Glossary

| Term | Plain-English Definition | Simple Example |
| :--- | :--- | :--- |
| **Kharif** | Monsoon growing season (June–October). | Rice, Soybean, Cotton, Maize. |
| **Rabi** | Cool winter growing season (November–March). | Wheat and Chickpea grown after the monsoon. |
| **Zaid** | Short irrigated summer season (April–June). | Short-duration Maize or Groundnut with borewell water. |
| **Yield** | Crop weight harvested per single hectare (`tonnes/ha`). | 7 tonnes from 2 hectares = 3.5 tonnes/ha. |
| **Hectare (ha)** | Metric area unit equal to 10,000 m² (~2.47 acres). | Roughly one international football pitch. |
| **Quintal** | Wholesale market weight equal to 100 kilograms. | ₹4,500/quintal = ₹45 per kg. |
| **IQR** | Spread of the middle 50% of values, used to spot unusual extremes. | Flags a 1,500 mm flood when normal rain is 600–900 mm. |
| **Z-score** | How many typical steps a number lies above or below the average. | A z-score above +3.0 marks a rare spike. |
| **Correlation** | Score from -1 to +1 showing whether two numbers move together. | Rain and soil moisture move together (+0.75), though correlation does not prove cause. |
| **Moving Average** | Smoothed trend line averaging recent months to hide short-term noise. | A 3-month average reveals the true price climb. |
| **Seasonal Decomposition** | Splits a time chart into Trend, repeating Yearly Rhythm, and Surprises. | Separates 10-year price inflation from the yearly October harvest dip. |
| **PCA** | Summarizes many weather/soil columns into two broad visual axes. | Combines 7 climate indicators onto one 2D scatter map. |
| **Suitability Score** | Combined 0–100 rating of how well a crop matches a region. | 84/100 means rainfall, temperature, stability, and price all align well. |

---

## Frequently Asked Questions (FAQ)

**Q: Do I need an internet connection or paid API keys to use this dashboard?**  
No! The dashboard works 100% offline with built-in sample data, and all live APIs (Open-Meteo, NASA POWER, OGD India) are free.

**Q: Why does Sugarcane have a much higher yield (70+ t/ha) than Soybean (~1.6 t/ha)?**  
Yield is measured in *tonnes of harvested weight per hectare*. Sugarcane stalks contain heavy water and fibre weight, whereas oilseeds and pulses are light, high-value dry grains. Always compare yield *within the same crop* or check **Crop Suitability** for fair cross-crop comparisons.

**Q: Can I use my own district's CSV data from Kaggle?**  
Yes! Go to the **Data and Export** tab and drag-and-drop your CSV file, or save it in `data/raw/kaggle_crop_production.csv`.

**Q: Does a high correlation between rainfall and yield mean more rain always increases yield?**  
No. First, *correlation does not prove cause*. Second, too much rain (waterlogging or harvest-time storms) can actually hurt crops like Cotton and Chickpea. The **Crop Suitability** tab accounts for *optimal bands* rather than assuming "more rain is always better."
