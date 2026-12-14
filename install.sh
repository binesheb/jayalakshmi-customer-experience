#!/usr/bin/env bash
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

if [[ "${EUID}" -ne 0 ]]; then echo "Run with sudo: sudo bash install.sh"; exit 1; fi

# Collect operator settings before changing the host.
while true; do
  read -r -p "Application host port (1-65535): " APP_PORT_INPUT
  if [[ "$APP_PORT_INPUT" =~ ^[0-9]{1,5}$ ]] && (( APP_PORT_INPUT >= 1 && APP_PORT_INPUT <= 65535 )); then break; fi
  echo "Enter a valid TCP port between 1 and 65535."
done
while true; do
  read -r -p "Admin username: " ADMIN_USERNAME_INPUT
  if [[ "$ADMIN_USERNAME_INPUT" =~ ^[A-Za-z0-9._@-]{3,64}$ ]]; then break; fi
  echo "Use 3-64 characters: letters, numbers, dot, underscore, @ or hyphen."
done
while true; do
  read -r -s -p "Admin password (12-128 characters; no spaces): " ADMIN_PASSWORD_INPUT; echo
  if [[ "$ADMIN_PASSWORD_INPUT" =~ ^[A-Za-z0-9!%+=,:._@-]{12,128}$ ]]; then
    read -r -s -p "Confirm admin password: " ADMIN_PASSWORD_CONFIRM; echo
    [[ "$ADMIN_PASSWORD_INPUT" == "$ADMIN_PASSWORD_CONFIRM" ]] && break
    echo "Passwords do not match. Try again."
  else
    echo "Use 12-128 characters from A-Z, a-z, 0-9 and ! % + = , : . _ @ -."
  fi
done
unset ADMIN_PASSWORD_CONFIRM
if command -v python3 >/dev/null 2>&1; then
  if ! APP_PORT_CHECK="$APP_PORT_INPUT" python3 -c 'import os,socket,sys; s=socket.socket(); s.bind(("0.0.0.0",int(os.environ["APP_PORT_CHECK"]))); s.close()' 2>/dev/null; then
    echo "Port $APP_PORT_INPUT is already in use. Choose another port; nothing has been installed." >&2; exit 1
  fi
fi
PACKAGES=()
command -v git >/dev/null || PACKAGES+=(git)
command -v curl >/dev/null || PACKAGES+=(curl)
if ! command -v docker >/dev/null; then
  PACKAGES+=(docker.io docker-compose-v2)
elif ! docker compose version >/dev/null 2>&1; then
  PACKAGES+=(docker-compose-v2)
fi
if [[ "${#PACKAGES[@]}" -gt 0 ]]; then
  apt-get update
  apt-get install -y "${PACKAGES[@]}"
fi
systemctl enable --now docker
docker compose version >/dev/null 2>&1 || { echo "Docker Compose plugin installation failed."; exit 1; }

if [[ -d "$INSTALL_DIR/.git" ]]; then
  if [[ -n "${SUDO_USER:-}" ]] && command -v runuser >/dev/null; then
    runuser -u "$SUDO_USER" -- git -C "$INSTALL_DIR" fetch origin
    runuser -u "$SUDO_USER" -- git -C "$INSTALL_DIR" checkout "$BRANCH"
    runuser -u "$SUDO_USER" -- git -C "$INSTALL_DIR" pull --ff-only origin "$BRANCH"
  else
    git -C "$INSTALL_DIR" fetch origin
    git -C "$INSTALL_DIR" checkout "$BRANCH"
    git -C "$INSTALL_DIR" pull --ff-only origin "$BRANCH"
  fi
else
  mkdir -p "$(dirname "$INSTALL_DIR")"
  git clone --branch "$BRANCH" "$REPO_URL" "$INSTALL_DIR"
fi
cd "$INSTALL_DIR"

FIRST_INSTALL="true"
umask 077
touch .env
set_env_value() {
  local key="$1" value="$2" tmp
  tmp="$(mktemp)"
  if grep -q "^${key}=" .env; then
    awk -v key="$key" -v value="$value" 'BEGIN { FS=OFS="=" } $1==key { $0=key "=" value; found=1 } { print } END { if (!found) print key "=" value }' .env > "$tmp"
  else
    cat .env > "$tmp"; printf '%s=%s\n' "$key" "$value" >> "$tmp"
  fi
  cat "$tmp" > .env; rm -f "$tmp"
}
set_env_value APP_PORT "$APP_PORT_INPUT"
set_env_value ADMIN_USERNAME "$ADMIN_USERNAME_INPUT"
set_env_value ADMIN_PASSWORD "$ADMIN_PASSWORD_INPUT"
set_env_value APP_TIMEZONE "${APP_TIMEZONE:-Asia/Kolkata}"
unset ADMIN_PASSWORD_INPUT
chmod 600 .env

docker compose up -d --build
PORT="$APP_PORT_INPUT"
for attempt in $(seq 1 40); do
  if curl -fsS "http://127.0.0.1:$PORT/api/health" >/dev/null; then
    echo "Customer Experience is healthy on port $PORT."
    echo "Dashboard: http://SERVER-IP:$PORT/"
    echo "Palarivattom: http://SERVER-IP:$PORT/palarivattom"
    if [[ "$FIRST_INSTALL" == "true" ]]; then
      echo
      echo "============================================================"
      echo " FIRST-INSTALL ADMIN LOGIN"
      echo "============================================================"
      echo "Username: $(sed -n 's/^ADMIN_USERNAME=//p' .env | tail -n1)"
      echo "Password: (not displayed; use the password entered during installation)"
      echo "Login URL: http://SERVER-IP:$PORT/"
      echo "IMPORTANT: Store the password you entered securely."
      echo "Credentials are stored in $INSTALL_DIR/.env (mode 600)."
      echo "============================================================"
    fi
    exit 0
  fi
  sleep 3
done
docker compose ps
docker compose logs --tail=100 customer-experience
echo "Health check failed. Review logs above." >&2
exit 1
