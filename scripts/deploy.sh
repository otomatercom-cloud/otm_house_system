#!/usr/bin/env bash
# Usage: ./scripts/deploy.sh <db> [module=otm_house_system] [-i|-u]
set -euo pipefail
DB="${1:?db name}"; MOD="${2:-otm_house_system}"; MODE="${3:--u}"
ODOO_BIN="${ODOO_BIN:-/opt/odoo/odoo-bin}"; CONF="${ODOO_CONF:-/etc/odoo.conf}"
cd "$(dirname "$0")/.."
git pull --ff-only
find addons -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
sudo systemctl stop elysians
sudo -u odoo "$ODOO_BIN" -c "$CONF" -d "$DB" "$MODE" "$MOD" --stop-after-init
sudo systemctl start elysians
echo "Done: $MOD ($MODE) on $DB"
