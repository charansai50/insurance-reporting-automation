#!/usr/bin/env bash
# Cron-friendly wrapper for the monthly report (runs for the last complete month).
set -euo pipefail
cd "$(dirname "$0")/.."
PROJ="$(pwd)"
"$PROJ/.venv/bin/python" -m src.pipeline --period monthly >> "$PROJ/logs/cron_monthly.log" 2>&1
