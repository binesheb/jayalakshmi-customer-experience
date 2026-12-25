#!/usr/bin/env bash
# Fresh PostgreSQL deployment. Does not import or touch legacy SQLite data.
# IMPORTANT: this is not an upgrade script. It refuses to overwrite an existing .env.
# Keep this script conservative: never delete Docker volumes or unrelated JSPL services here.
set -Eeuo pipefail
REPO_URL="${REPO_URL:-https://github.com/binesheb/jayalakshmi-customer-experience.git}"
BRANCH="${INSTALL_BRANCH:-main}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -f "$SCRIPT_DIR/docker-compose.yml" && -f "$SCRIPT_DIR/app/main.py" ]]; then
  INSTALL_DIR="$SCRIPT_DIR"
else
  INSTALL_DIR="${INSTALL_DIR:-/mnt/storage/appdata/jayalakshmi-customer-experience}"
fi
log(){ printf '\n[%s] %s\n' "$(date '+%F %T')" "$*"; }
die(){ printf '\nERROR: %s\n' "$*" >&2; exit 1; }
[[ "$EUID" -eq 0 ]] || die "Run with sudo: sudo bash install.sh"
for cmd in git docker curl python3 openssl; do command -v "$cmd" >/dev/null 2>&1 || die "Required command missing: $cmd"; done
docker compose version >/dev/null 2>&1 || die "Docker Compose v2 is required."
systemctl is-active --quiet docker || systemctl enable --now docker

# Reuse an existing repository checkout only when its worktree is clean.
# The install branch defaults to main; INSTALL_BRANCH is intended for controlled testing.
if [[ -d "$INSTALL_DIR/.git" ]]; then
  cd "$INSTALL_DIR"
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="$INSTALL_DIR"
  [[ -z "$(git status --porcelain)" ]] || die "Checkout has local modifications. Inspect them before installation."
  git fetch origin "$BRANCH"
  if git show-ref --verify --quiet "refs/heads/$BRANCH"; then
    git checkout "$BRANCH"
  else
    git checkout -b "$BRANCH" --track "origin/$BRANCH"
  fi
  git merge --ff-only "origin/$BRANCH" || die "Could not fast-forward to $BRANCH."
else
  [[ ! -e "$INSTALL_DIR" || -z "$(ls -A "$INSTALL_DIR" 2>/dev/null || true)" ]] || die "Install directory exists and is not empty: $INSTALL_DIR"
  mkdir -p "$(dirname "$INSTALL_DIR")"
  git clone --branch "$BRANCH" --single-branch "$REPO_URL" "$INSTALL_DIR"
  cd "$INSTALL_DIR"
fi
[[ "$(git branch --show-current)" == "$BRANCH" ]] || die "Expected branch $BRANCH."
[[ -f docker-compose.yml && -f Dockerfile && -f requirements.txt && -f nginx/default.conf ]] || die "Required project files are missing, including nginx/default.conf."
[[ ! -f .env ]] || die ".env already exists. This is a fresh installer; refusing to overwrite existing credentials or database settings."

echo
echo "Jayalakshmi Silks Customer Experience — fresh PostgreSQL installation"
echo "Enter an available TCP host port. The installer will test it before proceeding."
while true; do
  read -r -p "Application host port [3004]: " APP_PORT
  APP_PORT="${APP_PORT:-3004}"
  [[ "$APP_PORT" =~ ^[0-9]{1,5}$ ]] && (( 10#$APP_PORT >= 1024 && 10#$APP_PORT <= 65535 )) || { echo "Enter a valid unprivileged port from 1024 to 65535."; continue; }
  APP_PORT=$((10#$APP_PORT))
  if APP_PORT_CHECK="$APP_PORT" python3 - <<'PY'
import os, socket, sys
s=socket.socket()
try:
    s.bind(("0.0.0.0",int(os.environ["APP_PORT_CHECK"])))
except OSError:
    sys.exit(1)
finally:
    s.close()
PY
  then
    break
  fi
  echo "Port $APP_PORT is already in use or unavailable. Please choose another port."
done
read -r -p "Administrator username [admin]: " ADMIN_USERNAME
ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"
[[ "$ADMIN_USERNAME" =~ ^[A-Za-z0-9._@-]{3,64}$ ]] || die "Username must be 3-64 characters (letters, numbers, dot, underscore, @ or hyphen)."
# The requested admin/admin fallback is retained for initial bootstrap compatibility.
# Rotate this credential immediately after first login on any publicly reachable instance.
read -r -s -p "Administrator password [admin]: " ADMIN_PASSWORD
printf '\n'
ADMIN_PASSWORD="${ADMIN_PASSWORD:-admin}"
if [[ "$ADMIN_PASSWORD" != "admin" && ${#ADMIN_PASSWORD} -lt 12 ]]; then
  die "Choose a custom administrator password of at least 12 characters, or leave it blank to use the initial default admin/admin."
fi
# Generate a database-only secret; hexadecimal avoids URL/.env delimiter issues.
POSTGRES_PASSWORD="$(openssl rand -hex 32)"
umask 077
cat > .env <<ENV
APP_PORT=$APP_PORT
PUBLIC_BASE_URL=https://feedback.jayalakshmi.in
ADMIN_USERNAME=$ADMIN_USERNAME
ADMIN_PASSWORD=$ADMIN_PASSWORD
POSTGRES_DB=jayalakshmi_customer_experience
POSTGRES_USER=jcx_app
POSTGRES_PASSWORD=$POSTGRES_PASSWORD
APP_TIMEZONE=Asia/Kolkata
ENV
chmod 600 .env
# Keep the environment file private; it contains both administrator and database secrets.
log "Validating Docker Compose configuration ..."
docker compose config --quiet || die "Compose configuration is invalid."
log "Building the application image ..."
docker compose build customer-experience
log "Starting PostgreSQL, the application, and the isolated Nginx frontend ..."
docker compose up -d --remove-orphans
# Health is checked through the published frontend, not by bypassing the proxy.
HEALTHY=false
for ((i=1;i<=60;i++)); do
  if docker compose port frontend 80 2>/dev/null | grep -Eq ":(${APP_PORT})$" && curl --silent --fail --max-time 5 "http://127.0.0.1:$APP_PORT/api/health" >/dev/null 2>&1; then HEALTHY=true; break; fi
  sleep 3
done
if [[ "$HEALTHY" != true ]]; then
  docker compose ps || true
  docker compose logs --tail=150 db customer-experience frontend || true
  die "Health check failed. No volumes were deleted. Inspect logs and preserve .env."
fi
log "Fresh installation is healthy."
echo
echo "Installation directory: $INSTALL_DIR"
echo "Application port:      $APP_PORT"
echo "Health endpoint:       http://127.0.0.1:$APP_PORT/api/health"
echo "Public URL:            https://feedback.jayalakshmi.in"
if [[ "$APP_PORT" != "3004" ]]; then
  echo "ACTION REQUIRED: update the existing Mailcow Nginx upstream from port 3004 to $APP_PORT before public cutover."
fi
echo "Admin username:        $ADMIN_USERNAME"
echo "Admin password:        $ADMIN_PASSWORD"
echo
echo "SAVE THE ADMIN PASSWORD NOW. It is stored in .env and will not be displayed again."
echo "PostgreSQL and the application are isolated on an internal network; only the Nginx frontend publishes the host port."
echo "Generated .env permissions: 600"
docker compose ps
