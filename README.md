# Jayalakshmi Silks — Customer Experience Portal

Self-hosted customer feedback, showroom analytics, administrator dashboard and department case-management portal for Jayalakshmi Silks.

**Canonical branch:** `main`  
**Production host:** `jsplserver` (Ubuntu)  
**Public URL:** [https://feedback.jayalakshmi.in](https://feedback.jayalakshmi.in)

## Start here

| Need | Read |
|---|---|
| Understand the system | [Architecture](docs/ARCHITECTURE.md) |
| Install a new PostgreSQL instance | [Installation guide](docs/INSTALLATION.md) |
| Update the existing production instance | [Production deployment](docs/production-deployment.md) |
| Develop a feature or fix | [Developer guide](docs/DEVELOPMENT.md) |
| Understand the database | [Database reference](docs/DATABASE.md) |
| Diagnose a production issue | [Troubleshooting](docs/TROUBLESHOOTING.md) |
| Review security risks | [Security remediation roadmap](SECURITY-REMEDIATION-ROADMAP.md) |
| Review delivery scope | [Implementation roadmap](docs/IMPLEMENTATION-ROADMAP.md) |
| Contribute changes | [Contributing](CONTRIBUTING.md) |
| Review change history | [Changelog](CHANGELOG.md) |

## Deployment baseline

- Runtime: Docker Compose v2.
- API: FastAPI on Python 3.12.
- Database: PostgreSQL 17.
- Database driver: psycopg 3.
- Frontend proxy: Nginx container.
- TLS/reverse proxy: existing Mailcow Nginx on the JSPL host.
- Default install directory: `/mnt/storage/appdata/jayalakshmi-customer-experience`.
- Application health endpoint: `/api/health`.
- Canonical install/update branch: `main`.

This release is PostgreSQL-only. It is a fresh database installation and does not migrate or import the former SQLite data. The installer seeds the six showroom identities. See the installation guide before creating a new instance.

## Features

- Public customer feedback pages for six showrooms.
- Optional 1–5 star rating; feedback can be submitted without a rating.
- 1–3 star selections route customers to WhatsApp Customer Care.
- 4–5 star selections offer the configured Google review destination.
- Feedback records with reference number, optional customer name, phone and message.
- Administrator dashboard with event, rating, showroom and case analytics.
- Daily activity, rating timeline and showroom performance reporting.
- Administrator notifications and branding uploads.
- Department accounts and role-scoped case-management portal.
- Case workflow: pending → assigned → in progress → resolved.
- Health endpoint and Docker health checks.

## Showrooms and canonical URLs

| Code | Showroom | URL |
|---|---|---|
| CLT | Calicut | `/clt` |
| COK | Jayalakshmi Silks MG Road Kochi | `/cok` |
| MLR | Mangalore | `/mlr` |
| PVM | Palarivattom | `/pvm` |
| TCR | Thrissur | `/tcr` |
| TVM | Trivandrum | `/tvm` |

Legacy long-form URLs remain available as aliases. New QR codes and links should use canonical short-code paths.

## Fresh installation

Only use this procedure for a genuinely new installation. It is not an upgrade command.

```bash
sudo mkdir -p /mnt/storage/appdata
cd /mnt/storage/appdata
sudo git clone --branch main --single-branch \
  https://github.com/binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
sudo bash install.sh
```

The installer checks dependencies, fetches the `main` branch, validates an available host port, asks for administrator credentials, generates a PostgreSQL password, writes a protected `.env`, starts the services and waits for the health endpoint.

**Initial administrator default:** if the password prompt is left blank, the current installer uses `admin`. This is an intentionally retained bootstrap behaviour. It is unsafe on a public service: change it immediately after first login. A custom password must be at least 12 characters. The administrator credential stored in PostgreSQL becomes authoritative after first initialisation; editing `.env` does not reset it.

The installer refuses to overwrite an existing `.env`. Do not remove the application's Docker volumes to work around this guard. Follow [INSTALLATION.md](docs/INSTALLATION.md) and the data-loss warning before any clean reinstall.

## Architecture and network boundaries

- PostgreSQL 17 runs as a separate Compose service with no published host port.
- PostgreSQL and the API communicate over a dedicated internal Docker network.
- The API is not directly published to the host.
- A dedicated Nginx frontend is attached to the internal API network and a separate edge bridge network; only Nginx publishes the selected host port.
- PostgreSQL data and uploaded branding use separate persistent Docker volumes.
- Database timestamps use `TIMESTAMPTZ`; reporting-day grouping uses `Asia/Kolkata`.
- The application uses parameterised psycopg queries.
- Mailcow remains the TLS/reverse-proxy owner on host ports 80/443.

Do not expose port 5432 or attach PostgreSQL to unrelated Docker networks. See [ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Production reverse proxy

The documented Mailcow upstream is `http://172.22.1.1:3004`. If the selected `APP_PORT` differs, update the existing Mailcow feedback vhost upstream to `http://172.22.1.1:<APP_PORT>` before public cutover. Do not install another reverse proxy or change Mailcow's 80/443 bindings.

## Routine operations

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience

# Service status and logs
sudo docker compose ps
sudo docker compose logs --tail=120 customer-experience
sudo docker compose logs --tail=120 db
sudo docker compose logs --tail=120 frontend

# Local health check; replace 3004 with APP_PORT from .env
curl -fsS http://127.0.0.1:3004/api/health

# Safe application update
sudo bash update.sh
```

The updater requires a clean Git worktree on `main`, verifies a fast-forward, creates a protected PostgreSQL logical backup, rebuilds the application and checks health. It preserves PostgreSQL and branding volumes.

## Backups and data safety

- `update.sh` creates a pre-update PostgreSQL `pg_dump` in the ignored `backups/` directory.
- Keep independent encrypted off-host backups and perform restore drills.
- Backups contain customer personal information and internal case notes.
- `reset-data.sh` is deliberately disabled.
- Never run `docker compose down -v`, `docker volume prune`, `docker system prune --volumes`, or global Docker cleanup on the shared JSPL host.
- Never remove application volumes during routine updates or troubleshooting.

## Development

Use a feature branch from `main`. Read [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) before changing code. The smoke test writes records and uploads a test logo; run it only against a disposable environment.

## Security and operational caveats

- Never commit `.env`, passwords, customer data, database dumps, certificates or private keys.
- Keep `.env` permissions at 0600.
- Keep PostgreSQL private and unpublished.
- Use strong unique department-user passwords.
- Change the initial admin password immediately after installation.
- Review [SECURITY-REMEDIATION-ROADMAP.md](SECURITY-REMEDIATION-ROADMAP.md) before production exposure.
- A successful CI run does not certify the production host, reverse proxy, backup recovery or every security control.
