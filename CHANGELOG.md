# Changelog

All notable changes to the **Smart Agriculture & Crop Yield Intelligence Dashboard** are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-09

### Added
- Complete modular Streamlit dashboard (`config.py`, `data_loader.py`, `cleaning.py`, `analysis.py`, `visualization.py`, `suitability.py`, `explanations.py`, `ui_components.py`, `app.py`).
- Four free data-source integrations with automatic fallback: OGD Platform India (API + local CSV), Open-Meteo Historical Weather API, NASA POWER Agroclimatology API, and Kaggle Crop Production CSV loader (local file or UI upload), plus a deterministic 10-year Indian agricultural offline sample generator.
- Light and Dark agricultural themes with colorblind-safe Okabe-Ito-inspired data palettes, custom typography, and responsive layouts.
- Beginner-friendly UX: Start Here tab, dismissible first-visit onboarding + 4-step interactive tour, "What am I looking at?" panels with live worked examples on every tab, plain-language dynamic insight callouts above main charts, hover tooltips, and a searchable Glossary.
- Data Quality suite: Missing-value audit and 5 imputation options (Keep, Median, Mean, Interpolation, Drop) plus IQR & Z-score outlier detection with Keep, Cap, and Remove controls.
- Analytics suite: Overview KPI cards with sparklines, Folium interactive regional map, sorted/grouped crop comparisons, correlation heatmap with causation reminder, PCA & pairplot multivariate analysis, rainfall heatmaps, seasonal resampling (Kharif/Rabi/Zaid), seasonal decomposition, and mandi price trends with moving averages and shaded harvest windows.
- Explainable Crop Suitability module: 0-100 normalized scoring across Rainfall Match, Temperature Match, Yield Stability, and Market Price Strength, auto-normalized weight sliders, "Why is this crop ranked here?" factor breakdown, and live What-If sensitivity preview.
- Automated `pytest` unit and integration tests and complete documentation (`README.md`, `USER_GUIDE.md`, `docs/METHODOLOGY.md`, `docs/DATA_DICTIONARY.md`).
