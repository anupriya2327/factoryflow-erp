#!/usr/bin/env bash
# One command, local run without Docker: ./start.sh  ->  http://localhost:8000
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
./.venv/bin/pip install -q -r requirements.txt
if [ ! -d frontend/dist ]; then (cd frontend && npm ci && npm run build); fi
cd backend
[ -f data/factoryflow.db ] || ../.venv/bin/python -m app.cli reset
exec ../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
