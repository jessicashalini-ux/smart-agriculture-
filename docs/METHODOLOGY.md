# Methodology & Technical Verification Guide

This document describes the data sources, standardization rules, cleaning procedures, statistical methods, and exact mathematical formulas implemented in the **Smart Agriculture & Crop Yield Intelligence Dashboard** so that agronomists, data scientists, and peer reviewers can independently verify every step.

---

## 1. Data Sources & Ingestion Pipeline (`data_loader.py`)

| Source | Domain | Access | Fallback Behavior |
| :--- | :--- | :--- | :--- |
| **Open Government Data (OGD) Platform India** (`api.data.gov.in`) | Wholesale mandi prices & agricultural statistics | Free API key via `OGD_API_KEY` env var | Falls back to `data/raw/ogd_market_prices.csv`, then built-in sample data |
| **Open-Meteo Archive API** (`archive-api.open-meteo.com`) | Historical daily precipitation & 2m air temperature | Free, no key required | Falls back to built-in sample weather with friendly notice |
| **NASA POWER API** (`power.larc.nasa.gov`, community `AG`) | Solar radiation (`ALLSKY_SFC_SW_DWN`), temperature (`T2M`), precipitation (`PRECTOTCORR`), root-zone soil wetness (`GWETROOT`) | Free, no key required | Replaces `-999` fill values with `NaN`; falls back gracefully if unreachable |
| **Kaggle Crop Production CSV** | District-level crop area, production, and yield | Local `data/raw/kaggle_crop_production.csv` or UI upload | Automatically maps common Kaggle column aliases; falls back to sample data |
| **Offline Deterministic Sample Generator** | 10 Indian districts × 8 crops × 10 years (2015–2024) | Built-in (`seed=42`) | Always available; clearly labeled via UI banner and header status pill |

---

## 2. Standardization & Data Cleaning (`cleaning.py`)

### 2.1 Unit & Bound Standardization
Every source is normalized into one canonical schema before analysis:
- Rainfall: millimetres (`mm`, `>= 0`)
- Temperature: degrees Celsius (`°C`, valid range `[-15, 55]`)
- Solar radiation: megajoules per square metre per day (`MJ/m²/day`, `>= 0`)
- Root-zone soil moisture: percentage (`%`, `[0, 100]`; NASA POWER `GWETROOT` `[0, 1]` scaled by `× 100`)
- Soil pH: `[3.0, 11.0]`
- Planted area: hectares (`ha`, `>= 0`)
- Crop production: metric tonnes (`tonnes`, `>= 0`)
- Crop yield: tonnes per hectare (`t/ha = production_tonnes / area_ha`)
- Wholesale market price: Indian Rupees per quintal (`INR/quintal`, 1 quintal = 100 kg, `>= 0`)

Values outside valid physical bounds are coerced to `NaN` so they are surfaced cleanly in the missing-value audit.

### 2.2 Missing-Value Analysis & Imputation
For each column $c$, missingness is calculated as:

$$\text{Missing \%}_c = \frac{\text{count}(\text{NaN}_c)}{N} \times 100$$

Severity bands: `Complete (0%)`, `Low (<5%)`, `Moderate (5–20%)`, `High (>20%)`.  
Supported user-selectable imputation strategies:
- **`none`**: Leaves `NaN` untouched.
- **`median`**: Fills numeric blanks with column median (robust to extreme weather spikes).
- **`mean`**: Fills numeric blanks with arithmetic mean.
- **`interpolate`**: Sorts chronologically by `(region, crop, year)` and applies linear interpolation (`limit_direction="both"`).
- **`drop`**: Removes rows containing `NaN` in the checked numeric columns.

### 2.3 Outlier Detection & Handling
Two transparent methods are supported (individually or combined via logical OR):

1. **Interquartile Range (IQR) Rule:**
   $$Q_1 = P_{25}, \quad Q_3 = P_{75}, \quad \text{IQR} = Q_3 - Q_1$$
   $$\text{Lower Fence} = Q_1 - k \cdot \text{IQR}, \quad \text{Upper Fence} = Q_3 + k \cdot \text{IQR} \quad (\text{default } k = 1.5)$$
   A record $x$ is flagged if $x < \text{Lower Fence}$ or $x > \text{Upper Fence}$.

2. **Z-Score Rule:**
   $$z_i = \frac{x_i - \mu}{\sigma}$$
   Flagged when $|z_i| > \tau$ (default $\tau = 3.0$).

Supported actions: **`keep`** (flag only), **`cap`** (Winsorize/clip to `[max(0, Lower Fence), Upper Fence]`, recalculating `production_tonnes = area_ha × yield_t_ha` if yield is capped), or **`remove`** (exclude flagged rows).

---

## 3. Statistical & Time-Series Methods (`analysis.py`)

