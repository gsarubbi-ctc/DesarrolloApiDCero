#!/usr/bin/env bash
# Verificación completa: lint, formato, tipos y tests (sin integración ni humo).
# Se detiene en el primer fallo y devuelve su exit code.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
"$PY" -m ruff check .
"$PY" -m ruff format --check .
"$PY" -m mypy
"$PY" -m pytest -m "not integration and not humo"
