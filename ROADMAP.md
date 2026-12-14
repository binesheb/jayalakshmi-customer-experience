# Security and Engineering Roadmap

**Status:** Active remediation; not a security certification.
**Scope:** Jayalakshmi Silks Customer Experience Portal.
**Rule:** A task is complete only when the code change, automated regression test, deployment verification, and evidence are recorded.

## Remediation register

| ID | Priority | Finding / control | Current status | Acceptance evidence |
|---|---|---|---|---|
| CX-001 | P0 | Remove shared `admin/admin` first-run credential | Verified in CI run 38; fresh-install smoke test pending | Fresh database rejects missing/weak/default password; installer generates a unique secret; password hash verified by tests |
| CX-002 | P0 | Ensure destructive reset never recreates a shared credential | Verified in CI run 38; destructive reset rehearsal pending | Reset script generates a new secret after backup and before volume removal; reset test/rehearsal required |
| CX-003 | P1 | Verify administrator authentication, authorization, and credential-change flows | Open | Endpoint-by-endpoint authorization tests and negative tests |
| CX-004 | P1 | Verify department session expiry, CSRF protection, revocation, and role boundaries | Open | Automated session/CSRF/role regression suite |
| CX-005 | P1 | Verify reverse-proxy trust, HTTPS-only exposure, and HTTP Basic credential transport | Open | Production proxy configuration review and external TLS/HTTP checks |
| CX-006 | P1 | Add dependency vulnerability and secret scanning to CI | Open | CI run evidence, reviewed alerts, documented exceptions |
| CX-007 | P1 | Verify backup confidentiality, restore procedure, and retention | Open | Restore rehearsal with integrity check and access-control evidence |
| CX-008 | P2 | Add rate limiting and authentication abuse monitoring | Open | Load/abuse tests and operational alert evidence |
| CX-009 | P2 | Add SBOM and container image provenance/scanning | Open | Generated SBOM and image scan attached to release |
| CX-010 | P2 | Validate logging redaction and privacy-safe retention | Open | Tests proving credentials, phone numbers, and internal notes are not leaked |

## Current review branch

Branch: `security/secure-first-admin-bootstrap`

Changes in this branch:
- Removed application-level fallback to `admin/admin`.
- New database initialization now fails closed unless a unique password of at least 16 characters is configured.
- Docker Compose requires `ADMIN_PASSWORD` rather than silently supplying a default.
- Fresh install creates a 192-bit random password and prints it once after a successful health check.
- Installer refuses the legacy `ADMIN_PASSWORD=admin` setting rather than silently redeploying it.
- Updater preserves the existing database administrator credential record and uses `.env` only as the first-run bootstrap source; new/empty databases fail closed on missing, weak or legacy default passwords.
- Destructive data reset generates a new password and updates the protected `.env` before recreating the database.
- Added regression tests for missing, weak, legacy, valid, and existing-database credentials.
- Added a minimal CI workflow for the regression suite.

## Release gates

1. CI must pass on the pull request.
2. The installer and reset scripts must pass shell syntax checks and be reviewed against actual deployment behavior.
3. Existing production database credentials and volumes must remain unchanged during ordinary update.
4. A fresh isolated installation must display a unique password, and login must succeed with it.
5. A reset rehearsal must create a protected backup, create a new unique credential, and pass health checks.
6. Production proxy configuration must be reviewed before calling the deployment secure.
7. No P0/P1 finding may be marked closed without reproducible evidence.

## Out of scope for this branch

This branch does not certify the entire application, production host, Mailcow reverse proxy, network perimeter, third-party dependencies, or GitHub account security. Those require separate verification.


## Dependency audit finding — 2026-12-14

| ID | Severity | Finding | Evidence | Status |
|---|---|---|---|---|
| CX-011 | P1 | Vulnerable pinned web dependencies | CI run 21 `pip-audit` identified 26 advisory records affecting `python-multipart 0.0.20` and transitive `starlette 0.46.2` (from `fastapi 0.115.12`). | Verified by pip-audit in CI run 38; no known vulnerabilities reported for the pinned dependency set |

Remediation on this branch:
- `fastapi` upgraded to 0.168.0.
- `python-multipart` upgraded to 0.0.34.
- CI must rerun `pip-audit` and the full regression suite before this item can be marked VERIFIED.


CI evidence: https://github.com/binesheb/jayalakshmi-customer-experience/actions/runs/49338704463 — compile, shell syntax, pip-audit, and administrator-bootstrap regression tests all passed. The separate Build and validate workflow also passed Compose validation, API smoke tests, and Docker image build (https://github.com/binesheb/jayalakshmi-customer-experience/actions/runs/49338704518). Production install and destructive-reset rehearsals remain open.
