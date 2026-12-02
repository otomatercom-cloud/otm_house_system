#!/usr/bin/env bash
# Usage: ./scripts/deploy_web.sh   (pm2 app name: otm-house-web, port 3015)
set -euo pipefail
cd "$(dirname "$0")/.."
git pull --ff-only
cd web
npm install
npm run build
pm2 restart otm-house-web 2>/dev/null || pm2 start npm --name otm-house-web -- start
pm2 save
echo "Website deployed on port 3015"
