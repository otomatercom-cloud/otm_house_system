#!/usr/bin/env bash
# Usage: ./scripts/deploy.sh [db=lg1db_19] [modules=otm_house_system,otm_election,otm_house_events,otm_house_gallery,otm_house_news] [-i|-u]
set -euo pipefail
DB="${1:-lg1db_19}"; MOD="${2:-otm_house_system,otm_election,otm_house_events,otm_house_gallery,otm_house_news}"; MODE="${3:--u}"
SERVICE="${ODOO_SERVICE:-lg19}"
ODOO_BIN="${ODOO_BIN:-/opt/lg19/odoo/odoo-bin}"; CONF="${ODOO_CONF:-/etc/lg19.conf}"
cd "$(dirname "$0")/.."
git pull --ff-only
find addons -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
sudo systemctl stop "$SERVICE"
sudo -u odoo "$ODOO_BIN" -c "$CONF" -d "$DB" "$MODE" "$MOD" --stop-after-init || { sudo systemctl start "$SERVICE"; exit 1; }
sudo systemctl start "$SERVICE"
echo "Done: $MOD ($MODE) on $DB"
