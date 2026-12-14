# Security review and remediation roadmap

Last reviewed: 2026-12-14
Scope: repository default branch, README, installer, Compose deployment and application bootstrap/authentication code. This is a source review, not a live-host penetration test.

## Open findings

### CX-SEC-001 — High: Fresh-install administrator password is predictable
- **Affected paths:** `install.sh` (fresh `.env` creation and default insertion); `docker-compose.yml` (`ADMIN_USERNAME` / `ADMIN_PASSWORD` fallback); `app/main.py` (initial administrator seed).
- **Evidence:** the installer writes `ADMIN_USERNAME=admin` and `ADMIN_PASSWORD=admin` for a new environment and prints that the first database administrator credentials are `admin / admin`. Compose independently defaults both values to `admin`.
- **Impact:** a newly deployed instance reachable by an attacker may expose the administrator dashboard to credential guessing using a public/default credential. The risk is elevated because the Compose port is published on all host interfaces unless constrained by the host firewall.
- **Required fix:** generate a cryptographically random one-time administrator password during fresh install, display it once at the end, persist only its hash in the application database, and remove insecure Compose defaults. Refuse startup on a fresh database if a strong credential is not supplied. Existing database credentials must remain unchanged during upgrades.
- **Verification:** automated fresh-install test asserts generated password is non-default and high entropy; unauthenticated and default-credential login attempts fail; successful first login requires a password change; rerunning installer preserves existing accounts and does not reset credentials.
- **Status:** Open; no application or installer changes made in this review.

### CX-SEC-002 — High: Application port is published on every host interface
- **Affected path:** `docker-compose.yml`, `ports`.
- **Evidence:** `"${APP_PORT:?Set APP_PORT in .env before starting}:8000"` has no loopback host-IP restriction. README documents a reverse-proxy upstream, but Compose itself permits direct access on the host's network interfaces.
- **Impact:** the service may bypass intended reverse-proxy TLS, access controls, request limits and security headers if the host firewall/network permits access to the published port.
- **Required fix:** bind the application port to loopback when only the local reverse proxy is intended to reach it (for example `127.0.0.1:${APP_PORT}:8000`), or document and enforce a narrowly scoped private interface/firewall rule for approved internal clients. Keep the customer-facing public endpoint behind the managed TLS proxy.
- **Verification:** inspect `docker compose config`; from a separate LAN host and an external network, direct host-port access must fail; reverse-proxy HTTPS path must continue to pass health and functional tests.
- **Status:** Open; no deployment changes made in this review.

## Documentation / acceptance gates
- README currently describes the initial `admin / admin` credential and immediate password change; update it only after the secure bootstrap change ships.
- Add regression tests for fresh install, existing-volume upgrade, credential persistence, direct-port network reachability, session/CSRF behavior, and authorization boundaries.
- Confirm the production firewall and reverse-proxy configuration on the live host; repository inspection cannot prove the current network exposure.
- Do not run destructive reset scripts or remove production volumes while testing.

## Review limitations
This review inspected the default branch's root inventory, README, installer, Compose file and the beginning of application bootstrap/database code. It did not inspect every application route, frontend component, dependency advisory, CI job, or live production host. Findings are not a complete penetration-test result.
