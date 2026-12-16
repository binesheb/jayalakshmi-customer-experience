# Fresh installation — PostgreSQL

## 1. Scope and data-loss warning

This guide is for a new PostgreSQL installation only. It creates a new empty PostgreSQL database and seeds six showroom identities plus the Customer Care department. It does not migrate or import the previous SQLite database.

**Do not use this guide to update an existing working installation.** Use `update.sh` for normal upgrades. The installer refuses to overwrite an existing `.env`; that protection must not be bypassed by deleting files or Docker volumes.

A genuinely fresh install must use a new, empty installation directory and a new Docker Compose project/volume namespace. If an application with this project name already exists on the host, stop and inventory it first. Never remove volumes until the business owner has approved data destruction and a verified backup exists.

## 2. Preconditions

- Ubuntu host with Docker Engine and Docker Compose v2.
- Git, curl, Python 3 and OpenSSL.
- Root/sudo access.
- An available TCP host port for the application (default 3004).
- Mailcow Nginx and TLS already configured for `feedback.jayalakshmi.in`.
- Adequate free disk space for PostgreSQL and branding volumes.
- A documented decision that this deployment starts with an empty PostgreSQL database.

## 3. Install from the canonical branch

```bash
sudo mkdir -p /mnt/storage/appdata
cd /mnt/storage/appdata
sudo git clone --branch main --single-branch \
  https://github.com/binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
sudo bash install.sh
```

The installer uses `main` by default. For a controlled test of another branch, set `INSTALL_BRANCH` explicitly; do not use a feature branch for production without review.

## 4. Installer prompts and generated configuration

The installer:

1. Checks Git, Docker, Compose v2, curl, Python 3 and OpenSSL.
2. Starts the Docker service if it is not active.
3. Confirms the checkout is clean and fast-forwards the selected branch.
4. Prompts for a host port (default 3004) and checks whether it can be bound.
5. Prompts for the administrator username (blank uses `admin`).
6. Prompts for the administrator password (blank uses the requested initial default `admin`; a custom password must be at least 12 characters).
7. Generates a 256-bit random PostgreSQL password.
8. Writes `.env` with file mode 0600.
9. Validates Compose, builds the API image, starts the database/API/frontend and waits for the health endpoint.
10. Displays the initial administrator credentials after the health check succeeds.

The generated environment includes:

| Variable | Default / generated value | Notes |
|---|---|---|
| `APP_PORT` | Prompt; default `3004` | Published by frontend Nginx only |
| `PUBLIC_BASE_URL` | `https://feedback.jayalakshmi.in` | Public canonical URL |
| `ADMIN_USERNAME` | `admin` | Initial administrator username |
| `ADMIN_PASSWORD` | Prompt; blank uses `admin` | Change immediately after first login |
| `POSTGRES_DB` | `jayalakshmi_customer_experience` | Database name |
| `POSTGRES_USER` | `jcx_app` | Database account |
| `POSTGRES_PASSWORD` | Generated 32-byte random hex value | Database secret |
| `APP_TIMEZONE` | `Asia/Kolkata` | Business reporting timezone |

The administrator credential is seeded only when the database has no administrator record. Once seeded, the PostgreSQL credential record is authoritative. Editing `.env` or rerunning the installer does not reset the existing administrator password.

**Public exposure requirement:** do not leave `admin/admin` active. Change it through the administrator credential settings immediately after initial login and verify the new login in a separate session.

## 5. Services and storage

| Compose service | Purpose | Host port |
|---|---|---|
| `db` | PostgreSQL 17 | Not published |
| `customer-experience` | FastAPI application | Not published directly |
| `frontend` | Nginx reverse proxy | Selected `APP_PORT` → container port 80 |

Persistent volumes:

- `customer_experience_postgres`: PostgreSQL database files.
- `customer_experience_branding`: uploaded logo/favicon assets.

The database, API and frontend share the dedicated internal network. The frontend also joins a separate bridge network so Docker can publish its host port. PostgreSQL must remain private; never publish port 5432.

## 6. Mailcow reverse proxy

Mailcow Nginx owns host ports 80 and 443 and remains the TLS endpoint. The documented upstream is `http://172.22.1.1:3004`.

If you choose a different application port, update the existing Mailcow feedback vhost upstream to `http://172.22.1.1:<APP_PORT>`, validate the configuration and reload Mailcow Nginx before public cutover. Do not install another reverse proxy or overwrite Mailcow certificates.

## 7. Verify the installation

Replace 3004 with the selected port:

```bash
sudo docker compose ps
sudo docker compose logs --tail=120 db
sudo docker compose logs --tail=120 customer-experience
sudo docker compose logs --tail=120 frontend

curl -fsS http://127.0.0.1:3004/api/health
curl -fsS https://feedback.jayalakshmi.in/api/health
```

Also verify:
- Administrator login and password change.
- All six canonical showroom URLs.
- Feedback submission both with and without a star rating.
- WhatsApp and Google review destinations.
- Administrator dashboard and analytics.
- Department login, case visibility and case status updates.
- Branding upload and retrieval.
- PostgreSQL has no published host port.

## 8. Backup

Create a manual logical backup:

```bash
install -d -m 700 backups
docker compose exec -T db sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' \
  > "backups/manual-$(date +%Y%m%d-%H%M%S).sql"
chmod 600 backups/*.sql
```

Verify the dump is non-empty, copy it to approved encrypted off-host storage and perform periodic restore drills in an isolated database. Dumps contain customer personal information and internal case notes.

## 9. Updating an existing installation

Do not rerun the fresh installer. From the existing repository directory:

```bash
sudo bash update.sh
```

The updater requires a clean worktree on `main`, creates a PostgreSQL backup, fast-forwards code, rebuilds the API image, updates the application service and waits for health. It does not delete PostgreSQL or branding volumes. See [production-deployment.md](production-deployment.md).

## 10. Recovery principles

1. Do not delete volumes or run Docker prune.
2. Capture `docker compose ps` and redacted logs for all services.
3. Confirm `.env` exists and has mode 0600; do not print its contents into support logs.
4. Confirm PostgreSQL is healthy and disk space is available.
5. Preserve the pre-update database backup.
6. Roll back code only after checking schema compatibility.
7. Do not restore a dump over the live database without an approved maintenance and recovery plan.

## 11. Unsupported in this release

- SQLite data migration/import.
- Automated point-in-time recovery.
- Automated destructive data reset.
- Automatic rotation of the already-seeded administrator credential when `.env` changes.
