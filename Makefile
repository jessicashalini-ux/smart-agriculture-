# Smart Agriculture & Crop Yield Intelligence Dashboard - Makefile
# Usage: make install | make run | make test | make clean

PYTHON ?= python
VENV_DIR ?= .venv
STREAMLIT := $(VENV_DIR)/bin/streamlit
PYTEST := $(VENV_DIR)/bin/pytest
PIP := $(VENV_DIR)/bin/pip

.PHONY: install run test clean

install:
	$(PYTHON) -m venv $(VENV_DIR)
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt
	@echo "Installation complete. Run 'make run' to start the dashboard."

run:
	$(STREAMLIT) run app.py

test:
	$(PYTEST) -v tests/

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache logs/*.log
