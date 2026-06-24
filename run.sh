#!/usr/bin/env bash
#
# Orchestrate the full pipeline:
#   1. fetch.py     -> build/{jobs_index,jobs_compiled,events_index}.json
#   2. to_csv.py    -> build/jobs.csv
#   3. make_html.py -> index.html  (repo root, committed)
#
# Usage:  ./run.sh
# Config: edit .env (copy from .env.example). See README.md.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# Prefer a local venv if present, else system python3.
if [[ -x "$ROOT/venv/bin/python" ]]; then
  PY="$ROOT/venv/bin/python"
elif [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
else
  PY="$(command -v python3)"
fi

# Export .env so every step (incl. make_html's title) sees the same config.
if [[ -f "$ROOT/.env" ]]; then
  set -a; # shellcheck disable=SC1091
  source "$ROOT/.env"; set +a
fi

echo "==> Using interpreter: $PY"
echo "==> Keyword: ${KEYWORD:-SQL}"

echo
echo "==> [1/3] Fetching from Oracle careers API..."
"$PY" scripts/fetch.py

echo
echo "==> [2/3] Building CSV..."
"$PY" scripts/to_csv.py

echo
echo "==> [3/3] Building HTML browser..."
"$PY" scripts/make_html.py

echo
echo "==> Done. Open the browser with:"
echo "      open index.html"
