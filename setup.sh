#!/usr/bin/env bash
# Smart Agriculture & Crop Yield Intelligence Dashboard - POSIX Setup Helper
# Usage: ./setup.sh [install|run|test]

set -euo pipefail

ACTION="${1:-run}"
VENV_DIR=".venv"

case "$ACTION" in
  install)
    if command -v uv >/dev/null 2>&1; then
      uv venv "$VENV_DIR" --python 3.12
      uv pip install --python "$VENV_DIR/bin/python" -r requirements.txt
    else
      python3 -m venv "$VENV_DIR"
      "$VENV_DIR/bin/pip" install --upgrade pip
      "$VENV_DIR/bin/pip" install -r requirements.txt
    fi
    if [ ! -f ".env" ] && [ -f ".env.example" ]; then
      cp .env.example .env
      echo "Created starter .env from .env.example."
    fi
    echo "Setup complete! Run './setup.sh run' to launch the dashboard."
    ;;
  run)
    "$VENV_DIR/bin/streamlit" run app.py
    ;;
  test)
    "$VENV_DIR/bin/pytest" -v tests/
    ;;
  *)
    echo "Unknown command: $ACTION. Use install, run, or test."
    exit 1
    ;;
esac
