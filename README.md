# Jayalakshmi Silks — Customer Experience Portal

Self-hosted customer feedback, showroom analytics, administrator dashboard and department case-management portal for Jayalakshmi Silks.

## Deployment target

- Public URL: https://feedback.jayalakshmi.in
- Host: jsplserver (Ubuntu)
- Runtime: Docker Compose
- Database: PostgreSQL 17
- App container: `jayalakshmi-customer-experience`
- PostgreSQL container: `jayalakshmi-customer-experience-db`
- Default install directory: `/mnt/storage/appdata/jayalakshmi-customer-experience`
- Health endpoint: `/api/health`

This branch is a fresh-install PostgreSQL implementation. It does not import SQLite data. The installer creates a new PostgreSQL database and seeds the six showroom identities.

## Features

- Customer feedback pages with optional 1–5 star rating.
- 1–3 star ratings route customers to WhatsApp Customer Care; 4–5 star ratings offer the Google review route.
- Customer feedback records with reference number, optional customer name, phone and message.
- System administrator dashboard with event, rating, showroom and case analytics.
- Rating timeline and daily activity.
- Department case portal at `/userlogin`, with individual accounts and role-scoped case access.
- Case workflow: pending → assigned → in progress → resolved.
- Showroom management, branding uploads, notifications and health endpoint.

## Showroom URLs

| Code | Showroom | URL |
|---|---|---|
| CLT | Calicut | `/clt` |
| COK | Jayalakshmi Silks MG Road Kochi | `/cok` |
| MLR | Mangalore | `/mlr` |
| PVM | Palarivattom | `/pvm` |
| TCR | Thrissur | `/tcr` |
| TVM | Trivandrum | `/tvm` |

Canonical showroom codes are `CLT`, `MLR`, `COK`, `PVM`, `TCR` and `TVM`. The previous long-form URLs (`/calicut`, `/mangalore`, `/thrissur`, `/trivandrum`) and legacy `/palarivattom` URL remain available as aliases; new QR codes and links use the canonical short-code URLs.

## Fresh installation

Run on the production host after confirming the selected host port is available:

```bash
sudo mkdir -p /mnt/storage/appdata
cd /mnt/storage/appdata
sudo git clone --branch postgresql-fresh-install --single-branch https://github.com/binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
sudo bash install.sh
```

The installer:
1. Checks Docker, Compose, Git, curl and OpenSSL.
2. Prompts for a host port and checks whether it can be bound. If unavailable, it asks again.
3. Prompts for the administrator username (blank uses `admin`).
4. Prompts for the administrator password (blank uses `admin`; a custom password must be at least 12 characters).
5. Generates a strong PostgreSQL password and writes a mode-0600 `.env`.
6. Builds the application, starts PostgreSQL, the API and the Nginx frontend, and waits for the published health endpoint.
7. Displays the administrator username and password after health succeeds.

**Initial default login when both prompts are left blank: `admin` / `admin`.** This is intentionally a bootstrap credential and is unsafe to leave enabled on a public service. Sign in immediately after installation and change the administrator password using the dashboard's administrator credential settings. If you enter a custom password during installation, use that instead.

## PostgreSQL and network design

- PostgreSQL 17 runs as a separate Compose service with no published host port.
- PostgreSQL and the API communicate over a dedicated Docker network marked `internal: true`.
- The API is not directly published to the host and has no attachment to the external frontend network.
- A dedicated Nginx frontend container is attached to both the internal API network and a separate standard bridge network; only Nginx publishes the selected host port.
- This frontend network arrangement avoids Docker port-publishing failures for containers attached only to an internal network while keeping the database and API isolated.
- PostgreSQL data and uploaded branding use separate persistent Docker volumes.
- Database timestamps are stored as `TIMESTAMPTZ`; reporting-day grouping uses `Asia/Kolkata`.
- The application uses parameterised psycopg queries and a least-privilege PostgreSQL application account.

Do not expose port 5432 or attach PostgreSQL to unrelated Docker networks.

## Reverse proxy

Mailcow Nginx already owns host ports 80/443. Keep its existing TLS certificate and reverse-proxy configuration. The currently configured upstream is `http://172.22.1.1:3004`. If you select a different host port during installation, update the existing Mailcow feedback vhost upstream to `http://172.22.1.1:<APP_PORT>` before public cutover; the installer prints this warning. Do not install another reverse proxy or alter Mailcow's 80/443 bindings.

## Routine operations

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience
sudo docker compose ps
sudo docker compose logs --tail=120 customer-experience
sudo docker compose logs --tail=120 db
curl -fsS http://127.0.0.1:<APP_PORT>/api/health
```

Use the port selected during installation in place of `<APP_PORT>`.

## Backups

Before an application update, `update.sh` creates a protected PostgreSQL logical backup using `pg_dump` in the repository's `backups/` directory. Keep independent encrypted off-host backups and test restores periodically. Backups contain customer personal data.

Do not use `docker compose down -v`, `docker volume prune`, or global Docker cleanup commands. These can destroy persistent application data or unrelated services.

## Update

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience
sudo bash update.sh
```

The updater requires a clean Git worktree, verifies a fast-forward update, creates a PostgreSQL backup, builds the application, updates only the application service and checks health.

## Security

- Never commit `.env`, passwords, customer data, database dumps, certificates or private keys.
- Keep `.env` permissions at 0600.
- PostgreSQL must remain private and unpublished.
- Use strong unique department-user passwords.
- Store backups securely and apply company data-retention rules.
- Review [SECURITY-REMEDIATION-ROADMAP.md](SECURITY-REMEDIATION-ROADMAP.md) before production exposure.
