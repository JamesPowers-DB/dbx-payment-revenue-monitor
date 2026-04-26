#!/usr/bin/env bash
# Build the React frontends for both Databricks Apps.
# Run this before `databricks bundle deploy` so frontend/dist/ exists on disk
# and gets synced to the workspace.

set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
APPS=(retention_command_center revenue_forecast_explorer)

for app in "${APPS[@]}"; do
  echo "=== Building $app ==="
  cd "$HERE/$app/frontend"
  npm install
  npm run build
  if [ ! -f dist/index.html ]; then
    echo "FAIL: $app/frontend/dist/index.html not produced" >&2
    exit 1
  fi
  echo "  ✓ dist/ ready ($(du -sh dist | cut -f1))"
done

echo
echo "Both frontends built. You can now run:"
echo "  databricks bundle deploy -t prod"
