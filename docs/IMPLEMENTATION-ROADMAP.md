# Implementation roadmap — PostgreSQL release

Last reviewed: 16 December 2026.

## Objective

Maintain the Jayalakshmi Silks Customer Experience portal as a self-hosted Docker application using PostgreSQL 17, supporting customer feedback, showroom management, analytics, notifications and department case management.

This release is a clean PostgreSQL installation. No SQLite migration/import is in scope.

## Functional scope

- Public showroom feedback pages and optional ratings.
- Rating flow: 1–3 stars route customers to WhatsApp Customer Care; 4–5 stars offer the configured Google review destination.
- Feedback can be submitted without selecting a rating.
- Feedback records with reference number and optional customer contact details.
- Administrator dashboard, daily activity, rating timeline and showroom performance.
- Administrator notifications and branding upload.
- Department accounts and department-scoped case portal.
- Case status workflow: pending, assigned, in progress, resolved.
- Six seeded showroom identities and legacy URL aliases.

## Architecture baseline

- FastAPI application in a non-root container user.
- PostgreSQL 17 in a separate Compose service.
- psycopg 3 parameterised SQL and PostgreSQL `TIMESTAMPTZ` columns.
- Private Compose network between API and database; PostgreSQL host port is not published.
- Nginx frontend is the only published application service.
- Persistent PostgreSQL and branding volumes.
- Existing Mailcow Nginx remains the TLS/reverse-proxy owner.
- Installer prompts for host port and administrator credentials, generates a database secret and writes protected `.env`.
- Updater takes a PostgreSQL logical backup and only fast-forwards the configured branch (default `main`).

## Current implementation inventory

| Workstream | Source of truth | Current state | Remaining evidence / work |
|---|---|---|---|
| PostgreSQL application persistence | `app/main.py`, `requirements.txt` | Implemented | Continue regression coverage for all data paths |
| PostgreSQL schema and indexes | `app/main.py:init_db()` | Implemented for current schema | Add explicit migration process for future schema changes |
| PostgreSQL Docker service and private network | `docker-compose.yml` | Implemented | Verify host firewall and external reachability |
| Customer feedback and optional rating | `app/main.py`, `frontend/app.js` | Implemented | Maintain browser/API regression tests |
| Admin dashboard and analytics | `app/main.py`, `frontend/admin.html` | Implemented | Continue validating report-period boundaries and metrics |
| Department case portal | `app/main.py`, `frontend/casemgmt.html` | Implemented | Expand role, session and CSRF security tests |
| Interactive fresh installer | `install.sh` | Implemented | End-to-end disposable-host installation test |
| PostgreSQL backup updater | `update.sh` | Implemented | Restore drill and failed-update rehearsal |
| Legacy destructive reset | `reset-data.sh` | Disabled | Any future reset requires separately approved runbook |
| PostgreSQL API integration smoke test | `.github/workflows/build.yml`, `scripts/smoke-test.sh` | Implemented in CI | Expand automated test coverage beyond smoke tests |
| Developer and architecture documentation | `docs/` | Being standardised | Keep documents aligned with every feature change |

## Prioritised future work

### P0 — Release safety and maintainability

1. Add a repeatable PostgreSQL schema migration mechanism before the next non-additive schema change.
2. Add automated tests for admin credential change, department login, session expiry, CSRF, role boundaries and account disablement.
3. Perform a clean-host installer test using an isolated Docker project.
4. Perform a full PostgreSQL backup/restore rehearsal in an isolated environment.
5. Resolve the initial `admin/admin` bootstrap risk before internet-facing deployments or require an explicit deployment-time secure override.

### P1 — Operational maturity

1. Add structured audit records for privileged changes and case assignments.
2. Add rate limiting and abuse monitoring for public feedback and event endpoints.
3. Add dependency and container image vulnerability scanning to CI.
4. Define encrypted off-host backup destination, retention, alerting and documented RPO/RTO.
5. Test reverse-proxy, firewall and HTTPS-only exposure.

### P2 — Product and scale improvements

Prioritise based on approved business requirements. Potential areas include richer reporting exports, configurable SLA rules, expanded department workflows and multi-showroom operational dashboards. Do not treat these as committed features until acceptance criteria are approved.

## Release acceptance criteria

1. PostgreSQL-backed CI passes on the candidate commit.
2. API tests cover health, authentication, showroom seed data, event ingestion, unrated feedback, case creation, assignment and resolution.
3. Docker image builds successfully.
4. Compose configuration validates with example environment.
5. Installer succeeds on a clean disposable host and rejects an occupied port until another is selected.
6. Installer creates a mode-0600 `.env` and generates a unique PostgreSQL secret.
7. PostgreSQL has no host port mapping.
8. A PostgreSQL backup restore test passes in an isolated database.
9. Mailcow reverse proxy is verified without changing its TLS ownership.
10. README, installation, production, database and troubleshooting documentation agree.

## Deployment boundary

The installer and updater must not remove or modify unrelated JSPL services, Mailcow, Nextcloud, Paperless, OpenWebUI or other Docker projects. Never use global Docker cleanup on the shared host. A fresh installation starts a new database; existing production data must be preserved unless a separately approved data-reset plan exists.


## Security reassessment — 2026-12-16

### CX-SEC-010 — Frontend host port lacks an explicit interface binding

- **Severity:** High (deployment-dependent exposure).
- **Confidence:** High for Compose semantics; production reachability NOT ASSESSED.
- **Status:** OPEN.
- **Evidence:** `docker-compose.yml`, line 63: `- "${APP_PORT:?Set APP_PORT in .env}:80"`. No host IP is specified; Docker published ports normally bind on all host interfaces unless constrained elsewhere.
- **Impact/assets:** Public feedback frontend and administrative/case-management routes may be directly reachable outside the intended Mailcow reverse-proxy path.
- **Remediation:** Select an explicit host binding consistent with Mailcow routing (prefer loopback only if container-to-host routing supports it), or enforce a narrowly scoped firewall/ingress design. Validate in staging before changing production.
- **Verification:** Render Compose configuration; test loopback, Mailcow proxy, LAN and external reachability; confirm unauthorized administrative paths remain inaccessible.
- **Residual risk:** Live firewall, Docker daemon configuration, Mailcow network routing and external reachability were not inspected.
