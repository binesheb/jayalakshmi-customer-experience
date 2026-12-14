#!/usr/bin/env bash
# Safe updater for Jayalakshmi Silks Customer Experience.
# Run from the repository: sudo bash update.sh
set -Eeuo pipefail

REPO_URL="${REPO_URL:-https://github.com/binesheb/jayalakshmi-customer-experience.git}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -d "$SCRIPT_DIR/.git" ]]; then
  DEFAULT_INSTALL_DIR="$SCRIPT_DIR"
else
  DEFAULT_INSTALL_DIR="/mnt/storage/appdata/jayalakshmi-customer-experience"
fi
INSTALL_DIR="${INSTALL_DIR:-$DEFAULT_INSTALL_DIR}"
BRANCH="${UPDATE_BRANCH:-main}"
HEALTH_PATH="/api/health"
HEALTH_ATTEMPTS="${HEALTH_ATTEMPTS:-40}"
HEALTH_DELAY="${HEALTH_DELAY:-3}"

log() { printf '\n[%s] %s\n' "$(date '+%F %T')" "$*"; }
die() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

[[ "${EUID}" -eq 0 ]] || die "Run with sudo: sudo bash update.sh"
for cmd in git docker curl flock; do
  command -v "$cmd" >/dev/null 2>&1 || die "Required command '$cmd' is missing. Run install.sh first."
done
docker compose version >/dev/null 2>&1 || die "Docker Compose plugin is required."

[[ -d "$INSTALL_DIR/.git" ]] || die "Repository not found at $INSTALL_DIR. Set INSTALL_DIR to the existing clone; update.sh will not clone or overwrite a different directory."
cd "$INSTALL_DIR"
INSTALL_DIR="$(pwd -P)"
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=safe.directory
export GIT_CONFIG_VALUE_0="$INSTALL_DIR"

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)" || die "Unable to identify the Git repository."
[[ "$REPO_ROOT" == "$INSTALL_DIR" ]] || die "Repository root mismatch: expected $INSTALL_DIR, found $REPO_ROOT."

[[ -f docker-compose.yml ]] || die "docker-compose.yml is missing."
[[ -f .env ]] || die ".env is missing in $INSTALL_DIR. No files or containers were changed. Restore the existing .env or run install.sh from this repository directory to initialise configuration."
[[ -f Dockerfile ]] || die "Dockerfile is missing."

LOCK_FILE="/tmp/jayalakshmi-customer-experience-update.lock"
exec 9>"$LOCK_FILE"
flock -n 9 || die "Another update is already running."

CURRENT_BRANCH="$(git branch --show-current)"
[[ "$CURRENT_BRANCH" == "$BRANCH" ]] || die "Expected branch '$BRANCH' but found '$CURRENT_BRANCH'. Switch branches manually before updating."

if [[ -n "$(git status --porcelain)" ]]; then
  git status --short
  die "Working tree has local changes. Commit or safely back them up before updating; no files were changed."
fi

CURRENT_COMMIT="$(git rev-parse HEAD)"
log "Current version: $CURRENT_COMMIT"
log "Checking remote updates from origin/$BRANCH ..."

git remote get-url origin >/dev/null 2>&1 || die "Git remote 'origin' is not configured."
REMOTE_URL="$(git remote get-url origin)"
[[ "$REMOTE_URL" == "$REPO_URL" || "$REMOTE_URL" == "git@github.com:binesheb/jayalakshmi-customer-experience.git" ]] || log "Notice: origin is configured as $REMOTE_URL"

git fetch --prune origin "$BRANCH"
REMOTE_COMMIT="$(git rev-parse "origin/$BRANCH")"

if [[ "$CURRENT_COMMIT" == "$REMOTE_COMMIT" ]]; then
  log "Already up to date. Rebuilding/restarting the service anyway."
else
  git merge-base --is-ancestor "$CURRENT_COMMIT" "$REMOTE_COMMIT" || die "Remote branch is not a fast-forward of this checkout. No reset or forced update was attempted."
  log "Fast-forwarding to $REMOTE_COMMIT ..."
  git merge --ff-only "origin/$BRANCH"
fi

UPDATED_COMMIT="$(git rev-parse HEAD)"
log "Validating Docker Compose configuration ..."
docker compose config --quiet || die "Compose configuration validation failed. Existing containers have not been intentionally stopped."

log "Building updated application image ..."
docker compose build customer-experience

log "Applying update and restarting the application ..."
# Deliberately do not use 'down -v', 'down', or volume deletion.
docker compose up -d --no-deps customer-experience

APP_PORT="$(sed -n 's/^APP_PORT=//p' .env | tail -n 1 | tr -d '\r' | tr -d ' ')"
APP_PORT="${APP_PORT:-}"
[[ "$APP_PORT" =~ ^[0-9]{1,5}$ ]] || die "APP_PORT is missing or invalid in .env. Re-run install.sh and enter a valid port."
(( APP_PORT >= 1 && APP_PORT <= 65535 )) || die "APP_PORT is outside the valid TCP port range."

log "Waiting for health check at http://127.0.0.1:$APP_PORT$HEALTH_PATH ..."
HEALTHY="false"
for ((attempt=1; attempt<=HEALTH_ATTEMPTS; attempt++)); do
  if curl --silent --show-error --fail --max-time 5 "http://127.0.0.1:$APP_PORT$HEALTH_PATH" >/dev/null 2>&1; then
    HEALTHY="true"
    break
  fi
  sleep "$HEALTH_DELAY"
done

if [[ "$HEALTHY" != "true" ]]; then
  echo
  docker compose ps || true
  docker compose logs --tail=120 customer-experience || true
  die "Health check failed. The update was applied but the service did not become healthy. Data volumes were not deleted; inspect logs before taking further action."
fi

log "Update completed successfully."
echo "Previous commit: $CURRENT_COMMIT"
echo "Current commit:  $UPDATED_COMMIT"
echo "Service:         jayalakshmi-customer-experience"
echo "Admin dashboard: https://feedback.jayalakshmi.in/"
echo "Department portal: https://feedback.jayalakshmi.in/userlogin"
echo "Customer portal: https://feedback.jayalakshmi.in/pvm"
echo "Health:          http://SERVER-IP:$APP_PORT$HEALTH_PATH"
echo
docker compose ps
echo
echo "Persistent Docker volume was preserved. No volume deletion was performed."
