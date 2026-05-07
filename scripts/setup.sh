#!/usr/bin/env bash
set -euo pipefail
python3.11 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip && pip install -e ".[dev]"
pre-commit install
cp -n .env.example .env || true
echo "✅ Setup complete"
