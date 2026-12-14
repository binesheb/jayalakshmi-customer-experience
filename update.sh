#!/usr/bin/env bash
# Safe updater for Jayalakshmi Silks Customer Experience.
# Fast-forward only; preserve .env and the persistent SQLite volume.
set -Eeuo pipefail
# Use the protected .env as the sole Compose credential source.
unset ADMIN_PASSWORD

REPO_URL="${REPO_URL:-https://github.com/binesheb/jayalakshmi-customer-experience.git}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -d "$SCRIPT_DIR/.git" ]]; then DEFAULT_INSTALL_DIR="$SCRIPT_DIR"; else DEFAULT_INSTALL_DIR="/mnt/storage/appdata/jayalakshmi-customer-experience"; fi
INSTALL_DIR="${INSTALL_DIR:-$DEFAULT_INSTALL_DIR}"
BRANCH="${UPDATE_BRANCH:-main}"
HEALTH_PATH="/api/health"
HEALTH_ATTEMPTS="${HEALTH_ATTEMPTS:-40}"
HEALTH_DELAY="${HEALTH_DELAY:-3}"
BACKUP_DIR="${BACKUP_DIR:-$INSTALL_DIR/backups}"

log() { printf '\n[%s] %s\n' "$(date '+%F %T')" "$*"; }
die() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
[[ "$EUID" -eq 0 ]] || die "Run with sudo: sudo bash update.sh"
for cmd in git docker curl flock; do command -v "$cmd" >/dev/null 2>&1 || die "Required command '$cmd' is missing. Run install.sh first."; done
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 plugin is required."
[[ -d "$INSTALL_DIR/.git" ]] || die "Repository not found at $INSTALL_DIR. Set INSTALL_DIR to the existing checkout; updater will not clone another directory."
cd "$INSTALL_DIR"
INSTALL_DIR="$(pwd -P)"
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="$INSTALL_DIR"
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || die "Unable to identify Git repository."
[[ "$REPO_ROOT" == "$INSTALL_DIR" ]] || die "Repository root mismatch: $REPO_ROOT"
[[ -f docker-compose.yml && -f Dockerfile && -f .env ]] || die "docker-compose.yml, Dockerfile or .env is missing."
ADMIN_PASSWORD_CONFIG="$(sed -n 's/^ADMIN_PASSWORD=//p' .env | tail -n1 | tr -d '\r')"
[[ -n "$ADMIN_PASSWORD_CONFIG" ]] || die "ADMIN_PASSWORD is missing from .env. No update was attempted."
[[ "$ADMIN_PASSWORD_CONFIG" != "admin" ]] || die "Legacy default ADMIN_PASSWORD=admin detected. Rotate the administrator password and update .env before updating."
(( ${#ADMIN_PASSWORD_CONFIG} >= 16 )) || die "ADMIN_PASSWORD in .env must be at least 16 characters before updating."
unset ADMIN_PASSWORD_CONFIG
LOCK_FILE="/tmp/jayalakshmi-customer-experience-update.lock"
exec 9>"$LOCK_FILE"
flock -n 9 || die "Another update is already running."
[[ "$(git branch --show-current)" == "$BRANCH" ]] || die "Expected branch '$BRANCH'; current branch is $(git branch --show-current)."
if [[ -n "$(git status --porcelain)" ]]; then git status --short; die "Working tree has local changes. No deployment was attempted."; fi

APP_PORT="$(sed -n 's/^APP_PORT=//p' .env | tail -n1 | tr -d '\r ')"
[[ "$APP_PORT" =~ ^[0-9]{1,5}$ ]] && (( APP_PORT >= 1 && APP_PORT <= 65535 )) || die "APP_PORT in .env is invalid."
docker compose config --quiet || die "Compose configuration validation failed."
docker compose config --services | grep -qx customer-experience || die "Compose service customer-experience is not configured."

CURRENT_COMMIT="$(git rev-parse HEAD)"
log "Current version: $CURRENT_COMMIT"
git remote get-url origin >/dev/null 2>&1 || die "Git remote origin is not configured."
git fetch --prune origin "$BRANCH"
REMOTE_COMMIT="$(git rev-parse "origin/$BRANCH")"
if [[ "$CURRENT_COMMIT" != "$REMOTE_COMMIT" ]]; then
  git merge-base --is-ancestor "$CURRENT_COMMIT" "$REMOTE_COMMIT" || die "Remote branch is not a fast-forward. No reset/force operation was attempted."
fi

# If the old container is running, create a consistent SQLite online backup
# before pulling code or allowing a startup migration to run.
CONTAINER="jayalakshmi-customer-experience"
if docker inspect "$CONTAINER" >/dev/null 2>&1 && [[ "$(docker inspect -f '{{.State.Running}}' "$CONTAINER" 2>/dev/null)" == "true" ]]; then
  mkdir -p "$BACKUP_DIR"
  chmod 700 "$BACKUP_DIR"
  BACKUP_FILE="$BACKUP_DIR/pre-update-$(date '+%Y%m%d-%H%M%S').db"
  log "Creating SQLite online backup before deployment ..."
  docker exec "$CONTAINER" python -c 'import sqlite3; src=sqlite3.connect("/data/customer-experience.db"); dst=sqlite3.connect("/tmp/customer-experience-pre-update.db"); src.backup(dst); dst.close(); src.close(); print("SQLite online backup completed")'
  docker cp "$CONTAINER:/tmp/customer-experience-pre-update.db" "$BACKUP_FILE"
  docker exec "$CONTAINER" rm -f /tmp/customer-experience-pre-update.db
  chmod 600 "$BACKUP_FILE"
  [[ -s "$BACKUP_FILE" ]] || die "Pre-update backup is missing or empty. Deployment stopped."
  log "Pre-update database backup saved: $BACKUP_FILE"
else
  log "No running application container found; skipping automatic pre-update database backup."
fi

if [[ "$CURRENT_COMMIT" != "$REMOTE_COMMIT" ]]; then
  log "Fast-forwarding to $REMOTE_COMMIT ..."
  git merge --ff-only "origin/$BRANCH"
else
  log "Already at latest origin/$BRANCH."
fi
UPDATED_COMMIT="$(git rev-parse HEAD)"

log "Building updated application image ..."
docker compose build customer-experience
log "Applying update to customer-experience only ..."
docker compose up -d --no-deps customer-experience

log "Waiting for health check at http://127.0.0.1:$APP_PORT$HEALTH_PATH ..."
HEALTHY="false"
for ((attempt=1; attempt<=HEALTH_ATTEMPTS; attempt++)); do
  if curl --silent --show-error --fail --max-time 5 "http://127.0.0.1:$APP_PORT$HEALTH_PATH" >/dev/null 2>&1; then HEALTHY="true"; break; fi
  sleep "$HEALTH_DELAY"
done
if [[ "$HEALTHY" != "true" ]]; then
  docker compose ps || true
  docker compose logs --tail=150 customer-experience || true
  die "Update was applied but health check failed. Data volume and pre-update backup were preserved. Diagnose before attempting rollback."
fi

log "Update completed successfully."
echo "Previous commit: $CURRENT_COMMIT"
echo "Current commit:  $UPDATED_COMMIT"
echo "Service:         $CONTAINER"
echo "Health:          http://127.0.0.1:$APP_PORT$HEALTH_PATH"
echo "Public dashboard: https://feedback.jayalakshmi.in/"
echo "Database backup: ${BACKUP_FILE:-not created (no running old container)}"
echo "Persistent Docker volume was preserved."
docker compose ps

# Retain the newest seven pre-update backups; older files are removed only
# from this dedicated backup directory, never from the Docker data volume.
if [[ -d "$BACKUP_DIR" ]]; then
  mapfile -t OLD_BACKUPS < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'pre-update-*.db' -printf '%T@ %p\n' | sort -nr | awk 'NR>7 {sub(/^[^ ]+ /,""); print}')
  if (("${#OLD_BACKUPS[@]}" > 0)); then printf '%s\n' "${OLD_BACKUPS[@]}" | while IFS= read -r f; do rm -f -- "$f"; done; fi
fi