- **Correlation Analysis:** Pairwise Pearson correlation coefficient $r \in [-1, 1]$ across non-constant numeric environmental, soil, price, and yield variables. Pairs are ranked by $|r|$ and categorized (`Strong >= 0.60`, `Moderate >= 0.35`, `Weak >= 0.15`, `Very Weak < 0.15`), always accompanied by a causation disclaimer.
- **Principal Component Analysis (PCA):** Complete numeric records are standardized to zero mean and unit variance using `sklearn.preprocessing.StandardScaler`, then projected onto $k = 2$ principal components via `sklearn.decomposition.PCA`. Component interpretations are generated automatically from the top-3 highest absolute feature loadings per component.
- **Time-Series Resampling:** Daily/monthly series are resampled to monthly (`ME`) intervals and grouped into India's three agronomic seasons:
  - **Kharif:** June–October (months 6–10)
  - **Rabi:** November–March (months 11, 12, 1, 2, 3)
  - **Zaid:** April–June (months 4–5; June monsoon onset mapped to Kharif)
- **Seasonal Decomposition:** Applied to monthly series with at least 24 observations (`2 × period`) via `statsmodels.tsa.seasonal.seasonal_decompose(..., model="additive", period=12)`:
  $$Y_t = T_t + S_t + R_t$$
  where $Y_t$ is observed value, $T_t$ is long-term trend, $S_t$ is repeating 12-month seasonal cycle, and $R_t$ is residual anomaly.
- **Market Price Moving Average:** Simple rolling mean over user-chosen window $w \in [2, 12]$ months (default $w = 3$), paired with crop-specific shaded harvest windows.

---

## 4. Crop Suitability Scoring Formula (`suitability.py`)

For a selected region $r$ and each candidate crop $c$, four independent indicators are normalized onto a **0 to 100** scale:

### 4.1 Rainfall Fit ($S_{\text{rain}} \in [0, 100]$) & Temperature Fit ($S_{\text{temp}} \in [0, 100]$)
Each crop defines an optimal band $[O_{\text{low}}, O_{\text{high}}]$ and tolerable band $[T_{\text{low}}, T_{\text{high}}]$ in `config.CROP_PROFILES`. Given observed regional seasonal value $x$:

- If $O_{\text{low}} \le x \le O_{\text{high}}$:
  $$S(x) = 90 + 10 \cdot \left(1 - \frac{|x - M|}{H}\right), \quad M = \frac{O_{\text{low}} + O_{\text{high}}}{2}, \quad H = \frac{O_{\text{high}} - O_{\text{low}}}{2}$$
- If $T_{\text{low}} \le x < O_{\text{low}}$:
  $$S(x) = 25 + 65 \cdot \frac{x - T_{\text{low}}}{O_{\text{low}} - T_{\text{low}}}$$
- If $O_{\text{high}} < x \le T_{\text{high}}$:
  $$S(x) = 25 + 65 \cdot \frac{T_{\text{high}} - x}{T_{\text{high}} - O_{\text{high}}}$$
- Outside $[T_{\text{low}}, T_{\text{high}}]$: tapers linearly from $25$ down to $0$.

### 4.2 Historical Yield Stability ($S_{\text{yield}} \in [0, 100]$)
When $\ge 2$ historical regional observations exist for crop $c$ (mean $\bar{y}$, std $\sigma_y$, crop benchmark $y_{\text{bench}}$):

$$\text{CV} = \frac{\sigma_y}{\bar{y}}, \quad S_{\text{calm}} = \text{clip}\big((1 - 2.2 \cdot \text{CV}) \times 100,\; 20,\; 100\big)$$
$$S_{\text{level}} = \text{clip}\left(50 + \left(\frac{\bar{y}}{y_{\text{bench}}} - 0.85\right) \times 120,\; 20,\; 100\right)$$
$$S_{\text{yield}} = 0.55 \cdot S_{\text{calm}} + 0.45 \cdot S_{\text{level}}$$

If a crop has no local history in that district, a conservative climate-derived proxy is used and explicitly flagged in the explanation.

### 4.3 Market Price Trend ($S_{\text{price}} \in [0, 100]$)
Using multi-year average mandi prices from first year $P_0$ to last year $P_n$ ($n$ years) and monthly coefficient of variation $\text{CV}_p$:

$$\text{CAGR (\%)} = \left(\left(\frac{P_n}{P_0}\right)^{1/n} - 1\right) \times 100$$
$$S_{\text{growth}} = \text{clip}(48 + 7.5 \cdot \text{CAGR},\; 15,\; 100), \quad S_{\text{steady}} = \text{clip}((1 - 1.4 \cdot \text{CV}_p) \times 100,\; 25,\; 100)$$
$$S_{\text{price}} = 0.68 \cdot S_{\text{growth}} + 0.32 \cdot S_{\text{steady}}$$

### 4.4 Auto-Normalized Composite Score
Given raw user slider weights $w_1, w_2, w_3, w_4 \ge 0$, normalized weights are computed as:

$$\tilde{w}_i = \frac{w_i}{\sum_{j=1}^4 w_j} \times 100 \quad (\text{equal } 25\% \text{ if all sliders are } 0)$$

Final suitability score (0–100):

$$\text{Suitability Score} = \frac{\tilde{w}_1 S_{\text{rain}} + \tilde{w}_2 S_{\text{temp}} + \tilde{w}_3 S_{\text{yield}} + \tilde{w}_4 S_{\text{price}}}{100}$$

Rating tiers: **Excellent Fit** (`>= 80`), **Good Fit** (`65–79.9`), **Moderate Fit** (`50–64.9`), **Challenging Fit** (`< 50`).
