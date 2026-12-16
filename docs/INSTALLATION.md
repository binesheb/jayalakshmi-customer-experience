# Installation and Deployment Guide

This guide covers a fresh Ubuntu installation and the established JSPL production deployment. Read the safety notes before running commands.

## 1. Before you begin

For the JSPL production deployment, the known configuration is:

| Item | Value |
|---|---|
| Host | `jsplserver` |
| OS | Ubuntu 26.04.1 LTS |
| Repository | `/mnt/storage/appdata/jayalakshmi-customer-experience` |
| Public URL | `https://feedback.jayalakshmi.in` |
| Compose service | `customer-experience` |
| Container | `jayalakshmi-customer-experience` |
| Host application port | `3004` |
| Container port | `8000` |
| Database | `/data/customer-experience.db` in the persistent volume |
| Public TLS/reverse proxy | Mailcow Nginx |

You need:
- Ubuntu with sudo access.
- Outbound internet access for GitHub, package repositories and container image builds.
- A DNS record for the public hostname pointing to the server.
- Docker Engine and Docker Compose v2 (the installer can install Ubuntu packages if Docker is absent).
- A free host TCP port.
- A secure method to store administrator credentials.

**Do not proceed with a fresh install over an existing production data directory unless you have confirmed the existing repository, `.env` and Docker volume are the intended ones.** Do not delete an existing volume to make installation succeed.

## 2. Fresh installation on Ubuntu

Run as a sudo-capable account:

```bash
sudo apt-get update
sudo apt-get install -y git
git clone https://github.com/binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
sudo bash install.sh
```

The installer:
1. Requires root (invoke with `sudo`).
2. Prompts for a host port (default 3004) and validates its range.
3. Installs Git, curl, Docker and the Docker Compose v2 plugin if missing.
4. Enables and starts Docker.
5. Clones the repository or fast-forwards a clean existing checkout.
6. Creates `.env` only when absent; existing `.env` values and credentials are preserved, except the explicitly selected `APP_PORT`.
7. Adds missing defaults without overwriting existing administrator credentials.
8. Protects `.env` with mode 600.
9. Validates Compose, builds and starts only the `customer-experience` service.
10. Polls `/api/health` and prints the dashboard and portal URLs.

The installer is not the routine update mechanism. Use `update.sh` for production updates. It never removes Docker volumes. If `.env` already exists, the installer does not reset the admin password.

For a new installation behind a reverse proxy, choose a host port that is not already used. Configure the proxy separately; the installer does not configure DNS, TLS or Mailcow.

### First login

On a newly created database, the app seeds the initial system administrator from `ADMIN_USERNAME` and `ADMIN_PASSWORD` in `.env`. The installer generates a unique 192-bit random password, writes it to the mode-600 `.env` file, and displays it once at the end of a successful first installation.

- Username: `admin` unless changed in `.env`
- Password: generated uniquely by the installer; never a shared default

Store the displayed password in an approved password manager immediately. The application refuses to initialize a new database when the password is missing, equals the legacy value `admin`, or is shorter than 16 characters. Docker Compose also refuses to start when `ADMIN_PASSWORD` is unset.

The password is stored as a PBKDF2 hash in SQLite. The database is authoritative after initial seeding. Editing `.env`, rebuilding the image or rerunning the installer does not replace an existing administrator credential record. The installer deliberately stops when it detects the legacy `ADMIN_PASSWORD=admin` setting; rotate the administrator credential through the dashboard first and update `.env` before deploying this revision.

**Production note:** existing production database credentials are not reset by an application update. Use the active credentials issued to the authorised administrator.

## 3. Deploy/update the existing JSPL production checkout

Use the established application directory, not a similarly named directory elsewhere under `/mnt/storage`.

```bash
sudo su
cd /mnt/storage/appdata/jayalakshmi-customer-experience
pwd
git status --short
```

Confirm `pwd` prints exactly:

```text
/mnt/storage/appdata/jayalakshmi-customer-experience
```

The status output must be empty before the updater runs. If it shows modified or staged files, stop and inspect the changes. Do not discard unknown work.

If a specific local edit has been reviewed and is intentionally being discarded because the canonical version is already committed on GitHub, restore only that path. Example for the previously corrected SQL file:

```bash
git restore --source=HEAD --staged --worktree -- app/main.py
git status --short
```

Then run:

```bash
bash update.sh
```

The updater fetches `origin/main`, only fast-forwards, validates Compose, creates a consistent SQLite online backup from a running app container, builds the service, applies the update and waits for health. The existing SQLite administrator credential record remains authoritative during upgrades; the updater does not rotate or reset it. If a new/empty database is initialized, the application fails closed unless `ADMIN_PASSWORD` is at least 16 characters and is not the legacy `admin` value. The backup is written to the repository's ignored `backups/` directory with mode 600; the seven newest pre-update backups are retained. It does not delete the persistent volume or reset the database. If the health check fails, it prints service status and logs; the pre-update database backup remains available for a controlled recovery.

Do not run `install.sh` as an update command. Do not run `reset-data.sh` as a deployment or repair command.

## 4. Production reverse proxy and HTTPS

The JSPL production service is exposed publicly through the existing Mailcow Nginx reverse proxy:

- Public origin: `https://feedback.jayalakshmi.in`
- Mailcow Nginx owns host ports 80 and 443.
- Virtual host file: `/opt/mailcow-dockerized/data/conf/nginx/feedback.conf`
- Upstream: `http://172.22.1.1:3004`
- Application container listens on port 8000; Compose maps host port 3004 to it.
- `PUBLIC_BASE_URL` is `https://feedback.jayalakshmi.in`.

