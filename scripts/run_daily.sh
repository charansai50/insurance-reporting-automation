#!/usr/bin/env bash
# Cron-friendly wrapper for the daily report. Resolves its own paths so it works
# from any working directory (cron runs with a minimal environment).
set -euo pipefail
cd "$(dirname "$0")/.."
PROJ="$(pwd)"
"$PROJ/.venv/bin/python" -m src.pipeline --period daily >> "$PROJ/logs/cron_daily.log" 2>&1
