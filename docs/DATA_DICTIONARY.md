# Data Dictionary

This reference documents every column across the three standardized tables used in the **Smart Agriculture & Crop Yield Intelligence Dashboard**, including its exact unit, data source(s), and valid range.

---

## Table 1: Seasonal Crop Production, Soil & Yield (`crop_df`)

Granularity: **One row per `(region, crop, year, season)`**.

| Column Name | Plain-Language Label | Type | Unit | Primary Source(s) | Valid Range / Values |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `year` | Year | Integer | Calendar year | Kaggle CSV / Sample Generator | `1990 – 2030` (sample: `2015 – 2024`) |
| `region` | Region / District | String | District name | Kaggle CSV / `config.REGIONS` | e.g., `Nashik`, `Nagpur (Vidarbha)`, `Ludhiana` |
| `state` | State | String | Indian state name | Kaggle CSV / `config.REGIONS` | e.g., `Maharashtra`, `Punjab`, `Madhya Pradesh` |
| `lat` | Latitude | Float | Degrees North | `config.REGIONS` | `6.0 – 37.0` (India extent) |
| `lon` | Longitude | Float | Degrees East | `config.REGIONS` | `68.0 – 98.0` (India extent) |
| `crop` | Crop | String | Crop name | Kaggle CSV / `config.CROP_PROFILES` | `Wheat`, `Rice`, `Soybean`, `Cotton`, `Sugarcane`, `Maize`, `Groundnut`, `Chickpea` |
| `season` | Growing Season | String | Season label | Kaggle CSV / Calendar mapping | `Kharif`, `Rabi`, `Zaid` |
| `area_ha` | Planted Area | Float | Hectares (`ha`) | Kaggle CSV / Sample Generator | `>= 0.0` |
| `production_tonnes` | Total Production | Float | Metric tonnes (`tonnes`) | Kaggle CSV / Sample Generator | `>= 0.0` |
| `yield_t_ha` | Crop Yield | Float | Tonnes per hectare (`t/ha`) | Derived (`production / area`) / Kaggle | `>= 0.0` (typical grains: `0.5 – 6.0`; Sugarcane: `40 – 110`) |
| `rainfall_mm` | Seasonal Rainfall | Float | Millimetres (`mm`) | Open-Meteo / NASA POWER / Sample | `>= 0.0` (typical seasonal: `20 – 2,500`) |
| `temperature_c` | Average Temperature | Float | Degrees Celsius (`°C`) | Open-Meteo / NASA POWER / Sample | `-15.0 – 55.0` (typical Indian growing season: `12 – 38`) |
| `solar_radiation_mj_m2` | Sunlight Energy | Float | `MJ/m²/day` | NASA POWER (`ALLSKY_SFC_SW_DWN`) / Sample | `0.0 – 35.0` (typical: `11 – 25`) |
| `soil_moisture_pct` | Root-Zone Soil Moisture | Float | Percent (`%`) | NASA POWER (`GWETROOT × 100`) / Sample | `0.0 – 100.0` (typical: `10 – 70`) |
| `soil_type` | Soil Type | String | Classification | `config.REGIONS` reference | e.g., `Medium Black (Regur)`, `Fertile Alluvial`, `Red Sandy Loam` |
| `soil_ph` | Soil Acidity / Alkalinity | Float | pH units | Regional soil profile / Sample | `3.0 – 11.0` (typical fertile range: `6.0 – 8.2`) |
| `soil_nitrogen_kg_ha` | Available Soil Nitrogen (N) | Float | `kg/ha` | Regional soil profile / Sample | `>= 0.0` (typical: `120 – 450`) |
| `soil_phosphorus_kg_ha` | Available Soil Phosphorus (P) | Float | `kg/ha` | Regional soil profile / Sample | `>= 0.0` (typical: `10 – 60`) |
| `soil_potassium_kg_ha` | Available Soil Potassium (K) | Float | `kg/ha` | Regional soil profile / Sample | `>= 0.0` (typical: `120 – 500`) |
| `soil_organic_carbon_pct` | Soil Organic Carbon | Float | Percent (`%`) | Regional soil profile / Sample | `0.0 – 5.0` (typical Indian soils: `0.25 – 1.20`) |
| `price_inr_quintal` | Wholesale Market Price | Float | `INR / quintal` (100 kg) | OGD India / Local CSV / Sample | `>= 0.0` (typical: `300 – 12,000`) |
| `data_source` | Provenance Label | String | Source identifier | `data_loader.py` | `Sample Data`, `Kaggle (...)`, etc. |

