# Fresh installation — PostgreSQL

## Scope

This is a fresh PostgreSQL deployment. It does not migrate or import the previous SQLite database. Existing SQLite records are intentionally not adapted. The installer creates a new empty PostgreSQL database and seeds six showroom identities plus the Customer Care department.

## Preconditions

- Ubuntu host with Docker Engine and Docker Compose v2, or permission for the installer to start the existing Docker service.
- Git, curl, Python 3 and OpenSSL.
- An available TCP host port for the application.
- Mailcow Nginx and TLS are already configured for `feedback.jayalakshmi.in`.
- The host has sufficient free disk space for PostgreSQL and branding volumes.

## Install

```bash
sudo mkdir -p /mnt/storage/appdata
cd /mnt/storage/appdata
sudo git clone --branch postgresql-fresh-install --single-branch https://github.com/binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
sudo bash install.sh
```

The installer asks for an application host port (default 3004). It attempts to bind that port on the host. If the port is busy or unavailable, it loops and asks for another. It then asks for the administrator username.

The installer generates:
- Administrator password: 24 random bytes encoded as hexadecimal.
- PostgreSQL password: 32 random bytes encoded as hexadecimal.
- Database name: `jayalakshmi_customer_experience`.
- Database user: `jcx_app`.

The installer writes these values to `.env` with file mode 0600. It prints the administrator password only after the application health check succeeds. Save it in the approved company password manager.

## Services and storage

| Service | Purpose | Host port |
|---|---|---|
| `db` | PostgreSQL 17 | Not published |
| `customer-experience` | FastAPI application | Selected port → container 8000 |

Persistent volumes:
- `customer_experience_postgres`: PostgreSQL database files.
- `customer_experience_branding`: uploaded logo/favicon files.

The database and app communicate on a dedicated internal Docker network. The current Mailcow feedback vhost forwards to `http://172.22.1.1:3004`. If you select any port other than 3004, update that existing vhost upstream to `http://172.22.1.1:<APP_PORT>` and validate/reload Mailcow Nginx before public cutover. The installer prints an explicit warning when the selected port differs. Do not install another reverse proxy or alter Mailcow's 80/443 bindings.

## Verify

```bash
sudo docker compose ps
sudo docker compose logs --tail=120 db
sudo docker compose logs --tail=120 customer-experience
curl -fsS http://127.0.0.1:<APP_PORT>/api/health
curl -fsS https://feedback.jayalakshmi.in/api/health
```

Replace `<APP_PORT>` with the value entered during installation. Confirm the admin dashboard, all six showroom URLs, optional-rating feedback submission, department portal and dashboard analytics.

## Backup

Create a manual logical backup:

```bash
mkdir -p backups
chmod 700 backups
sudo docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "backups/manual-$(date +%Y%m%d-%H%M%S).sql"
chmod 600 backups/*.sql
```

Verify the dump is non-empty and copy it to approved encrypted off-host storage. Perform periodic restore drills into an isolated test database. Do not share backups; they may contain customer personal information.

## Update

Run `sudo bash update.sh` from the repository directory. It checks the Git worktree, takes a PostgreSQL logical backup, fast-forwards the selected branch, builds and recreates only the app service, and waits for health. It does not delete database or branding volumes.

## Recovery

If the app fails to start:
1. Do not delete volumes or run Docker prune.
2. Capture `docker compose ps` and logs for both services.
3. Confirm `.env` exists and has mode 0600.
4. Confirm PostgreSQL is healthy.
5. Keep the PostgreSQL backup created before the update.
6. Roll back code only after confirming schema compatibility; do not restore a dump over the live database without a maintenance plan.

## Not supported in this release

- SQLite data migration/import.
- Automated database point-in-time recovery.
- Automated destructive data reset.
