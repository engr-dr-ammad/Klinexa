#!/usr/bin/env bash
# Runs every time the Codespace starts: serve the API and the built web app on port 8000.
set -euo pipefail
cd "$(dirname "$0")/../backend"
export KLINEXA_SECRET_KEY="$(cat /workspaces/klinexa-data/secret)"
export KLINEXA_CORS_ORIGINS="http://localhost:8000"
nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers > /tmp/klinexa.log 2>&1 &
echo "Klinexa is starting on port 8000 (log: /tmp/klinexa.log)"
