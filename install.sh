#!/usr/bin/env bash
# Fresh installer / safe re-installer for Jayalakshmi Silks Customer Experience.
# Existing .env values are preserved; existing database volumes are never removed.
set -Eeuo pipefail

REPO_URL="${REPO_URL:-https://github.com/binesheb/jayalakshmi-customer-experience.git}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ -d "$SCRIPT_DIR/.git" ]]; then
  DEFAULT_INSTALL_DIR="$SCRIPT_DIR"
else
  DEFAULT_INSTALL_DIR="/mnt/storage/appdata/jayalakshmi-customer-experience"
fi
INSTALL_DIR="${INSTALL_DIR:-$DEFAULT_INSTALL_DIR}"
BRANCH="${INSTALL_BRANCH:-main}"
ADMIN_PASSWORD_INPUT="${ADMIN_PASSWORD:-}"
unset ADMIN_PASSWORD

log() { printf '\n[%s] %s\n' "$(date '+%F %T')" "$*"; }
die() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }
[[ "$EUID" -eq 0 ]] || die "Run with sudo: sudo bash install.sh"

# Never silently reuse a different directory or overwrite a dirty checkout.
if [[ -e "$INSTALL_DIR" && ! -d "$INSTALL_DIR" ]]; then
  die "Install path exists but is not a directory: $INSTALL_DIR"
fi
if [[ -d "$INSTALL_DIR" && ! -d "$INSTALL_DIR/.git" && -n "$(ls -A "$INSTALL_DIR" 2>/dev/null || true)" ]]; then
  die "$INSTALL_DIR is non-empty and is not a Git checkout. Choose a new INSTALL_DIR; nothing was changed."
fi

read -r -p "Application host port (1-65535) [3004]: " APP_PORT_INPUT
APP_PORT_INPUT="${APP_PORT_INPUT:-3004}"
[[ "$APP_PORT_INPUT" =~ ^[0-9]{1,5}$ ]] && (( APP_PORT_INPUT >= 1 && APP_PORT_INPUT <= 65535 )) || die "Enter a valid TCP port between 1 and 65535."

PACKAGES=()
command -v git >/dev/null 2>&1 || PACKAGES+=(git)
command -v curl >/dev/null 2>&1 || PACKAGES+=(curl)
if ! command -v docker >/dev/null 2>&1; then
  PACKAGES+=(docker.io docker-compose-v2)
elif ! docker compose version >/dev/null 2>&1; then
  PACKAGES+=(docker-compose-v2)
fi
if (("${#PACKAGES[@]}" > 0)); then
  apt-get update
  apt-get install -y "${PACKAGES[@]}"
fi
systemctl enable --now docker
docker compose version >/dev/null 2>&1 || die "Docker Compose plugin installation failed."

if [[ -d "$INSTALL_DIR/.git" ]]; then
  cd "$INSTALL_DIR"
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=safe.directory GIT_CONFIG_VALUE_0="$INSTALL_DIR"
  [[ -z "$(git status --porcelain)" ]] || die "Existing checkout has local changes. Inspect and preserve them before installing/updating."
  git fetch origin "$BRANCH"
  git checkout "$BRANCH"
  git merge --ff-only "origin/$BRANCH" || die "Existing checkout cannot be fast-forwarded. Use update.sh after resolving Git history."
else
  mkdir -p "$(dirname "$INSTALL_DIR")"
  git clone --branch "$BRANCH" "$REPO_URL" "$INSTALL_DIR"
fi
cd "$INSTALL_DIR"