The hostname is included in Mailcow's `ADDITIONAL_SAN` and uses the existing HTTP-01 ACME flow. This is an individual-hostname certificate, not a wildcard certificate.

**Do not:**
- Bind another proxy to ports 80 or 443.
- Change Mailcow port mappings to accommodate this application.
- manually overwrite certificate or private-key files.
- Remove the feedback hostname from Mailcow's certificate configuration.
- expose port 3004 directly to the public internet unless there is a deliberate, reviewed reason.

If reverse-proxy configuration needs changing, back up the existing file and follow the Mailcow-specific operational procedure. Do not improvise edits to Mailcow's generated configuration.

## 5. Environment configuration

The example file is `.env.example`:

| Variable | Meaning |
|---|---|
| `APP_PORT` | Host-side port mapped to container port 8000; required |
| `PUBLIC_BASE_URL` | Canonical public origin |
| `ADMIN_USERNAME` | Initial admin username used only when no admin row exists |
| `ADMIN_PASSWORD` | Initial admin password used only when no admin row exists |
| `APP_TIMEZONE` | Reporting/display timezone; database timestamps are stored in UTC |

Protect the real `.env`:

```bash
chmod 600 .env
```

Never commit `.env`, paste its contents into chat, or include secrets in support logs. Do not edit production administrator values in `.env` expecting the existing SQLite credentials to change.

## 6. Verify the deployment

From the repository directory:

```bash
docker compose ps
curl -fsS http://127.0.0.1:3004/api/health
curl -fsS https://feedback.jayalakshmi.in/api/health
docker compose logs --tail=120 customer-experience
```

Expected:
- The Compose service is running (and healthy if the health check is shown).
- Both health URLs return HTTP 200 with healthy JSON.
- Logs do not show a repeating startup exception.

Verify authenticated admin APIs without putting a password in shell history:

```bash
curl -sS -u jsplitadmin \
  -w '\nHTTP_STATUS:%{http_code}\n' \
  'https://feedback.jayalakshmi.in/api/admin/summary?days=30'

curl -sS -u jsplitadmin \
  -w '\nHTTP_STATUS:%{http_code}\n' \
  'https://feedback.jayalakshmi.in/api/admin/cases'
```

Curl prompts for the password. Use the authorised production username; `jsplitadmin` is the known production username at the time this guide was written. Never share the password or the command prompt's secret input.

Finally, sign in to the browser dashboard and confirm that existing feedback records, cases and showroom names are visible.

## 7. Safe SQLite backup

The app uses SQLite in WAL mode. Do not copy only the live database file while writes may be in progress; committed pages may still be in the WAL file.

A safe approach is to use SQLite's online backup API from inside the running application container. The `update.sh` script now automatically creates a consistent pre-update backup in the host repository's `backups/` directory. Keep separate encrypted off-host backups as well; local backups do not protect against host or disk failure.

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience
docker exec jayalakshmi-customer-experience python -c 'import sqlite3; src=sqlite3.connect("/data/customer-experience.db"); dst=sqlite3.connect("/data/customer-experience-backup.db"); src.backup(dst); dst.close(); src.close(); print("SQLite backup created")'
docker cp jayalakshmi-customer-experience:/data/customer-experience-backup.db ./customer-experience-backup.db
chmod 600 ./customer-experience-backup.db
```

Move the backup to approved off-host storage. Verify that the file exists and is non-empty. Do not leave unprotected customer data in a broadly accessible directory. Remove the temporary in-volume backup only after confirming the off-host copy, using a deliberate, reviewed command.

For a restore, stop writes, preserve a separate copy of the current database, restore into the correct persistent volume and verify the application in a controlled maintenance window. Do not overwrite the live database based on an unverified backup.

## 8. Smoke-test warning

`scripts/smoke-test.sh` is mutating, not read-only. It uploads a test logo, creates notifications and records an analytics event. Use it only against a disposable test environment or when you explicitly accept the generated test data. For production, use the non-mutating health/API checks in section 6.

## 9. Destructive reset — never as routine troubleshooting

`reset-data.sh` is deliberately destructive. It requires two explicit confirmations, validates the expected Compose service and the exact named `/data` volume, creates a protected SQLite online backup in `backups/`, then stops/removes only the Customer Experience container and deletes only that validated data volume. Before deleting the validated volume, it generates a new random administrator password, safely updates `ADMIN_PASSWORD` in `.env`, and recreates the app with that unique password as the clean database's initial credential. The password is printed once at completion; store it in an approved password manager. The backup still contains the old customer data and must be secured/retained or securely deleted under company policy. Never use this script for routine troubleshooting.

Do not use it to fix authentication, SQL, dashboard loading, API or deployment problems. Back up and obtain explicit approval before any intentional data reset.

## 10. Mailcow or application service boundaries

The Customer Experience app is one Docker Compose project. Mailcow is a separate mail infrastructure project. Do not run global Docker cleanup commands or stop Mailcow to troubleshoot the application. Use project-scoped commands from the Customer Experience repository:

```bash
docker compose ps
docker compose logs --tail=120 customer-experience
docker compose restart customer-experience
```

A restart does not delete the named volume. Avoid `docker system prune --volumes`, `docker volume prune`, and any command that removes volumes.
