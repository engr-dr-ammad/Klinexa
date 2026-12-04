#!/usr/bin/env bash
# One-time setup when the Codespace is created: install dependencies and build the web app.
set -euo pipefail
cd "$(dirname "$0")/.."
pip install --no-cache-dir -r backend/requirements.txt
(cd frontend && npm ci --no-audit --no-fund && npm run build)
mkdir -p /workspaces/klinexa-data
# A stable secret for this Codespace, so sign-ins survive restarts
if [ ! -f /workspaces/klinexa-data/secret ]; then
  python -c "import secrets; print(secrets.token_urlsafe(48))" > /workspaces/klinexa-data/secret
fi