[[ -f docker-compose.yml && -f Dockerfile ]] || die "Repository is missing docker-compose.yml or Dockerfile."
FIRST_ENV="false"
ADMIN_PASSWORD_GENERATED="false"
if [[ ! -f .env ]]; then
  FIRST_ENV="true"
  umask 077
  if [[ -n "$ADMIN_PASSWORD_INPUT" ]]; then
    GENERATED_ADMIN_PASSWORD="$ADMIN_PASSWORD_INPUT"
  else
    ADMIN_PASSWORD_GENERATED="true"
  if [[ -n "$ADMIN_PASSWORD_INPUT" ]]; then
    GENERATED_ADMIN_PASSWORD="$ADMIN_PASSWORD_INPUT"
  else
    GENERATED_ADMIN_PASSWORD="$(od -An -N24 -tx1 /dev/urandom | tr -d '[:space:]')"
    ADMIN_PASSWORD_GENERATED="true"
  fi
  printf 'ADMIN_PASSWORD=%s\n' "$GENERATED_ADMIN_PASSWORD"
APP_PORT=3004
PUBLIC_BASE_URL=https://feedback.jayalakshmi.in
ADMIN_USERNAME=admin
ADMIN_PASSWORD=$GENERATED_ADMIN_PASSWORD
APP_TIMEZONE=Asia/Kolkata
ENV
fi

# Preserve existing secrets and settings. Only update the requested host port;
# add missing non-secret defaults without replacing existing values.
set_env_value() {
  local key="$1" value="$2" tmp
  tmp="$(mktemp)"
  if grep -q "^\${key}=" .env; then
    awk -v key="$key" -v value="$value" 'BEGIN { FS=OFS="=" } $1==key { $0=key "=" value; found=1 } { print } END { if (!found) print key "=" value }' .env > "$tmp"
  else
    cat .env > "$tmp"
    printf '%s=%s\n' "$key" "$value" >> "$tmp"
  fi
  cat "$tmp" > .env
  rm -f "$tmp"
}
set_default_if_missing() {
  local key="$1" value="$2"
  grep -q "^\${key}=" .env || printf '%s=%s\n' "$key" "$value" >> .env
}
set_env_value APP_PORT "$APP_PORT_INPUT"
set_default_if_missing PUBLIC_BASE_URL "${PUBLIC_BASE_URL:-https://feedback.jayalakshmi.in}"
set_default_if_missing ADMIN_USERNAME admin
if ! grep -q "^ADMIN_PASSWORD=" .env; then
  GENERATED_ADMIN_PASSWORD="$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')"
  printf 'ADMIN_PASSWORD=%s\n' "$GENERATED_ADMIN_PASSWORD" >> .env
  ADMIN_PASSWORD_GENERATED="true"
fi
if grep -q '^ADMIN_PASSWORD=admin$' .env; then
  die "Legacy default ADMIN_PASSWORD=admin detected. Rotate the existing administrator password through the dashboard, then update .env with the new value before deployment. No containers were restarted."
fi
set_default_if_missing APP_TIMEZONE "${APP_TIMEZONE:-Asia/Kolkata}"
chmod 600 .env

# Port check after packages are installed and before starting containers.
if command -v python3 >/dev/null 2>&1; then
  APP_PORT_CHECK="$APP_PORT_INPUT" python3 - <<'PY'
import os, socket, sys
port = int(os.environ["APP_PORT_CHECK"])
s = socket.socket()
try:
    s.bind(("0.0.0.0", port))
except OSError as exc:
    print(f"ERROR: Port {port} cannot be bound ({exc}). Check the existing service; no container was started.", file=sys.stderr)
    sys.exit(1)
finally:
    s.close()
PY
fi

log "Validating Compose configuration ..."
docker compose config --quiet || die "Compose configuration is invalid."
log "Building and starting the Customer Experience service ..."
docker compose up -d --build customer-experience

HEALTHY="false"
for ((attempt=1; attempt<=40; attempt++)); do
  if curl --silent --show-error --fail --max-time 5 "http://127.0.0.1:$APP_PORT_INPUT/api/health" >/dev/null 2>&1; then
    HEALTHY="true"
    break
  fi
  sleep 3
done

