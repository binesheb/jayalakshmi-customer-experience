# Implementation roadmap — PostgreSQL fresh-install release

Last reviewed: 16 December 2026.

## Objective

Deliver the Jayalakshmi Silks Customer Experience portal as a self-hosted Docker application using PostgreSQL 17, retaining customer feedback, showroom management, analytics, notifications and department case-management capabilities.

This release is a clean installation. No SQLite migration/import is in scope.

## Functional scope

- Public showroom feedback pages and optional ratings.
- Rating flow: 1–3 stars to WhatsApp Customer Care; 4–5 stars offer Google review.
- Feedback records with reference number and optional name.
- Admin dashboard, daily activity, rating timeline and showroom performance.
- Admin notifications and branding upload.
- Department accounts and department-scoped case portal.
- Case status workflow: pending, assigned, in progress, resolved.
- Six seeded showroom identities with the Palarivattom legacy URL alias.

## Architecture

- FastAPI application in a non-root container user.
- PostgreSQL 17 in a separate Compose service.
- psycopg 3 parameterised SQL and PostgreSQL TIMESTAMPTZ columns.
- Private Compose network between app and database; PostgreSQL host port is not published.
- Persistent PostgreSQL and branding volumes.
- Existing Mailcow Nginx remains the TLS/reverse-proxy owner.
- Interactive installer prompts for a host port, validates availability, asks for admin username and generates credentials.
- Updater takes a pg_dump backup and only fast-forwards code.

## Work status

| Workstream | Current state | Evidence |
|---|---|---|
| SQLite removal from app runtime | Implemented in branch; source scan required again at final review | `app/main.py` |
| PostgreSQL schema and indexes | Implemented | `app/main.py` |
| PostgreSQL Docker service and private network | Implemented | `docker-compose.yml` |
| Interactive installer and secret generation | Implemented; end-to-end install test pending | `install.sh` |
| PostgreSQL logical backup updater | Implemented; restore drill pending | `update.sh` |
| Legacy destructive reset | Disabled | `reset-data.sh` |
| API integration tests | Added; final CI result pending | `.github/workflows/build.yml` |
| Installation and recovery documentation | Rewritten for PostgreSQL | `docs/INSTALLATION.md`, `docs/TROUBLESHOOTING.md` |

## Release acceptance criteria

1. PostgreSQL CI passes on the final branch commit.
2. Application tests cover health, admin authentication, six showroom seeds, event ingestion, unrated feedback, case creation, assignment and resolution.
3. Docker image builds successfully.
4. Compose config validates with example environment.
5. Installer succeeds on a clean host and retries when the selected port is occupied.
6. Installer generates unique credentials and stores them in a mode-0600 .env.
7. PostgreSQL has no host port mapping.
8. A pg_dump restore test passes in an isolated database.
9. Mailcow reverse proxy is verified without modifying its existing TLS ownership.
10. README, installation, production and troubleshooting documentation agree.

## Deployment boundary

The new application directory may be created from this branch. The installer must not remove or modify unrelated JSPL services, Mailcow, Nextcloud, Paperless, OpenWebUI or other Docker projects. Do not run the installer until release acceptance criteria have been met.
