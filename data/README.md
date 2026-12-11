# Data Directory Guide

This folder stores optional downloaded datasets and offline sample snapshots used by the **Smart Agriculture & Crop Yield Intelligence Dashboard**.

## Folder Layout

```
data/
├── raw/        # Place your downloaded Kaggle or OGD CSV files here
└── sample/     # Auto-generated offline sample snapshot (created on first run)
```

## Where to Place Downloaded Files

### 1. Kaggle Crop Production & Yield Datasets (Optional)
Download a crop production CSV from Kaggle (for example, *India Agriculture Crop Production* or *Crop Yield in Indian States*), then copy the CSV into:

```
data/raw/kaggle_crop_production.csv
```

> **Tip:** You can also upload any Kaggle CSV directly inside the dashboard via the **Data and Export** tab without copying files manually.

**Supported column names (automatically mapped):**
- Region / District: `District_Name`, `district`, `region`
- State: `State_Name`, `state`
- Year: `Crop_Year`, `year`
- Season: `Season`, `season` (`Kharif`, `Rabi`, `Zaid`, `Whole Year`, `Winter`, `Summer`, `Autumn`)
- Crop: `Crop`, `crop`, `commodity`
- Planted Area (hectares): `Area`, `area_ha`
- Production (tonnes): `Production`, `production_tonnes`
- Yield (tonnes/hectare, optional — computed automatically if omitted): `Yield`, `yield_t_ha`

### 2. Open Government Data (OGD) Platform India Market Prices (Optional)
If you do not want to configure an `OGD_API_KEY` in `.env`, you can download a mandi market prices CSV from [data.gov.in](https://data.gov.in) and save it as:

```
data/raw/ogd_market_prices.csv
```

**Supported column names:** `Arrival_Date` (or `date`), `State`, `District` (or `Market`), `Commodity` (or `crop`), and `Modal_Price` (or `price_inr_quintal`).

## Offline Fallback
If `data/raw/` is empty and no internet connection or API key is available, the dashboard automatically loads its built-in realistic 10-year Indian agricultural sample dataset (2015–2024) and displays a clear **Sample Data Mode Active** banner in the UI.