if [[ "$HEALTHY" != "true" ]]; then
  docker compose ps || true
  docker compose logs --tail=120 customer-experience || true
  die "Health check failed. Existing volumes were not removed; inspect logs before retrying."
fi

log "Installation/startup completed and health check passed."
echo "Install directory: $INSTALL_DIR"
echo "Service:           customer-experience"
echo "Health:            http://127.0.0.1:$APP_PORT_INPUT/api/health"
echo "Admin dashboard:   ${PUBLIC_BASE_URL:-https://feedback.jayalakshmi.in}/"
echo "Department portal: ${PUBLIC_BASE_URL:-https://feedback.jayalakshmi.in}/userlogin"
echo
if [[ "$ADMIN_PASSWORD_GENERATED" == "true" ]]; then
  echo "A cryptographically random first-run administrator password was generated."
  echo "Username: ${ADMIN_USERNAME:-admin}"
  echo "Password: $GENERATED_ADMIN_PASSWORD"
  echo "Store this password in an approved password manager now."
  echo "IMPORTANT: this password seeds only a newly created database. Existing database credentials are never reset."
elif [[ "$FIRST_ENV" == "true" ]]; then
  echo "Administrator bootstrap credentials were supplied by the environment."
  echo "The database stores a password hash; later .env edits do not reset it."
else
  echo "Existing .env preserved (except APP_PORT). Existing admin credentials were not reset."
fi
echo "No Docker volume was deleted."
docker compose ps
 .env; then
  die "Legacy default ADMIN_PASSWORD=admin detected. Rotate the existing administrator password through the dashboard first, then update .env with the new value. No containers were restarted."
fi
set_default_if_missing APP_TIMEZONE "${APP_TIMEZONE:-Asia/Kolkata}"
chmod 600 .env

# Port check after packages are installed and before starting containers.
if command -v python3 >/dev/null 2>&1; then
  APP_PORT_CHECK="$APP_PORT_INPUT" python3 - <<'PY'
import os, socket, sys
port = int(os.environ["APP_PORT_CHECK"])
s = socket.socket()
try:
    s.bind(("0.0.0.0", port))
except OSError as exc:
    print(f"ERROR: Port {port} cannot be bound ({exc}). Check the existing service; no container was started.", file=sys.stderr)
    sys.exit(1)
finally:
    s.close()
PY
fi

log "Validating Compose configuration ..."
docker compose config --quiet || die "Compose configuration is invalid."
log "Building and starting the Customer Experience service ..."
docker compose up -d --build customer-experience

HEALTHY="false"
for ((attempt=1; attempt<=40; attempt++)); do
  if curl --silent --show-error --fail --max-time 5 "http://127.0.0.1:$APP_PORT_INPUT/api/health" >/dev/null 2>&1; then
    HEALTHY="true"
    break
  fi
  sleep 3
done

if [[ "$HEALTHY" != "true" ]]; then
  docker compose ps || true
  docker compose logs --tail=120 customer-experience || true
  die "Health check failed. Existing volumes were not removed; inspect logs before retrying."
fi

log "Installation/startup completed and health check passed."
echo "Install directory: $INSTALL_DIR"
echo "Service:           customer-experience"
echo "Health:            http://127.0.0.1:$APP_PORT_INPUT/api/health"
echo "Admin dashboard:   ${PUBLIC_BASE_URL:-https://feedback.jayalakshmi.in}/"
echo "Department portal: ${PUBLIC_BASE_URL:-https://feedback.jayalakshmi.in}/userlogin"
echo
if [[ "$FIRST_ENV" == "true" ]]; then
  echo "FIRST DATABASE SETUP: initial administrator seed values are admin / admin."
  echo "Change the default password immediately after first login."
  echo "The database stores the credential hash; later .env edits do not reset it."
else
  echo "Existing .env preserved (except APP_PORT). Existing admin credentials were not reset."
fi
echo "No Docker volume was deleted."
docker compose ps
