# Security remediation roadmap — PostgreSQL fresh-install release

Last reviewed: 16 December 2026.

## Scope and data classification

The Customer Experience portal accepts unauthenticated customer feedback and event submissions and stores customer phone numbers, optional names, feedback messages, case notes, department accounts, showroom configuration and analytics. Treat the database and backups as confidential business/customer data.

This branch is a fresh PostgreSQL deployment. It does not migrate the prior SQLite database.

## Implemented controls in this branch

| Area | Control | Evidence / implementation |
|---|---|---|
| Database | PostgreSQL 17 with a dedicated app database/user | `docker-compose.yml`, `install.sh` |
| Network | PostgreSQL has no published host port; app and DB use a dedicated internal Compose network | `docker-compose.yml` |
| Credentials | Installer generates random admin and DB passwords; no `admin/admin` fallback | `install.sh`, `app/main.py` |
| Secret file | Installer creates `.env` under umask 077 and chmod 600 | `install.sh` |
| Authentication | Admin password hash uses PBKDF2-HMAC-SHA256; comparisons use constant-time compare | `app/main.py` |
| SQL | psycopg parameterised queries; generated IDs use RETURNING | `app/main.py` |
| Persistence | Separate persistent volumes for PostgreSQL and branding | `docker-compose.yml` |
| Health | PostgreSQL readiness and application health checks | `docker-compose.yml` |
| Updates | Fast-forward-only updater; pre-update pg_dump; stops if backup cannot be produced | `update.sh` |
| Destructive reset | Legacy SQLite reset utility disabled | `reset-data.sh` |
| CI | PostgreSQL-backed API integration workflow | `.github/workflows/build.yml`, `scripts/smoke-test.sh` |

## Release gates still required before production use

| Priority | Requirement | Verification evidence needed | Status |
|---|---|---|---|
| Critical | Complete PostgreSQL integration test suite passes | GitHub Actions run on final commit | OPEN |
| Critical | Clean-host installer succeeds end-to-end | Disposable Ubuntu/Docker host test with selected free and occupied ports | OPEN |
| High | Restore drill | Restore a pg_dump into isolated PostgreSQL and verify feedback/case counts | OPEN |
| High | Off-host encrypted backup policy | Approved destination, retention, alerting and restore test | OPEN |
| High | Reverse-proxy/firewall validation | Confirm only intended app upstream is reachable and 5432 is not exposed | OPEN |
| High | Rate limiting and abuse controls for public submission endpoints | Load/abuse test and operational thresholds | OPEN |
| Medium | Session hardening and account lifecycle review | Cookie flags, CSRF, expiry and revocation tests | OPEN |
| Medium | Dependency and container image vulnerability scan | Recorded scan report and remediation | OPEN |
| Medium | Structured audit trail for privileged changes | Testable actor/action/timestamp records and retention | OPEN |
| Medium | Privacy and retention policy for customer phone/feedback | Approved business policy and deletion workflow | OPEN |

## Operational requirements

- Never commit `.env`, credentials, database dumps, customer records, certificates or private keys.
- Do not publish PostgreSQL port 5432.
- Keep `.env` mode 0600 and restrict root access.
- Keep database dumps encrypted and off-host; local backups alone are not disaster recovery.
- Restore-test backups on a schedule and record RPO/RTO.
- Do not run volume-prune or global Docker cleanup commands on the JSPL server.
- Keep Mailcow reverse proxy and certificate ownership unchanged.
- Treat CI smoke tests as mutating; run them only in disposable environments.

## Decision

The repository changes and CI results do not, by themselves, establish production readiness. Production approval requires every critical gate above, an approved fresh-data boundary, a tested restore and a controlled reverse-proxy cutover.
