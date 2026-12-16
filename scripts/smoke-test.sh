#!/usr/bin/env bash
set -Eeuo pipefail

# WARNING: this is a mutating integration test. It uploads branding and creates
# notifications, events, feedback and case updates. Run only on disposable/test data.
BASE_URL="${BASE_URL:-http://127.0.0.1:3004}"
ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-}"

[[ -n "$ADMIN_PASSWORD" ]] || { echo "ADMIN_PASSWORD must be supplied by the test environment." >&2; exit 2; }
AUTH="$ADMIN_USERNAME:$ADMIN_PASSWORD"
echo "Checking $BASE_URL"
# Keep test credentials in environment variables; never hard-code production secrets.
curl --silent --show-error --fail "$BASE_URL/api/health" | grep -q '"status":"ok'
echo "PASS database-backed health endpoint"

status="$(curl --silent --show-error -o /dev/null -w '%{http_code}' --user "$AUTH" "$BASE_URL/api/admin/summary")"
[[ "$status" == "200" ]] || { echo "FAIL administrator authentication (HTTP $status)" >&2; exit 1; }
echo "PASS administrator authentication and dashboard"

curl --silent --show-error --fail "$BASE_URL/api/branding" | grep -q '"logo_url":null'
echo "PASS public branding configuration"

python -c 'import base64; open("/tmp/jcx-logo.png","wb").write(base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/pXcAAAAASUVORK5CYII="))'
curl --silent --show-error --fail --user "$AUTH" -F "file=@/tmp/jcx-logo.png;type=image/png" "$BASE_URL/api/admin/branding/logo" | grep -q '"uploaded":true'
curl --silent --show-error --fail "$BASE_URL/branding/logo.png" -o /dev/null
echo "PASS authenticated branding upload and asset serving"

curl --silent --show-error --fail --user "$AUTH" -X POST "$BASE_URL/api/admin/notifications/test" | grep -q '"created":true'
curl --silent --show-error --fail --user "$AUTH" "$BASE_URL/api/admin/notifications?limit=5" | grep -q '"Test notification"'
echo "PASS admin notification creation and retrieval"

curl --silent --show-error --fail "$BASE_URL/api/showrooms" | python -c 'import json,sys; d=json.load(sys.stdin); assert len(d["showrooms"]) == 6; print("PASS six showroom seed records")'

curl --silent --show-error --fail -X POST "$BASE_URL/api/events" -H 'Content-Type: application/json' \
  -d '{"event":"page_view","showroom":"pvm","source":"smoke-test","campaign":"","qr":""}' | grep -q '"accepted":true'
echo "PASS event ingestion"

FEEDBACK_RESPONSE="$(curl --silent --show-error --fail -X POST "$BASE_URL/api/feedback" -H 'Content-Type: application/json' \
  -d '{"showroom":"pvm","rating":null,"message":"Automated PostgreSQL integration test feedback.","customer_name":"CI Test","phone":"919876543210"}')"
REFERENCE="$(printf '%s' "$FEEDBACK_RESPONSE" | python -c 'import json,sys; print(json.load(sys.stdin)["reference"])')"
[[ -n "$REFERENCE" ]]
curl --silent --show-error --fail --user "$AUTH" "$BASE_URL/api/admin/cases" | grep -q "$REFERENCE"
echo "PASS unrated customer feedback and case creation"

curl --silent --show-error --fail --user "$AUTH" -X PATCH "$BASE_URL/api/admin/cases/$REFERENCE" \
  -H 'Content-Type: application/json' -d '{"status":"assigned","assigned_to":"CI Test Agent","internal_note":"Automated test"}' | grep -q '"status":"assigned"'
curl --silent --show-error --fail --user "$AUTH" -X PATCH "$BASE_URL/api/admin/cases/$REFERENCE" \
  -H 'Content-Type: application/json' -d '{"status":"resolved","assigned_to":"CI Test Agent","internal_note":"Automated test resolved"}' | grep -q '"status":"resolved"'
echo "PASS case assignment and resolution lifecycle"

curl --silent --show-error --fail --user "$AUTH" "$BASE_URL/api/admin/notifications?limit=20" | grep -q '"Customer opened feedback page"'
echo "PASS customer activity creates admin notification"
echo "PostgreSQL integration smoke tests passed."
