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

FIRST_INSTALL="false"
umask 077
if [[ ! -f .env ]]; then
  if [[ -f .env.example ]]; then cp .env.example .env; else touch .env; fi
  FIRST_INSTALL="true"
fi

# Add missing settings and replace the example password with a unique secret.
set_env_default() {
  local key="$1" value="$2" current
  if grep -q "^${key}=" .env; then
    current="$(sed -n "s/^${key}=//p" .env | tail -n1 | tr -d "\r")"
    if [[ -z "$current" || "$current" == "CHANGE-THIS-TO-A-LONG-RANDOM-PASSWORD" ]]; then
      sed -i "s|^${key}=.*|${key}=${value}|" .env
    fi
  else
    printf "%s=%s\n" "$key" "$value" >> .env
  fi
}
BOOTSTRAP_PASSWORD="$(openssl rand -hex 24 2>/dev/null || od -An -N24 -tx1 /dev/urandom | tr -d " \n")"
set_env_default ADMIN_USERNAME admin
set_env_default ADMIN_PASSWORD "$BOOTSTRAP_PASSWORD"
set_env_default APP_PORT 3004
set_env_default APP_TIMEZONE Asia/Kolkata
chmod 600 .env

docker compose up -d --build
PORT="$(sed -n 's/^APP_PORT=//p' .env | tail -n1)"
PORT="${PORT:-3004}"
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
      echo "Password: $(sed -n 's/^ADMIN_PASSWORD=//p' .env | tail -n1)"
      echo "Login URL: http://SERVER-IP:$PORT/"
      echo "IMPORTANT: Store this password securely. Change it if it has been shared."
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
