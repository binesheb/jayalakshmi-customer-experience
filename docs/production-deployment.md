# Production deployment — jsplserver

See [ARCHITECTURE.md](ARCHITECTURE.md) for the service/network diagram and [DATABASE.md](DATABASE.md) for persistence and schema guidance. The canonical deployment branch is `main`.

## Architecture

```text
Customer browser
  -> HTTPS feedback.jayalakshmi.in:443
  -> Existing Mailcow Nginx reverse proxy
  -> http://172.22.1.1:<APP_PORT>
  -> Docker-published Nginx frontend port
  -> Nginx frontend container
  -> Internal Docker network
  -> FastAPI customer-experience container
  -> Internal Docker network
  -> PostgreSQL 17 container (no published port)
```

The currently documented Mailcow upstream is `http://172.22.1.1:3004`. If the installer is configured with another host port, change only the feedback vhost upstream to `http://172.22.1.1:<APP_PORT>` and validate/reload Mailcow Nginx before public cutover. The installer warns about this condition. Keep Mailcow as the sole TLS/reverse-proxy owner.

## Services

- Compose service `frontend`; Nginx container `jayalakshmi-customer-experience-frontend`; only published application entry point.
- Compose service `customer-experience`; container `jayalakshmi-customer-experience`; private FastAPI API.
- Compose service `db`; container `jayalakshmi-customer-experience-db`.
- PostgreSQL 17; no host port mapping.
- Frontend host port selected interactively by `install.sh`; the container listens on port 80.
- Persistent volumes: PostgreSQL data and branding assets, separately.
- Database timestamps: `TIMESTAMPTZ`; reporting timezone: `Asia/Kolkata`.

## Deployment

The initial administrator password may be `admin` when the installer prompt is left blank. Change it immediately after first login before public exposure.

Follow [INSTALLATION.md](INSTALLATION.md). The installer generates secrets, validates the selected port, writes a protected `.env`, builds the app, starts both services and checks `/api/health`.

## Operations

```bash
docker compose ps
docker compose logs --tail=100 db
docker compose logs --tail=100 customer-experience
curl -fsS http://127.0.0.1:<APP_PORT>/api/health
curl -fsS https://feedback.jayalakshmi.in/api/health
```

## Data protection

The updater takes a PostgreSQL `pg_dump` backup before changing the application image. Store encrypted off-host backups and test restores. Do not run `docker compose down -v`, `docker volume prune`, or global Docker cleanup. Do not commit `.env`, customer data, database dumps, TLS keys or credentials.

## Fresh-install boundary

This release creates a new PostgreSQL database. It does not import the former SQLite database. Confirm the fresh-install data boundary with the business owner before deployment.
