# Contributing to Smart Agriculture & Crop Yield Intelligence Dashboard

Thank you for helping improve agricultural analytics for farmers, agronomists, students, and policy analysts!

## Principles We Care About

1. **Plain-Language First:** Every new chart, metric, or statistical method must include a clear non-technical explanation, formatted units, and a tooltip. Avoid unexplained jargon.
2. **Offline Resilience:** Never assume live APIs or paid keys are available. Always provide a graceful fallback and friendly error banner.
3. **Accessibility:** Use colorblind-safe palettes defined in `config.py`, maintain >= 4.5:1 text contrast in both Light and Dark modes, and include captions for every visual.
4. **Modularity & Typing:** Keep business logic out of `app.py`. Add type hints and docstrings to all public functions.

## Development Workflow

1. Fork the repository and create a feature branch (`git checkout -b feat/your-feature`).
2. Set up the local environment:
   - Windows: `.\setup.ps1 install`
   - macOS/Linux: `./setup.sh install`
3. Make your changes and add/update unit tests in `tests/`.
4. Run the test suite to verify everything passes:
   - Windows: `.\setup.ps1 test`
   - macOS/Linux: `./setup.sh test`
5. Update `USER_GUIDE.md`, `docs/METHODOLOGY.md`, or `docs/DATA_DICTIONARY.md` if you added new metrics, data sources, or tabs.
6. Open a pull request describing *what* changed, *why* it helps users, and how you tested it.
