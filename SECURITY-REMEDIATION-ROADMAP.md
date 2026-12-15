# Security Remediation Roadmap

Last reviewed: 2026-12-14
Scope: code and installer review of the default branch. Findings are evidence-based; this is not a penetration-test report.

## CX-SEC-001 — High — Default administrator credential on fresh installation

- **Status:** Open — fix and verification required.
- **Affected files:** `install.sh`; `app/main.py`; `docs/INSTALLATION.md`.
- **Evidence:** The installer creates a new `.env` with `ADMIN_USERNAME=admin` and `ADMIN_PASSWORD=admin`, and also adds those values when missing. It prints that the first database administrator is seeded as `admin / admin`. Application startup falls back to username and password `admin` when the environment variables are empty. The installation guide confirms the same default.
- **Impact:** A fresh deployment reachable through a public or shared network can be taken over by anyone who knows the published default credential before the operator changes it. The README documents a production public URL, so the first-run flow must not rely on a manual password change after exposure.
- **Required fix:**
  1. Generate a cryptographically random, unique initial administrator password during first installation (e.g. OpenSSL CSPRNG).
  2. Display it once at the end of installation and write it only to a mode-600 credential file; clearly instruct the operator to transfer it to an approved password manager and securely remove the local copy.
  3. Do not print or commit the password to logs, Git, Docker image layers, or world-readable files.
  4. Remove the application fallback to the literal `admin` password. If first-run credentials are absent, fail closed with a clear startup/configuration error.
  5. Preserve existing database credentials and volumes on upgrades; never reset production administrator credentials as a side effect.
  6. Add a mandatory first-login password-change flow or equivalent enforced setup completion state before public use.
  7. Update README and installation/troubleshooting documentation to remove the default credential claim.
- **Verification required:**
  - Fresh-install test proves each install gets a different high-entropy password.
  - Confirm credentials file permissions are 0600 and no password appears in console logs after initial display, Compose config output, image layers, or Git.
  - Start app with missing/empty admin secret and confirm safe failure rather than `admin`.
  - Confirm existing database and administrator credentials survive install/update/rebuild.
  - Test login, forced password change, logout and subsequent login with the changed password.
- **Production note:** The installation guide says the existing production account was changed after installation. This finding is about fresh installations and does not establish that the current production account uses the default.

## CX-SEC-002 — Medium — Public event and feedback endpoints require abuse controls

- **Status:** Review required.
- **Affected files:** `app/main.py`.
- **Evidence:** `/api/events` and `/api/feedback` accept unauthenticated public submissions and write rows to SQLite; each event also creates an admin notification.
- **Impact:** Automated submissions can inflate analytics, create false customer-care cases and notifications, and consume database/storage resources.
- **Required fix:** Add layered rate limits (per-IP and per-showroom), request size limits, bounded retention/cleanup for analytics events, abuse monitoring and alerting. Keep public customer submission possible; do not apply admin authentication to customer feedback.
- **Verification:** Load/abuse tests, rate-limit tests, payload boundary tests, and confirmation that legitimate showroom feedback remains available.

## Review limitations

The installer, application startup/database initialization, selected public endpoints, and installation guide were inspected. The complete application, every route, dependencies, CI workflows, live proxy configuration, and production runtime were not exhaustively tested. No live system changes were made.


## CX-SEC-003 — High — application service port is published on all host interfaces
- **Status:** OPEN — live network exposure requires host verification.
- **Confidence:** High for Compose declaration; actual reachability NOT ASSESSED.
- **Affected path:** `docker-compose.yml`, application service `ports`.
- **Evidence:** Compose publishes the application port without a loopback host-IP restriction or a reverse-proxy-only boundary in this file. The README describes a production public URL. The current firewall and reverse-proxy configuration were not inspected.
- **Impact:** Direct access to the application service may bypass intended reverse-proxy TLS, security headers, request limits and access logging. This increases exposure of the public feedback and administrative application surface.
- **Mapping:** CWE-668, CWE-923; OWASP ASVS V9 Communications and V13 API/Web Service.
- **Remediation:** Bind the application service to loopback when only a reverse proxy should reach it, or document and enforce an explicit trusted ingress boundary. Verify host firewall, TLS termination, proxy forwarding and allowed origins. Do not block legitimate public customer feedback.
- **Verification:** external direct-port access is denied; approved HTTPS ingress works; TLS, host firewall and proxy headers are verified on the actual deployment; public feedback abuse controls remain effective.
- **Residual risk:** Live host firewall and production reachability remain NOT ASSESSED.


