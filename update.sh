#!/usr/bin/env bash
# PostgreSQL-aware fast-forward updater. Preserves both database and branding volumes.
# This script is for upgrades only; use install.sh only for a new, empty deployment.
# Never add volume deletion or Docker-wide cleanup to this updater.
set -Eeuo pipefail
BRANCH="${UPDATE_BRANCH:-main}"
INSTALL_DIR="${INSTALL_DIR:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)}"
HEALTH_ATTEMPTS="${HEALTH_ATTEMPTS:-60}"
BACKUP_DIR="${BACKUP_DIR:-$INSTALL_DIR/backups}"
log(){ printf '\n[%s] %s\n' "$(date '+%F %T')" "$*"; }
die(){ printf '\nERROR: %s\n' "$*" >&2; exit 1; }
[[ "$EUID" -eq 0 ]] || die "Run with sudo: sudo bash update.sh"
for cmd in git docker curl flock; do command -v "$cmd" >/dev/null 2>&1 || die "Required command missing: $cmd"; done
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 is required."
[[ -d "$INSTALL_DIR/.git" && -f "$INSTALL_DIR/.env" ]] || die "Repository or .env missing at $INSTALL_DIR."
cd "$INSTALL_DIR"
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="$INSTALL_DIR"
[[ "$(git rev-parse --show-toplevel)" == "$INSTALL_DIR" ]] || die "Repository root mismatch."
[[ "$(git branch --show-current)" == "$BRANCH" ]] || die "Expected branch $BRANCH."
[[ -z "$(git status --porcelain)" ]] || { git status --short; die "Working tree is dirty; no changes made."; }
docker compose config --quiet || die "Compose configuration invalid."
docker compose config --services | grep -qx db || die "PostgreSQL db service missing."
docker compose config --services | grep -qx customer-experience || die "Application service missing."
APP_PORT="$(sed -n 's/^APP_PORT=//p' .env | tail -n1 | tr -d '\r ')"
[[ "$APP_PORT" =~ ^[0-9]{1,5}$ ]] && ((10#$APP_PORT>=1024 && 10#$APP_PORT<=65535)) || die "Invalid APP_PORT."
APP_PORT=$((10#$APP_PORT))
exec 9>"$INSTALL_DIR/.git/jayalakshmi-customer-experience-update.lock"
flock -n 9 || die "Another updater is running."
CURRENT="$(git rev-parse HEAD)"
git fetch --prune origin "$BRANCH"
REMOTE="$(git rev-parse "origin/$BRANCH")"
git merge-base --is-ancestor "$CURRENT" "$REMOTE" || [[ "$CURRENT" == "$REMOTE" ]] || die "Remote is not a fast-forward."
umask 077
mkdir -p "$BACKUP_DIR"; chmod 700 "$BACKUP_DIR"
BACKUP="$BACKUP_DIR/pre-update-$(date '+%Y%m%d-%H%M%S')-$(date +%s%N).sql"
# Require a running database and a non-empty logical backup before changing code.
if docker compose ps --status running --services | grep -qx db; then
  log "Creating PostgreSQL logical backup before update ..."
  docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$BACKUP"
  chmod 600 "$BACKUP"
  [[ -s "$BACKUP" ]] || die "PostgreSQL backup empty; update stopped."
else
  die "PostgreSQL is not running; refusing to update without a database backup."
fi
# Fast-forward only: refuse history rewrites or divergent production changes.
if [[ "$CURRENT" != "$REMOTE" ]]; then
  git merge --ff-only "$REMOTE"
fi
log "Building updated application image ..."
docker compose build customer-experience
log "Applying update to the application service ..."
docker compose up -d --no-deps customer-experience
# Recreate the frontend to load the current bind-mounted nginx config and upstream.
docker compose up -d --no-deps --force-recreate frontend
# Verify the application endpoint after the container replacement.
HEALTHY=false
for ((i=1;i<=HEALTH_ATTEMPTS;i++)); do
  if curl --silent --fail --max-time 5 "http://127.0.0.1:$APP_PORT/api/health" >/dev/null 2>&1; then HEALTHY=true; break; fi
  sleep 3
done
if [[ "$HEALTHY" != true ]]; then
  docker compose ps || true
  docker compose logs --tail=150 customer-experience || true
  die "Health check failed. PostgreSQL backup preserved at $BACKUP. Investigate before rollback."
fi
log "Update completed."
echo "Previous commit: $CURRENT"
echo "Current commit:  $(git rev-parse HEAD)"
echo "Health: http://127.0.0.1:$APP_PORT/api/health"
echo "PostgreSQL backup: $BACKUP"
docker compose ps
mapfile -t OLD < <(find "$BACKUP_DIR" -maxdepth 1 -type f -name 'pre-update-*.sql' -printf '%T@ %p\n' | sort -nr | awk 'NR>7 {sub(/^[^ ]+ /,""); print}')
if (("${#OLD[@]}" > 0)); then printf '%s\n' "${OLD[@]}" | while IFS= read -r file; do rm -f -- "$file"; done; fi
