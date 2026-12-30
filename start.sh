#!/usr/bin/env bash
# Start YouTube Downloader Pro (backend serves the built frontend)
set -e
cd "$(dirname "$0")/backend"

if [ ! -d .venv ]; then
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
fi

if [ ! -d ../frontend/dist ]; then
  (cd ../frontend && npm install && npm run build)
fi

exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
