#!/usr/bin/env bash
# Install (or refresh) the cron schedule that automates the reports:
#   - daily report   at 07:00 every day
#   - monthly report at 07:30 on the 1st of each month
# Idempotent: re-running replaces this project's entries, leaving others intact.
#
#   ./scripts/install_cron.sh          # install/refresh
#   ./scripts/install_cron.sh --remove # remove this project's entries
set -euo pipefail
cd "$(dirname "$0")/.."
PROJ="$(pwd)"
MARK="# reporting-automation"

# strip any previous entries for this project
EXISTING="$(crontab -l 2>/dev/null | grep -v "$MARK" || true)"

if [[ "${1:-}" == "--remove" ]]; then
  printf '%s\n' "$EXISTING" | crontab -
  echo "Removed reporting-automation cron entries."
  exit 0
fi

DAILY="0 7 * * * \"$PROJ/scripts/run_daily.sh\"   $MARK daily"
MONTHLY="30 7 1 * * \"$PROJ/scripts/run_monthly.sh\" $MARK monthly"

{ [[ -n "$EXISTING" ]] && printf '%s\n' "$EXISTING"; echo "$DAILY"; echo "$MONTHLY"; } | crontab -

echo "Installed cron schedule:"
crontab -l | grep "$MARK"