---

## Table 2: Monthly Weather & Agro-Meteorology (`weather_monthly_df`)

Granularity: **One row per `(region, year, month)`**.

| Column Name | Plain-Language Label | Type | Unit | Primary Source(s) | Valid Range |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `date` | Month Start Date | Timestamp | `YYYY-MM-01` | Open-Meteo / NASA POWER / Sample | `2015-01-01` onwards |
| `year` | Year | Integer | Calendar year | Derived from `date` | `1990 – 2030` |
| `month` | Calendar Month | Integer | `1` (Jan) to `12` (Dec) | Derived from `date` | `1 – 12` |
| `season` | Growing Season | String | Season label | Mapped from `month` | `Kharif` (6–10), `Rabi` (11–3), `Zaid` (4–5) |
| `region` | Region / District | String | District name | `config.REGIONS` | Built-in or CSV districts |
| `state` | State | String | State name | `config.REGIONS` | Indian states |
| `rainfall_mm` | Monthly Total Rainfall | Float | Millimetres (`mm`) | Open-Meteo (`precipitation_sum`) / NASA POWER / Sample | `>= 0.0` (typical monthly: `0 – 650`) |
| `temperature_c` | Monthly Mean Temperature | Float | Degrees Celsius (`°C`) | Open-Meteo (`temperature_2m_mean`) / NASA POWER / Sample | `-15.0 – 55.0` |
| `temp_max_c` | Monthly Mean Daily High | Float | Degrees Celsius (`°C`) | Open-Meteo (`temperature_2m_max`) / Sample | `-10.0 – 55.0` |
| `temp_min_c` | Monthly Mean Daily Low | Float | Degrees Celsius (`°C`) | Open-Meteo (`temperature_2m_min`) / Sample | `-20.0 – 45.0` |
| `solar_radiation_mj_m2` | Mean Daily Sunlight Energy | Float | `MJ/m²/day` | NASA POWER (`ALLSKY_SFC_SW_DWN`) / Sample | `0.0 – 35.0` |
| `soil_moisture_pct` | Mean Root-Zone Soil Moisture | Float | Percent (`%`) | NASA POWER (`GWETROOT × 100`) / Sample | `0.0 – 100.0` |
| `data_source` | Provenance Label | String | Source identifier | `data_loader.py` | `Open-Meteo API`, `NASA POWER API`, `Sample Data` |

---

## Table 3: Monthly Wholesale Market Prices (`market_monthly_df`)

Granularity: **One row per `(region, crop, year, month)`**.

| Column Name | Plain-Language Label | Type | Unit | Primary Source(s) | Valid Range |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `date` | Month Start Date | Timestamp | `YYYY-MM-01` | OGD India / Local CSV / Sample | `2015-01-01` onwards |
| `year` | Year | Integer | Calendar year | Derived from `date` | `1990 – 2030` |
| `month` | Calendar Month | Integer | `1` to `12` | Derived from `date` | `1 – 12` |
| `season` | Growing Season | String | Season label | Mapped from `month` | `Kharif`, `Rabi`, `Zaid` |
| `region` | Region / District | String | District / Mandi name | OGD India / Sample | e.g., `Nashik`, `Indore`, `Ludhiana` |
| `state` | State | String | State name | OGD India / Sample | Indian states |
| `crop` | Commodity / Crop | String | Crop name | OGD India (`commodity`) / Sample | Standardized title-case crop name |
| `price_inr_quintal` | Modal Wholesale Price | Float | `INR / quintal` (100 kg) | OGD India (`modal_price`) / Sample | `>= 0.0` |
| `arrival_tonnes` | Mandi Market Arrival Volume | Float | Metric tonnes (`tonnes`) | OGD India / Sample | `>= 0.0` |
| `data_source` | Provenance Label | String | Source identifier | `data_loader.py` | `OGD Platform India API`, `OGD Local CSV`, `Sample Data` |
