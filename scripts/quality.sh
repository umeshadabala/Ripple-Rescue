#!/usr/bin/env bash
set -euo pipefail

echo "=== 1. Backend Ruff Lint & Format ==="
.venv/bin/ruff check backend
.venv/bin/ruff format --check backend

echo "=== 2. Backend Mypy Typecheck ==="
.venv/bin/mypy backend

echo "=== 3. Backend Pytest & Coverage ==="
.venv/bin/pytest -v --cov=backend/app --cov-report=term-missing backend/tests

echo "=== 4. Frontend Quality (ESLint, Prettier, TypeScript, Vitest, Build) ==="
npm --prefix frontend run quality

echo "=== 5. Secret & Hygiene Check ==="
if git grep -nE "AIza[0-9A-Za-z_-]{20,}|AQ\.[0-9A-Za-z_-]{20,}" -- . ":!scripts/quality.sh" >/dev/null 2>&1; then
  echo "ERROR: Potential secret token detected in tracked files."
  exit 1
fi

echo "ALL QUALITY GATES PASSED"
