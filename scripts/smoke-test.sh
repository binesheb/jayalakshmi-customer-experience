#!/usr/bin/env bash
set -Eeuo pipefail
BASE_URL="${BASE_URL:-http://127.0.0.1:3004}"
ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin}"

echo "Checking $BASE_URL"
curl --silent --show-error --fail "$BASE_URL/api/health" | grep -q '"status":"ok'
echo "PASS health endpoint"

status="$(curl --silent --show-error -o /dev/null -w '%{http_code}' \
  --user "$ADMIN_USERNAME:$ADMIN_PASSWORD" "$BASE_URL/api/admin/summary")"
if [[ "$status" != "200" ]]; then
  echo "FAIL administrator authentication (HTTP $status)" >&2
  exit 1
fi
echo "PASS administrator authentication"

curl --silent --show-error --fail "$BASE_URL/api/branding" | grep -q '"logo_url":null'
echo "PASS public branding configuration"

python -c 'import base64; open("/tmp/jcx-logo.png","wb").write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/pXcAAAAASUVORK5CYII="))'
curl --silent --show-error --fail --user "$ADMIN_USERNAME:$ADMIN_PASSWORD" -F "file=@/tmp/jcx-logo.png;type=image/png" "$BASE_URL/api/admin/branding/logo" | grep -q '"uploaded":true'
curl --silent --show-error --fail "$BASE_URL/branding/logo.png" -o /dev/null
echo "PASS authenticated logo upload and public asset serving"

curl --silent --show-error --fail --user "$ADMIN_USERNAME:$ADMIN_PASSWORD" -X POST "$BASE_URL/api/admin/notifications/test" | grep -q '"created":true'
curl --silent --show-error --fail --user "$ADMIN_USERNAME:$ADMIN_PASSWORD" "$BASE_URL/api/admin/notifications?limit=5" | grep -q '"Test notification"'
echo "PASS admin notification creation and retrieval"

curl --silent --show-error --fail -X POST "$BASE_URL/api/events" \
  -H 'Content-Type: application/json' \
  -d '{"event":"page_view","showroom":"palarivattom","source":"smoke-test","campaign":"","qr":""}' \
  | grep -q '"accepted":true'
echo "PASS event ingestion"
curl --silent --show-error --fail --user "$ADMIN_USERNAME:$ADMIN_PASSWORD" "$BASE_URL/api/admin/notifications?limit=10" | grep -q '"Customer opened feedback page"'
echo "PASS customer activity creates admin toast notification"
echo "Smoke tests passed."
