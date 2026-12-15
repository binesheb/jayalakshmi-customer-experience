# jayalakshmi-customer-experience — Implementation Roadmap

**Canonical implementation roadmap** · Baseline: 2026-12-14 · **NOT ASSESSED**

Repository: `binesheb/jayalakshmi-customer-experience`. This roadmap governs requirements, implementation, security, testing, release and operations. Establish project scope, users, data classes, supported platforms and integrations from repository evidence; unknowns remain NOT ASSESSED.

## Industry baseline

- [NIST SSDF SP 800-218 v1.1](https://csrc.nist.gov/pubs/sp/800/218/final) — secure development lifecycle.
- [OWASP ASVS 5.0.0](https://asvs.owasp.org/), [OWASP Top 10](https://owasp.org/www-project-top-ten/) and [Cheat Sheets](https://cheatsheetseries.owasp.org/) — web/API verification at a risk-appropriate level.
- [CWE](https://cwe.mitre.org/) — weakness classification.
- [SLSA v1.2](https://slsa.dev/spec/v1.2/) and [OpenSSF Scorecard](https://scorecard.dev/) — supply-chain security.
- Applicable [CIS Benchmarks](https://www.cisecurity.org/cis-benchmarks) and vendor hardening guidance.
- Adapt to infrastructure, mobile, firmware, data and documentation scope. No certification claim is implied.

## Requirements and architecture traceability

- [ ] Identify authoritative PRD and map each requirement to code/config, tests and acceptance evidence.
- [ ] If PRD is absent, record it and decide whether a PRD is required before further delivery.
- [ ] Reconcile stale/contradictory docs; maintain one authoritative source per topic.
- [ ] Document system context, roles, data classification, interfaces, trust boundaries, data flows and threat model.
- [ ] Maintain architecture and ADRs; link existing security findings, release and operations documents.

## Delivery phases

| Phase | Deliverable / exit gate | Status |
|---|---|---|
| P0 Discovery | Inventory PRD, source, tests, dependencies, CI, deployment and docs | NOT ASSESSED |
| P1 Design | Architecture, threat model, data flows, ADRs and acceptance criteria | NOT ASSESSED |
| P2 Foundation | Reproducible build, secure config/secrets, CI and test harness | NOT ASSESSED |
| P3 Implementation | Traceable features, migrations and acceptance tests | NOT ASSESSED |
| P4 Assurance | Security, SCA, static, integration, privacy and recovery tests | NOT ASSESSED |
| P5 Release | Version, notes, SBOM, provenance/signing where feasible, deployment and rollback | NOT ASSESSED |
| P6 Operations | Monitoring, audit, backup/restore, incident response and vulnerability handling | NOT ASSESSED |

## Security, privacy and reliability

- [ ] Threat model critical assets, attack surface, trust boundaries and abuse cases.
- [ ] Verify authentication, server-side authorization, role separation and least privilege.
- [ ] Validate inputs/outputs, injection, file handling, CSRF/session protections and rate limits as applicable.
- [ ] Scan secrets and protect credentials in source, logs, images, CI and release artifacts.
- [ ] Review encryption, key/certificate lifecycle, PII minimization, retention, deletion and audit logs.
- [ ] Review dependencies, licenses, provenance, patching, CI permissions, branch protection and workflow pinning.
- [ ] Review network exposure, container/host hardening, service accounts, filesystem permissions and backup/recovery.
- [ ] Track each issue with ID, severity, confidence, exact path/line, evidence, impact, standard mapping, remediation, verification and residual risk.

## Quality and release gates

- [ ] Unit, integration, end-to-end, authorization and negative tests.
- [ ] Static analysis, lint/type checks, dependency/SCA, license and secret scanning.
- [ ] IaC/container/configuration scans where applicable.
- [ ] SBOM and artifact integrity/provenance; signing where supported.
- [ ] Performance, compatibility, resilience and privacy checks as applicable.
- [ ] Migration, backup restore, rollback and disaster-recovery rehearsal for stateful systems.
- [ ] Release requires CI evidence and no unresolved release-blocking findings.

## Deployment and documentation

Document prerequisites, environments, ports/network flows, configuration and secret provisioning, persistent data, migrations, health checks, logging/monitoring, backup/restore, upgrade, rollback, support and incident response. Maintain authoritative PRD, architecture/ADR, SECURITY, test, install, operations/recovery and troubleshooting docs; cross-link existing materials and consolidate duplicate plans.

## Work register

Statuses: **NOT ASSESSED, OPEN, PLANNED, IN PROGRESS, BLOCKED, FIXED—UNVERIFIED, VERIFIED, ACCEPTED RISK**. VERIFIED requires implemented fix, test/evidence, reviewer and date. Accepted risk requires rationale, approver and review date.

| ID | Task | Priority | Status | Acceptance evidence |
|---|---|---|---|---|
| ENG-001 | PRD, architecture and repository traceability | High | NOT ASSESSED | Requirements-to-code/test map |
| SEC-001 | Threat model and security verification | Critical | NOT ASSESSED | Control matrix and test evidence |
| QA-001 | Automated quality/security gates | High | NOT ASSESSED | Passing CI reports |
| OPS-001 | Production deployment, rollback and recovery | High | NOT ASSESSED | Approved rehearsal evidence |

Each finding includes severity, confidence, exact path/line, evidence, impact, control mapping, fix, verification, dependencies, known owner and residual risk.

## Change control

Documentation-only changes may proceed. Production, credentials, customer/employee data, network exposure, destructive migrations and persistent storage changes require explicit approval, backup, change plan and rollback. Never claim fixes without implementation and verification. Review every audit cycle; preserve evidence and history.

## Review log

| Date | Result |
|---|---|
| 2026-12-14 | Canonical roadmap baseline created; project-specific status NOT ASSESSED pending evidence-based review |


## 12. Known security findings — linked remediation register

Findings below are carried forward from code/configuration review. They remain open pending implementation and test evidence. See [security remediation detail](../SECURITY-REMEDIATION-ROADMAP.md).

| ID | Severity | Finding | Required verification | Status |
|---|---|---|---|---|
| CX-SEC-001 | High | Fresh-install administrator uses predictable `admin/admin` fallback. | CSPRNG-generated unique secret, mode-600 credential file, no secret in logs/images/Git, fail-closed missing-secret test, forced password change. | OPEN |
| CX-SEC-002 | High | Docker app port is published beyond loopback in the reviewed compose configuration. | Restrict to loopback/private interface; verify reverse proxy path and external port scan. | OPEN |
| CX-SEC-003 | Medium | Public event/feedback APIs can create event rows and admin notifications without authentication. | Rate limits, payload limits, abuse monitoring, bounded retention and legitimate-feedback regression tests. | OPEN |

Preserve existing production credentials and data during remediation. Do not mark the current production account compromised based only on fresh-install defaults.


## Fresh source reassessment — 2026-12-16

### Evidence scope

Fresh inventory returned 55 accessible repositories (43 public, 12 private; 0 archived and 0 zero-size in this response). This repository's recursive `main` tree contained 33 entries and GitHub reported `truncated=false`.

Inspected: `README.md`, `app/main.py`, `docker-compose.yml`, `install.sh`, `update.sh`, `reset-data.sh`, `.env.example`, `.github/workflows/build.yml`, `frontend/config.js`, `docs/INSTALLATION.md`, `docs/TROUBLESHOOTING.md`, this roadmap, `SECURITY-REMEDIATION-ROADMAP.md` and the legacy security-roadmap pointer.

### Confirmed project context and documentation consistency

The README describes a production customer-feedback and department case-management service with a SQLite database on a named Docker volume. It documents a public HTTPS reverse-proxy endpoint and says host port 3004 should remain private. Customer records include optional name, phone and feedback message; department accounts and case records are also stored. The project is stateful and handles customer personal data.

The README says fresh installation seeds `admin/admin`; `install.sh` writes those literal values into a new `.env` and adds them if absent; `docker-compose.yml` independently falls back to `admin/admin`. This is consistent across those files but unsafe for a publicly reachable production application. `app/main.py` defaults the username to `admin` and the password to an empty string when environment variables are absent; the Compose fallback supplies the predictable password in the documented deployment path. The installer chmods `.env` to 0600, which is positive but does not make a known default safe.

The README and deployment guide describe port 3004 as private/reverse-proxy upstream, but Compose publishes `"${APP_PORT}:8000"` without an explicit host IP. This confirms all-interface publication in the Compose declaration; actual external reachability depends on host firewall, routing and proxy configuration and remains NOT ASSESSED.

The update script creates a SQLite online backup only when the old application container is running. If the container is absent or stopped, it logs that backup was skipped and continues with the code update/build/start path. The backup is stored under the same installation directory on the production host; no off-host copy or tested restore evidence was established in the inspected repository.

### Findings and linked tasks

| ID | Severity | Confidence | Status | Evidence and impact | Remediation / acceptance criteria | Residual risk |
|---|---|---|---|---|---|---|
| CX-SEC-001 | High | High | OPEN | `install.sh` seeds `ADMIN_USERNAME=admin` and `ADMIN_PASSWORD=admin`; `docker-compose.yml` repeats these fallback values. README and installation guide publish the fresh-install credential. A fresh deployment exposed before password change is vulnerable to takeover. | Generate a unique cryptographically random initial secret, store only in a protected one-time handoff file, fail closed if absent, require setup completion/password change, and test two fresh installs produce different credentials with no secret in logs/image/Git. Preserve existing database credentials on upgrades. | Existing production credential state was not inspected; do not infer it uses the default. |
| CX-SEC-002 | Medium | High for code/config; live exposure NOT ASSESSED | OPEN | `docker-compose.yml` publishes `"${APP_PORT}:8000"` without a loopback bind. This can bypass intended reverse-proxy TLS, headers, limits and logging if host firewall allows access. | Bind to loopback if Mailcow proxy is the only ingress, or document/enforce a trusted ingress network. Validate Compose, test direct host/LAN/external access and confirm public HTTPS still works. | Actual host firewall and reachability not inspected. |
| CX-SEC-003 | Medium | High | OPEN | `app/main.py` exposes unauthenticated public `/api/events` and `/api/feedback` submission paths that persist rows and notifications. | Keep legitimate customer feedback public but implement per-IP/showroom throttling, body/rate limits, bounded analytics retention, abuse monitoring and regression tests. | Live abuse rate and production impact not measured. |
| CX-OPS-001 | High | High | OPEN | `update.sh` explicitly skips its automatic SQLite pre-update backup if the old container is absent or stopped, then continues with fast-forward/build/deploy. This can allow startup migrations without a pre-change backup. | Fail closed for stateful updates when a consistent backup cannot be produced or an independently verified recovery point is supplied. Add tests for stopped/missing container, missing DB, failed backup and healthy backup. Require restore evidence before migration release. | Current host volume and independent backup status not inspected. |
| CX-OPS-002 | High | Medium | NOT ASSESSED | Repository docs describe pre-update backups under the same install directory. No off-host backup target, retention policy, encryption evidence or restore rehearsal is established by the inspected files. | Define RPO/RTO, encrypted off-host backup, access restrictions, retention, alerting and scheduled isolated restore tests. | Production backup infrastructure was not accessed; absence in repo does not prove no external backup exists. |
| CX-GOV-001 | Low | High | OPEN | `SECURITY-REMEDIATION-ROADMAP.md` repeats the CX-SEC-003 section twice; the legacy `docs/SECURITY-ROADMAP.md` correctly points to the canonical register. | Remove the duplicate section from the canonical register while preserving the original finding and history; keep the legacy pointer as a pointer only. Validate unique finding IDs. | No functional security impact; duplicate wording can cause status drift. |

### Quality gates and assurance mapping

- NIST SSDF 1.1: PO.1/PO.3 (roles and risk), PS.1/PS.2 (protect software and release artifacts), PW.4/PW.7 (secure code and review), RV.1/RV.2 (vulnerability response).
- OWASP ASVS 5.0.0 Level 2 is the provisional target for the authenticated admin and department web/API surface; public feedback endpoints need abuse/rate-limit and input-validation controls, not blanket authentication that would break customer submission.
- CWE mappings: CX-SEC-001 CWE-798/CWE-521; CX-SEC-002 CWE-668/CWE-923; CX-SEC-003 CWE-400/CWE-770; CX-OPS-001 CWE-703/CWE-754 (unsafe recovery failure handling).
- SLSA/OpenSSF: pin Actions to full SHAs, explicit job permissions, dependency lock and provenance/SBOM.
- Stateful release gates: successful consistent backup, independent recovery point, isolated restore, migration test, health check and rollback rehearsal.
- Required CI improvements: Python tests, API authorization/abuse tests, shell syntax and ShellCheck for scripts, secret scan, dependency/SCA and license checks, Docker/Compose configuration checks, SBOM and provenance where feasible.

### Verification limits

The tree was complete and targeted files above were retrieved. No code, tests, shell scripts, container build, SCA/secret scan, database, live server, reverse proxy, firewall, or backup target was executed or inspected. No finding is VERIFIED. No production data, credentials, network configuration or service was changed.

### Review log

| Date | Result |
|---|---|
| 2026-12-16 | Refreshed 55-repository inventory; complete 33-entry tree and targeted application/deployment/recovery review; added one operational finding, one NOT ASSESSED backup item and one governance cleanup item. |
