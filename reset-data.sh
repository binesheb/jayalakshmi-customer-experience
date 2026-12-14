#!/usr/bin/env bash
# DESTRUCTIVE: resets all Customer Experience feedback, analytics and configuration data.
set -Eeuo pipefail
[[ "${EUID}" -eq 0 ]] || { echo "Run with sudo: sudo bash reset-data.sh" >&2; exit 1; }
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -d "$SCRIPT_DIR/.git" ]]; then INSTALL_DIR="$SCRIPT_DIR"; else INSTALL_DIR="/mnt/storage/appdata/jayalakshmi-customer-experience"; fi
INSTALL_DIR="${INSTALL_DIR:-$SCRIPT_DIR}"
[[ -f "$INSTALL_DIR/docker-compose.yml" && -f "$INSTALL_DIR/.env" ]] || { echo "Repository or .env not found at $INSTALL_DIR. Nothing changed." >&2; exit 1; }
cd "$INSTALL_DIR"
APP_PORT="$(sed -n 's/^APP_PORT=//p' .env | tail -n1 | tr -d '\r ')"
[[ "$APP_PORT" =~ ^[0-9]{1,5}$ ]] && (( APP_PORT >= 1 && APP_PORT <= 65535 )) || { echo "APP_PORT in .env is invalid. Nothing changed." >&2; exit 1; }
echo
echo "WARNING: This permanently deletes ALL Customer Experience data:"
echo " - customer feedback and case history"
echo " - analytics and event records"
echo " - showroom configuration and aliases"
echo " - administrator credential record (will be reseeded as admin/admin)"
echo " - department and staff accounts"
echo
echo "This affects only Docker volumes declared by this Compose project."
echo "It does not delete this Git repository or other Docker projects."
read -r -p "Type RESET-ALL-CUSTOMER-DATA to continue: " CONFIRM
[[ "$CONFIRM" == "RESET-ALL-CUSTOMER-DATA" ]] || { echo "Cancelled. No data was deleted."; exit 0; }
umask 077
touch .env
set_env_value() {
  local key="$1" value="$2" tmp
  tmp="$(mktemp)"
  if grep -q "^\${key}=" .env; then
    awk -v key="$key" -v value="$value" 'BEGIN { FS=OFS="=" } $1==key { $0=key "=" value; found=1 } { print } END { if (!found) print key "=" value }' .env > "$tmp"
  else
    cat .env > "$tmp"; printf '%s=%s\n' "$key" "$value" >> "$tmp"
  fi
  cat "$tmp" > .env; rm -f "$tmp"
}
set_env_value ADMIN_USERNAME admin
set_env_value ADMIN_PASSWORD admin
chmod 600 .env
echo "Stopping the application and deleting its Compose-managed data volume..."
docker compose down -v
echo "Building and starting a clean installation..."
docker compose up -d --build
echo "Waiting for the new database and application..."
healthy=false
for attempt in $(seq 1 40); do
  if curl --silent --show-error --fail --max-time 5 "http://127.0.0.1:$APP_PORT/api/health" >/dev/null 2>&1; then healthy=true; break; fi
  sleep 3
done
if [[ "$healthy" != true ]]; then
  docker compose ps || true
  docker compose logs --tail=120 customer-experience || true
  echo "RESET FAILED: health check did not pass. Inspect logs." >&2
  exit 1
fi
status="$(curl --silent --show-error -o /dev/null -w '%{http_code}' --user admin:admin "http://127.0.0.1:$APP_PORT/api/admin/summary")"
if [[ "$status" != "200" ]]; then
  echo "RESET INCOMPLETE: health is good but admin/admin returned HTTP $status." >&2
  docker compose logs --tail=120 customer-experience || true
  exit 1
fi
echo
echo "RESET COMPLETE"
echo "Dashboard: http://SERVER-IP:$APP_PORT/"
echo "Username:  admin"
echo "Password:  admin"
echo "Admin API authentication: HTTP 200"
echo "Change the default password immediately after sign-in, before public exposure."
docker compose ps
