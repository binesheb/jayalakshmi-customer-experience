#!/usr/bin/env bash
# DESTRUCTIVE: permanently resets Customer Experience application data.
# Creates an SQLite online backup outside the Docker volume before deletion.
set -Eeuo pipefail
# Use the protected .env as the sole Compose credential source; do not let an inherited shell variable override a newly generated reset password.
unset ADMIN_PASSWORD

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -d "$SCRIPT_DIR/.git" ]]; then DEFAULT_INSTALL_DIR="$SCRIPT_DIR"; else DEFAULT_INSTALL_DIR="/mnt/storage/appdata/jayalakshmi-customer-experience"; fi
INSTALL_DIR="${INSTALL_DIR:-$DEFAULT_INSTALL_DIR}"
CONTAINER="jayalakshmi-customer-experience"

log() { printf '\n[%s] %s\n' "$(date '+%F %T')" "$*"; }
die() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
[[ "$EUID" -eq 0 ]] || die "Run with sudo: sudo bash reset-data.sh"
for cmd in docker curl; do command -v "$cmd" >/dev/null 2>&1 || die "Required command '$cmd' is missing."; done
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 plugin is required."
[[ -d "$INSTALL_DIR/.git" && -f "$INSTALL_DIR/docker-compose.yml" && -f "$INSTALL_DIR/.env" ]] || die "Expected repository and .env not found at $INSTALL_DIR. Nothing changed."
cd "$INSTALL_DIR"
INSTALL_DIR="$(pwd -P)"
[[ "$(docker compose config --services | grep -c .)" -eq 1 ]] || die "Reset script expects exactly one Compose service. Review the project before proceeding."
docker compose config --services | grep -qx customer-experience || die "Expected customer-experience Compose service is missing."
docker compose config --quiet || die "Compose configuration is invalid."
APP_PORT="$(sed -n 's/^APP_PORT=//p' .env | tail -n1 | tr -d '\r ')"
[[ "$APP_PORT" =~ ^[0-9]{1,5}$ ]] && (( APP_PORT >= 1 && APP_PORT <= 65535 )) || die "APP_PORT in .env is invalid."

echo
echo "!!!!!!!!!!!!!!!!!!!!!! DESTRUCTIVE OPERATION !!!!!!!!!!!!!!!!!!!!!!"
echo "This permanently resets the Customer Experience application's data:"
echo " - customer feedback, case history and analytics"
echo " - showroom records, aliases and application settings"
echo " - administrator and department accounts/sessions"
echo " - uploaded branding files"
echo
echo "The Git repository, .env file, Mailcow and other Docker projects are not targets."
echo "A protected SQLite backup will be created in:"
echo "  $INSTALL_DIR/backups/pre-reset-<timestamp>.db"
echo "This backup contains customer personal data. Secure it and remove it only"
echo "under the company's data-retention policy."
echo
read -r -p "Type RESET-ALL-CUSTOMER-DATA to continue: " CONFIRM
[[ "$CONFIRM" == "RESET-ALL-CUSTOMER-DATA" ]] || { echo "Cancelled. No data was deleted."; exit 0; }
read -r -p "Type the exact install directory ($INSTALL_DIR) to confirm: " PATH_CONFIRM
[[ "$PATH_CONFIRM" == "$INSTALL_DIR" ]] || { echo "Directory confirmation did not match. Cancelled."; exit 0; }

# Discover and validate the exact /data named volume before stopping anything.
VOLUME_NAME=""
if docker inspect "$CONTAINER" >/dev/null 2>&1; then
  VOLUME_NAME="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/data"}}{{if eq .Type "volume"}}{{.Name}}{{end}}{{end}}{{end}}' "$CONTAINER")"
fi
[[ -n "$VOLUME_NAME" ]] || die "Could not identify the application's named /data volume from its container. Nothing was deleted."
VOLUME_PROJECT="$(docker volume inspect -f '{{index .Labels "com.docker.compose.project"}}' "$VOLUME_NAME" 2>/dev/null || true)"
VOLUME_KEY="$(docker volume inspect -f '{{index .Labels "com.docker.compose.volume"}}' "$VOLUME_NAME" 2>/dev/null || true)"
[[ "$VOLUME_PROJECT" == "$(basename "$INSTALL_DIR" | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9_-')" || "$VOLUME_KEY" == "customer_experience_data" ]] || die "Volume labels do not identify this app's customer_experience_data volume. Refusing to delete '$VOLUME_NAME'."

mkdir -p "$INSTALL_DIR/backups"
chmod 700 "$INSTALL_DIR/backups"
BACKUP_FILE="$INSTALL_DIR/backups/pre-reset-$(date '+%Y%m%d-%H%M%S').db"

if [[ "$(docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null || echo false)" == "true" ]]; then
  log "Creating consistent SQLite online backup before reset ..."
  docker exec "$CONTAINER" python -c 'import sqlite3; src=sqlite3.connect("/data/customer-experience.db"); dst=sqlite3.connect("/tmp/customer-experience-pre-reset.db"); src.backup(dst); dst.close(); src.close(); print("SQLite online backup completed")'
  docker cp "$CONTAINER:/tmp/customer-experience-pre-reset.db" "$BACKUP_FILE"
  docker exec "$CONTAINER" rm -f /tmp/customer-experience-pre-reset.db
  chmod 600 "$BACKUP_FILE"
  [[ -s "$BACKUP_FILE" ]] || die "Backup file is missing or empty. Refusing to delete application data."
else
  die "Application container is not running, so an online database backup could not be created. Restore service/backup first; nothing was deleted."
fi

log "Stopping and removing only the Customer Experience service container ..."
docker compose stop customer-experience
docker compose rm -f customer-experience

log "Removing only the validated application data volume: $VOLUME_NAME"
# Generate a new one-time administrator password for the clean database.
NEW_ADMIN_PASSWORD="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
TMP_ENV="$(mktemp)"
awk -v value="$NEW_ADMIN_PASSWORD" 'BEGIN { FS=OFS="=" } $1=="ADMIN_PASSWORD" { print "ADMIN_PASSWORD=" value; found=1; next } { print } END { if (!found) print "ADMIN_PASSWORD=" value }' .env > "$TMP_ENV"
cat "$TMP_ENV" > .env
rm -f "$TMP_ENV"
chmod 600 .env

docker volume rm "$VOLUME_NAME"

log "Recreating a clean application database ..."
docker compose up -d --build customer-experience

HEALTHY="false"
for ((attempt=1; attempt<=40; attempt++)); do
  if curl --silent --show-error --fail --max-time 5 "http://127.0.0.1:$APP_PORT/api/health" >/dev/null 2>&1; then HEALTHY="true"; break; fi
  sleep 3
done
if [[ "$HEALTHY" != "true" ]]; then
  docker compose ps || true
  docker compose logs --tail=150 customer-experience || true
  die "Reset data volume was removed but the clean app did not become healthy. Pre-reset backup remains at $BACKUP_FILE."
fi

log "RESET COMPLETE"
echo "Dashboard:        https://feedback.jayalakshmi.in/"
echo "Fresh admin username: admin"
echo "Fresh admin password: $NEW_ADMIN_PASSWORD"
echo "Store this password in an approved password manager now."
echo "Pre-reset database backup: $BACKUP_FILE"
echo "Only the validated Customer Experience /data volume was deleted."
docker compose ps
