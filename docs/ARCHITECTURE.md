# System architecture

Last verified against `main`: 16 December 2026.

## Purpose

The Jayalakshmi Silks Customer Experience Portal is a self-hosted web application for collecting showroom feedback, measuring customer interactions, managing cases and giving authorised departments access to their assigned work.

## Runtime topology

```text
Customer / administrator / department user
                 |
                 | HTTPS :443
                 v
       Existing Mailcow Nginx
       TLS termination + vhost
                 |
                 | HTTP to host gateway:<APP_PORT>
                 v
       Docker Nginx frontend
       (only published Compose service)
                 |
        customer-experience-internal
                 |
                 v
       FastAPI application
       customer-experience
                 |
        customer-experience-internal
                 |
                 v
       PostgreSQL 17 (db)
       no published host port

Persistent volumes:
  customer_experience_postgres
  customer_experience_branding
```

## Network boundaries

- `customer-experience-internal` is a Docker internal network shared by the API, frontend and database.
- `customer-experience-edge` is a normal bridge network attached only to the Nginx frontend.
- Only the frontend publishes `${APP_PORT}:80`.
- PostgreSQL listens inside Docker and must not be published to the host or the internet.
- The API has no host port mapping. The frontend proxies to `http://customer-experience:8000`.
- Mailcow remains the existing owner of host ports 80/443 and TLS certificates. Do not install a second host reverse proxy for this application.

## Application components

| Component | Source | Responsibility |
|---|---|---|
| FastAPI API | `app/main.py` | API routes, authentication, validation, persistence, analytics and case workflows |
| Customer page | `frontend/index.html` and `frontend/app.js` | Showroom feedback experience |
| Administrator UI | `frontend/admin.html` | Dashboard, analytics, showroom configuration, branding and notifications |
| Department UI | `frontend/casemgmt.html` | Department case-management portal |
| Shared browser configuration | `frontend/config.js` | Brand name, WhatsApp destination, Google review destination and showroom display data |
| Static styling | `frontend/styles.css` | Shared UI styles |
| Nginx frontend | `nginx/default.conf` | Reverse proxy from the published port to FastAPI |
| PostgreSQL | `docker-compose.yml` | Persistent relational data store |

## Request and data flow

1. A customer opens a canonical showroom URL such as `/pvm`.
2. The frontend loads showroom configuration and records interaction events through `/api/events`.
3. The customer may submit feedback through `/api/feedback`; a reference is returned and the record becomes a case.
4. The administrator reviews dashboard metrics, notifications and cases through `/api/admin/*`.
5. Department users sign in through `/api/casemgmt/login`. Their server-side session is represented by a hashed token, is time-limited, and is protected by CSRF checks for state-changing portal actions.
6. All application persistence is PostgreSQL via psycopg 3.

## Runtime and deployment configuration

The protected `.env` file is the deployment-specific source of configuration. It is not committed. See `.env.example` for variable names and `docs/INSTALLATION.md` for setup.

| Variable | Purpose |
|---|---|
| `APP_PORT` | Host port published by the Nginx frontend |
| `PUBLIC_BASE_URL` | Canonical public URL used by the application |
| `ADMIN_USERNAME` | Initial administrator username for a new database |
| `ADMIN_PASSWORD` | Initial administrator password for a new database |
| `POSTGRES_DB` | PostgreSQL database name |
| `POSTGRES_USER` | PostgreSQL application/database user |
| `POSTGRES_PASSWORD` | PostgreSQL password |
| `APP_TIMEZONE` | Deployment timezone; reporting is configured for `Asia/Kolkata` |

The administrator credential stored in PostgreSQL is authoritative after first initialisation. Editing `.env` does not reset an existing administrator password.

## Persistence and lifecycle

- `customer_experience_postgres` stores application records.
- `customer_experience_branding` stores uploaded branding assets.
- Normal updates must preserve both volumes.
- `update.sh` creates a pre-update logical database backup before fast-forwarding code.
- `reset-data.sh` is intentionally disabled.
- The current release is a PostgreSQL fresh-install boundary; it does not import the former SQLite database.

## Design invariants

1. Do not expose PostgreSQL port 5432.
2. Do not publish the FastAPI container directly.
3. Do not change Mailcow's ownership of TLS or host ports 80/443.
4. Do not delete or rename persistent volumes during routine upgrades.
5. Keep database operations parameterised; do not interpolate user values into SQL.
6. Keep customer personal data and database backups confidential.
7. Treat documented behaviour as implemented only when the current source and a reproducible test support it.
