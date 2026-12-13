#!/usr/bin/env bash
set -Eeuo pipefail
BASE_URL="${BASE_URL:-http://127.0.0.1:3004}"
echo "Checking $BASE_URL"
curl -fsS "$BASE_URL/api/health" | grep -q '"status":"ok'
echo "PASS health"
curl -fsS -X POST "$BASE_URL/api/events" -H 'Content-Type: application/json' \
  -d '{"event":"page_view","showroom":"palarivattom","source":"smoke-test","campaign":"","qr":""}' | grep -q '"accepted":true'
echo "PASS event ingestion"
curl -fsS -X POST "$BASE_URL/api/feedback" -H 'Content-Type: application/json' \
  -d '{"showroom":"palarivattom","rating":5,"message":"Automated smoke test feedback"}' | grep -q '"reference":"JS-'
echo "PASS feedback submission"
echo "Smoke tests passed."