## CX-SEC-003 — High — application service port is published on all host interfaces
- **Status:** OPEN — live network exposure requires host verification.
- **Confidence:** High for Compose declaration; actual reachability NOT ASSESSED.
- **Affected path:** `docker-compose.yml`, application service `ports`.
- **Evidence:** Compose publishes the application port without a loopback host-IP restriction or a reverse-proxy-only boundary in this file. The README describes a production public URL. The current firewall and reverse-proxy configuration were not inspected.
- **Impact:** Direct access to the application service may bypass intended reverse-proxy TLS, security headers, request limits and access logging. This increases exposure of the public feedback and administrative application surface.
- **Mapping:** CWE-668, CWE-923; OWASP ASVS V9 Communications and V13 API/Web Service.
- **Remediation:** Bind the application service to loopback when only a reverse proxy should reach it, or document and enforce an explicit trusted ingress boundary. Verify host firewall, TLS termination, proxy forwarding and allowed origins. Do not block legitimate public customer feedback.
- **Verification:** external direct-port access is denied; approved HTTPS ingress works; TLS, host firewall and proxy headers are verified on the actual deployment; public feedback abuse controls remain effective.
- **Residual risk:** Live host firewall and production reachability remain NOT ASSESSED.


## 2026-12-16 reassessment additions

### CX-OPS-001 — High — Update can proceed without a pre-update database backup

- **Status:** OPEN.
- **Confidence:** High.
- **Affected file:** `update.sh`.
- **Evidence:** When the expected application container is not present or not running, the updater logs that it is skipping the automatic pre-update database backup. It then continues through fast-forward, image build and service recreation. The application is stateful and startup may apply schema migrations.
- **Impact:** A migration or startup regression can leave the persistent SQLite database without a pre-change recovery point.
- **Remediation:** Fail closed for stateful deployment when the application database cannot be backed up consistently. Permit an alternative only when an independently verified backup identifier and restore point are explicitly supplied. Never silently proceed without a recovery point.
- **Verification:** Test missing container, stopped container, missing database, failed SQLite online backup, unwritable backup directory and successful backup paths. Confirm deployment stops before code migration when backup cannot be verified; perform an isolated restore test.
- **Residual risk:** Live database volume and actual off-host backup configuration were not inspected.

### CX-OPS-002 — High — Independent backup and restore capability not established

- **Status:** NOT ASSESSED.
- **Confidence:** Medium.
- **Affected assets:** SQLite customer feedback, department cases/accounts, showroom configuration, analytics and branding assets.
- **Evidence:** The repository documents pre-update backups under the installation directory. The inspected files do not establish an encrypted off-host backup target, independent retention, restore monitoring or a completed restore rehearsal.
- **Impact:** Loss or corruption of the production host/storage could remove both the database and its same-host recovery copies.
- **Remediation:** Define RPO/RTO; implement encrypted, access-controlled off-host backups covering the SQLite database and required branding/configuration; alert on failures; periodically restore to an isolated environment.
- **Verification:** Produce a dated restore report showing row-count/integrity checks, application startup and functional feedback/case workflows in the isolated environment.
- **Residual risk:** External backup services and host configuration were not accessed; no claim is made that such backups do not exist.

### CX-GOV-001 — Low — Duplicate CX-SEC-003 entry in canonical register

- **Status:** OPEN.
- **Confidence:** High.
- **Affected file:** `SECURITY-REMEDIATION-ROADMAP.md`.
- **Evidence:** The CX-SEC-003 section appears twice with identical text.
- **Impact:** Duplicated remediation records can drift and confuse audit status.
- **Remediation:** Retain one canonical CX-SEC-003 record and its evidence; keep `docs/SECURITY-ROADMAP.md` as the legacy pointer.
- **Verification:** Search the canonical register and confirm exactly one section per stable finding ID; confirm all original evidence and remediation content remains.
- **Residual risk:** Documentation consistency only.
