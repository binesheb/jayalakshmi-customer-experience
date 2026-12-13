#!/usr/bin/env bash
set -Eeuo pipefail
REPO_URL="${REPO_URL:-https://github.com/binesheb/jayalakshmi-customer-experience.git}"
INSTALL_DIR="${INSTALL_DIR:-/opt/jayalakshmi-customer-experience}"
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
if [[ ! -f .env ]]; then
  cp .env.example .env
  sed -i 's|^ADMIN_USERNAME=.*|ADMIN_USERNAME=admin|' .env
  sed -i 's|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=admin|' .env
  chmod 600 .env
  FIRST_INSTALL="true"
fi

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
      echo "Username: admin"
      echo "Password: admin"
      echo "Login URL: http://SERVER-IP:$PORT/"
      echo "IMPORTANT: Change this default password before public launch."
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
