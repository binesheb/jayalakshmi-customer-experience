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

## Governance completeness addendum — 2026-12-17

### Lifecycle and phased milestones
| Phase | Deliverable | Owner | Status | Dependencies | Exit evidence |
|---|---|---|---|---|---|
| Baseline | Requirements-to-route/schema/UI/test inventory and deployment topology | NOT ASSIGNED | NOT ASSESSED | Repository and deployment access | Reviewed traceability matrix |
| Release safety | Authentication/authorization, privacy, ingress and migration checks | NOT ASSIGNED | IN PROGRESS (documentation tracking only) | Security findings and staging environment | Negative access tests and ingress verification |
| Quality | Unit/integration tests, static analysis, SCA, secret scan, container scan and license review | NOT ASSIGNED | NOT ASSESSED | CI access | Retained CI evidence |
| Operations | Monitoring, backup/restore, incident and rollback runbooks | NOT ASSIGNED | NOT ASSESSED | Production operations access | Successful restore and rollback exercise |

### Test strategy
Required evidence includes API authorization tests, feedback submission validation, dashboard date-range tests, database migration tests, container health checks and browser smoke tests. No new test execution is claimed by this addendum.

### Operations and observability
Document application health, database health, structured logs, privacy-safe metrics, alert ownership, retention, backup schedule, restore procedure and incident escalation. Existing deployment topology and actual monitoring/restore status require verification.

### Risk register
| Risk | Severity | Status | Mitigation / verification |
|---|---|---|---|
| CX-SEC-010 — frontend host binding is not explicitly constrained | High | OPEN | Confirm reverse-proxy topology and host firewall; restrict binding only after staging validation |
| Unauthorized access to administrative/customer feedback data | NOT ASSESSED | NOT ASSESSED | Review every admin/API route and add negative role/object authorization tests |
| Stateful PostgreSQL recovery not demonstrated | High operational risk | NOT ASSESSED | Perform isolated backup restore and application consistency test |
| Requirements may diverge from deployed UI/API | Medium | NOT ASSESSED | Maintain requirement → route → test traceability |

### Measurable release gates
Release requires passing automated tests, static analysis, dependency and secret scans, license review, applicable container scan, SBOM, least-privilege CI review, ingress validation, documented rollback and a successful PostgreSQL restore test. Record exceptions with approver, expiry and residual risk; do not claim certification.

## Explicit release milestones and observability — 2026-12-18

This section supplements the existing PRD, architecture and security remediation register. It does not imply production host inspection or change finding statuses. Owners remain TBD unless assigned elsewhere.

| Milestone | Dependencies | Owner | Status | Acceptance evidence |
|---|---|---|---|---|
| CX0 — Data and requirements baseline | PRD, feedback/case flows, data inventory | TBD | NOT ASSESSED | Requirement-to-route/test map; customer data classification and retention approval |
| CX1 — Administrator bootstrap | CX-SEC-001; install/upgrade/reset paths | TBD | OPEN | Production mode cannot use shared admin/admin; one-time bootstrap and rotation tests pass; legacy mode explicitly gated |
| CX2 — Session and department access | Existing auth/session design | TBD | NOT ASSESSED | Session expiry/revocation, CSRF, cookie flags, department/showroom boundary and negative API tests |
| CX3 — Ingress and network boundary | CX-SEC-010; Mailcow topology and host firewall | TBD | OPEN | Approved proxy route works; direct disallowed LAN/WAN ingress fails; database/API remain unreachable externally |
| CX4 — Data lifecycle and recovery | PostgreSQL schema, backup policy | TBD | OPEN | Retention/deletion approval; isolated restore with record-count/application checks; rollback rehearsal |
| CX5 — Supply chain and release | CI, image and dependency inventory | TBD | NOT ASSESSED | SCA, secret/license/container scans, SBOM, provenance feasibility and reviewed release artifacts |
| CX6 — Production operations | CX1–CX5; approved host change plan | TBD | NOT ASSESSED | Monitored service, alerts, encrypted off-host backup, restore drill, incident and rollback runbooks |

### Operations and observability

- Monitor frontend/API request rate, latency, 4xx/5xx, feedback submission failures, rate-limit events, admin/department authentication failures, authorization denials, PostgreSQL health/connections/storage, backup age and restore results.
- Use structured logs with UTC timestamp, request/correlation ID, route class and outcome. Redact passwords, session tokens, phone numbers, feedback text, case notes and other customer PII.
- Audit administrator login, department account changes, permissions, showroom configuration, case-note access/changes, retention/deletion and backup/restore actions.
- Alert on repeated login failures, unusual submission spikes, sustained 5xx, database/storage pressure, failed backup, restore failure and TLS certificate expiry. Thresholds and alert recipients require approval.
- Keep health endpoints minimal and non-sensitive. Document log access, redaction, retention, time synchronization, incident escalation, backup encryption/key custody and recovery ownership.

Public release remains blocked until CX1 and the approved ingress/recovery gates have testable evidence. No live host, firewall, Mailcow proxy or deployed environment file inspection is claimed.

## Deployment lifecycle audit — 2026-12-25

CX-OPS-011 | Medium | Installer/updater interpreted leading-zero port numbers as octal; update merged mutable origin ref, wrote backups under inherited umask, and did not reload bind-mounted Nginx config. | Normalize decimal ports, lock in .git, merge inspected SHA, private backup output and recreate frontend only. | FIXED—UNVERIFIED; acceptance: synthetic leading-zero ports, concurrent process rejects, 0600 successful backup, exact inspected SHA and frontend endpoint serves new configuration; isolated staging health/restore pending; no ingress binding changed.

Verification, 2026-12-25: Exact code commit 0c9c9af697065dab45d339b65e40759913c33842: all four shell files passed bash -n; decimal port synthetic examples pass, #293 (https://github.com/binesheb/jayalakshmi-customer-experience/actions/runs/51782223667) succeeded including shell syntax, Compose validation and PostgreSQL-backed integration tests. Full update and backup/restore drill still pending; status FIXED—UNVERIFIED for complete acceptance.
