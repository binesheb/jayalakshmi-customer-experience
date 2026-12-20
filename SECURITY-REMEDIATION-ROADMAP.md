# Security remediation roadmap — PostgreSQL release

Last reviewed: 16 December 2026.

## Scope and data classification

The Customer Experience portal accepts unauthenticated customer feedback and event submissions and stores customer phone numbers, optional names, feedback messages, case notes, department accounts, showroom configuration and analytics. Treat the database and backups as confidential business/customer data.

The current release uses PostgreSQL 17. It is a fresh-install boundary and does not migrate/import the former SQLite database.

## Implemented controls visible in the current source

| Area | Current implementation | Evidence |
|---|---|---|
| Database | PostgreSQL 17 with a dedicated database/user | `docker-compose.yml`, `install.sh` |
| Network | PostgreSQL has no published host port; app and database use a dedicated internal Compose network | `docker-compose.yml` |
| Initial secrets | PostgreSQL password generated randomly by installer; `.env` created under umask 077 and chmod 600 | `install.sh` |
| Administrator bootstrap | Installer currently permits the requested initial `admin/admin` fallback; custom password must be at least 12 characters | `install.sh`, `app/main.py` |
| Administrator authentication | Password hash uses PBKDF2-HMAC-SHA256; comparisons use constant-time comparison | `app/main.py` |
| Department authentication | Password hashes and server-side hashed session tokens; CSRF token validation for state-changing department actions | `app/main.py` |
| SQL | psycopg parameterised queries through the application DB wrapper | `app/main.py` |
| Persistence | Separate persistent volumes for PostgreSQL and branding | `docker-compose.yml` |
| Health | PostgreSQL readiness, application health and frontend container health checks | `docker-compose.yml` |
| Updates | Fast-forward-only updater; pre-update PostgreSQL logical dump; stops if DB is unavailable or backup is empty | `update.sh` |
| Destructive reset | Reset entry point is disabled and does not delete data | `reset-data.sh` |
| CI | PostgreSQL-backed API smoke test and Docker image build | `.github/workflows/build.yml`, `scripts/smoke-test.sh` |

**Important:** the initial `admin/admin` option is not a secure production credential. It is retained because it is an explicit installation requirement. The installer prints the credential after installation. Change it immediately before public use. Do not describe the current bootstrap as secure-by-default while this fallback remains enabled.

## Findings and release gates

The following controls require additional implementation or independently recorded verification. Do not mark them complete without evidence.

| ID | Priority | Finding / requirement | Verification evidence needed | Status |
|---|---|---|---|---|
| CX-SEC-001 | Critical | Remove or explicitly gate the shared `admin/admin` first-run password for internet-facing deployments | Fresh-install test proving a unique secret is generated or a secure override is mandatory; regression tests | OPEN |
| CX-SEC-002 | High | Complete PostgreSQL restore and disaster-recovery verification | Restore a `pg_dump` into isolated PostgreSQL; compare record counts and exercise the app | OPEN |
| CX-SEC-003 | High | Verify public endpoint abuse protections and rate limiting | Automated abuse/load tests, thresholds and operational alert evidence | OPEN |
| CX-SEC-004 | High | Verify reverse-proxy trust, HTTPS-only exposure and host firewall boundaries | Review Mailcow vhost and host firewall; confirm 5432 is unreachable externally | OPEN |
| CX-SEC-005 | High | Verify session expiry, cookie flags, CSRF, logout and role boundaries | Automated positive and negative tests for department accounts and session lifecycle | OPEN |
| CX-SEC-006 | High | Add dependency and container image vulnerability scanning | CI scan output, reviewed findings and documented exceptions | OPEN |
| CX-SEC-007 | Medium | Add structured audit trail for privileged changes | Actor/action/timestamp records, tests and retention policy | OPEN |
| CX-SEC-008 | Medium | Approve customer-data retention and deletion policy | Business-approved retention schedule and verified deletion workflow | OPEN |
| CX-SEC-009 | Medium | Verify log redaction and operational privacy | Tests proving passwords, tokens, phone numbers and internal notes are not leaked | OPEN |

## Operational security requirements

- Never commit `.env`, credentials, database dumps, customer records, certificates or private keys.
- Keep `.env` mode 0600 and restrict host access.
- Do not publish PostgreSQL port 5432.
- Keep database dumps encrypted and off-host; local backups alone are not disaster recovery.
- Restore-test backups on a schedule and record recovery point/recovery time objectives.
- Do not run volume-prune or global Docker cleanup commands on the JSPL server.
- Keep Mailcow reverse proxy and certificate ownership unchanged.
- Treat CI smoke tests as mutating; run them only in disposable environments.
- Rotate the default administrator credential immediately after fresh installation.
- Keep production credentials out of command history, issue comments and logs.

## Status semantics

- **Implemented** means the code is present.
- **Tested** means a repeatable test or review has passed and evidence is linked.
- **Deployed** means the change is confirmed on the target environment.
- **Verified** means the acceptance evidence for the specific control has been reviewed.
- **Open** means evidence is missing or the work is incomplete.

A successful CI run does not certify the production host, reverse proxy, backup recovery or every security control. Production approval requires the critical/high gates above to be assessed, a tested restore, an approved data boundary and a controlled reverse-proxy cutover.


## Reassessment — 2026-12-16

### CX-SEC-010 — Frontend port published without explicit host-interface binding

- **Severity:** High, conditional on host firewall and network topology.
- **Confidence:** High for configuration semantics; production exposure NOT ASSESSED.
- **Status:** OPEN.
- **Evidence:** `docker-compose.yml`, line 63: `- "${APP_PORT:?Set APP_PORT in .env}:80"`. The published port has no explicit host IP. Docker can expose it on all host interfaces. The documented Mailcow upstream does not itself prove other interfaces are blocked.
- **Impact:** Direct access may bypass assumptions about the reverse-proxy ingress boundary.
- **Affected assets:** Customer feedback portal, admin dashboard, department case portal and host network boundary.
- **Remediation:** Bind to an explicit interface compatible with Mailcow routing, or enforce a narrow firewall ingress policy. Do not change the live host without a tested change/rollback plan.
- **Verification criteria:** Compose shows intended host binding; approved proxy path works; disallowed LAN/WAN paths fail; negative reachability tests are recorded.
- **Residual risk:** Production firewall, Docker daemon configuration and live external reachability were not inspected.

## Scheduled audit evidence refresh — 2026-12-16

### CX-SEC-010 — current Compose publication re-check

- **Status:** OPEN — High (conditional on host firewall/topology). **Confidence:** High for configuration semantics; production exposure NOT ASSESSED.
- **Evidence:** `docker-compose.yml`, blob `bbff2228b81144b59656d3e057c07c62643ae671`, frontend service publishes `${APP_PORT}:80` at lines 61–62 without an explicit host IP. PostgreSQL and API remain on the internal Compose network and are not published in this file.
- **Impact:** Docker's default host publication can bind broadly, potentially bypassing intended reverse-proxy-only ingress assumptions.
- **Required action:** Inspect actual APP_PORT, host firewall, Docker daemon and Mailcow proxy route; then define an explicit interface or narrow firewall policy with a tested rollback plan. Do not change the production host during this documentation audit.
- **Verification:** Approved proxy path works; direct disallowed LAN/WAN paths fail; PostgreSQL remains unreachable externally; actual host firewall and Docker publication state are recorded.
- **Residual risk:** No host, firewall, daemon, reverse-proxy or external reachability checks were performed.



## Evidence recheck — 2026-12-17 05:24 IST

`CX-SEC-010` remains **OPEN / High**. Default-branch `docker-compose.yml`, blob `bbff2228b81144b59656d3e057c07c62643ae671`, publishes frontend as `${APP_PORT}:80` without an explicit host-interface binding. The database and API are on an internal network; frontend also joins an edge bridge. Actual host listener exposure, firewall behavior, reverse-proxy path and external reachability are **NOT ASSESSED**. Verify intended ingress architecture before changing the binding; preserve Mailcow/reverse-proxy routing. Acceptance: only approved ingress can reach the frontend port, with external probes and host socket/firewall evidence attached.

## Fresh connected-account recheck — 2026-12-17 10:24 IST

Re-fetched default-branch `docker-compose.yml`, blob `bbff2228b81144b59656d3e057c07c62643ae671`. The frontend service still publishes `${APP_PORT}:80` without explicit host-IP binding; the database and API remain on the internal Compose network, and frontend also joins the edge bridge. This confirms configuration semantics only. Actual host listener, firewall, Docker daemon, reverse-proxy routing and external reachability were not inspected. CX-SEC-010 remains OPEN; no infrastructure change or reachability test was performed.


## Fresh default-branch recheck — 2026-12-17 12:24 IST

- CX-SEC-010 remains HIGH / OPEN (conditional on host firewall and topology), high confidence for Compose configuration semantics. Re-fetched `docker-compose.yml`, blob `bbff2228b81144b59656d3e057c07c62643ae671`; frontend still publishes `${APP_PORT}:80` without explicit host-interface binding. PostgreSQL and API are not published in this Compose file and remain on the internal network; frontend joins internal and edge networks.
- Actual host listener, APP_PORT value, firewall, Docker daemon, Mailcow reverse-proxy routing and external reachability remain NOT ASSESSED. Do not alter production binding until intended proxy architecture and rollback are tested. Acceptance: approved proxy route works, disallowed direct LAN/WAN paths fail, PostgreSQL remains externally unreachable, and host socket/firewall evidence is recorded.
- No infrastructure configuration, application code or data was changed. No network test or production inspection was performed. Finding remains OPEN, not VERIFIED.

## Scheduled audit evidence — 2026-12-17

A fresh default-branch retrieval reconfirmed the Compose publication configuration. This is source-level revalidation only; host, firewall, reverse-proxy and internet reachability tests were not performed.

- **CX-SEC-010 — High — OPEN:** `docker-compose.yml`, blob `bbff2228b81144b59656d3e057c07c62643ae671`, 90 lines. The Nginx frontend publishes `${APP_PORT}:80` without an explicit host-interface binding and also joins an edge network. PostgreSQL and the API have no published host ports in this file and share the dedicated internal network. Actual exposure depends on host firewall, proxy and network configuration and remains **NOT ASSESSED**.
- Closure evidence: inspect effective Compose configuration, host listeners, firewall rules and reverse-proxy routes; verify intended access paths from an external test point; apply an approved least-exposure binding only after mapping the proxy topology; then repeat positive and negative reachability tests.

Reviewer: automated source recheck; human reviewer NOT RECORDED. No infrastructure configuration was changed. Residual risk remains OPEN pending runtime exposure verification.




## Fresh connected-account source revalidation — 2026-12-17 23:24 IST

### CX-SEC-001 — Critical — OPEN — initial admin/admin fallback reconfirmed
- **Confidence:** High for installer behavior; whether any deployed instance still uses the default is NOT ASSESSED.
- **Evidence:** Re-fetched `install.sh`, blob `1bef1cbf2864f0f68b90d366309f92d27879db31`. The installer defaults a blank administrator username to `admin`, defaults a blank password to `admin`, writes both into `.env`, then prints the administrator password to the terminal. Re-fetched `app/main.py`, blob `739d5bd045d802b368f121f8556668aa6f4bc4d7`; startup explicitly permits the password value `admin` as a compatibility exception to the 12-character custom-password minimum.
- **Impact/assets:** A fresh installation using defaults has a predictable administrator credential. Anyone able to reach the admin login and know the default can attempt access; actual reachability and current deployed credentials are NOT ASSESSED.
- **Remediation:** Retain this as an explicit legacy compatibility requirement only where operationally unavoidable; introduce a production-safe installer mode that requires a unique custom password or generates a high-entropy one-time credential, requires rotation before public cutover, and never prints secrets to shared logs/terminal capture. Do not silently remove the user's requested legacy behavior without a migration/compatibility plan.
- **Verification:** Fresh-install tests prove secure mode rejects blank/default password; compatibility mode is explicitly gated and warns; generated/entered secrets are not echoed or logged; first-login rotation is enforced before public exposure; existing installation/update/reset paths are regression-tested.
- **Mapping:** CWE-798, CWE-521; NIST SSDF PW.4/PW.5; OWASP ASVS 5.0 authentication/password requirements.
- **Residual risk:** No deployed .env was read, no login test was run, and no credential was changed.

### CX-SEC-010 — High — OPEN — frontend host publication rechecked
- **Confidence:** High for Compose configuration; runtime exposure NOT ASSESSED.
- **Evidence:** Re-fetched `docker-compose.yml`, blob `bbff2228b81144b59656d3e057c07c62643ae671`; frontend publishes `"${APP_PORT}:80"` without an explicit host IP. PostgreSQL and API are not published in this Compose file and remain on the internal network.
- **Remediation/verification:** Inspect effective Compose config, host listener, Docker daemon, firewall and Mailcow reverse-proxy route; ensure only approved ingress can reach the frontend; prove disallowed LAN/WAN paths fail. Do not change production binding without a tested topology/rollback plan.
- **Residual risk:** Host/firewall/reverse-proxy and external reachability remain NOT ASSESSED.

**Run boundary:** Direct source retrieval only. No installer, application, network, credential or data change; no tests or production inspection. No finding is VERIFIED. Human reviewer NOT RECORDED; automated source review date 2026-12-17.


## Fresh connected-account source revalidation — 2026-12-18 00:24 IST

- **CX-SEC-001 — Critical / OPEN:** Re-fetched `install.sh`, blob `1bef1cbf2864f0f68b90d366309f92d27879db31`. Blank administrator username/password inputs still default to `admin`/`admin`; the installer writes them to mode-0600 `.env` and prints both credentials to terminal output. The application compatibility path is intentionally retained. Deployed credential state NOT ASSESSED. Require secure production bootstrap (unique generated secret or mandatory custom secret), explicit opt-in only for legacy compatibility, credential rotation before public cutover, and fresh-install/upgrade tests.
- **CX-SEC-010 — High / OPEN:** Re-fetched `docker-compose.yml`, blob `bbff2228b81144b59656d3e057c07c62643ae671`. Frontend still publishes `${APP_PORT}:80` without explicit host-interface binding. PostgreSQL and API are not published in this file and remain on the internal network. Host listener, firewall, Docker daemon, Mailcow proxy and external reachability NOT ASSESSED.
- **Run boundary:** Source retrieval only. No live .env inspection, password rotation, firewall/proxy change, test, build or external probe. No finding is VERIFIED; human reviewer NOT RECORDED. Mapping: CWE-521/CWE-798/CWE-668; NIST SSDF v1.1 PW.4/PW.5/PW.7; OWASP ASVS 5.0.0 Level 2 target where applicable.

## Current source recheck — 2026-12-18 03:24 IST

- **CX-SEC-001 remains OPEN / Critical.** Re-fetched `install.sh`, blob `1bef1cbf2864f0f68b90d366309f92d27879db31`. Blank administrator inputs still fall back to username/password `admin/admin`; the password is written to `.env` and printed to terminal output. This is a source-level bootstrap finding, not evidence that a deployed instance uses the default. Deployed `.env` and actual credential state remain NOT ASSESSED.
- **CX-SEC-010 remains OPEN / High.** Existing Compose evidence still requires host-interface binding and deployment-boundary verification. The live host listener, firewall, Docker daemon, Mailcow proxy and external reachability remain NOT ASSESSED.
- No installation, credential rotation, firewall/proxy change, build or test was performed. No finding is VERIFIED.


## Evidence recheck — 2026-12-18

Fresh default-branch retrieval reconfirmed the installer behavior. The deployed `.env`, production administrator credential, host listener, firewall and reverse proxy were not inspected.

### CX-SEC-001 — insecure administrator bootstrap default

- **Status:** OPEN.
- **Confidence:** High for installer source behavior; deployed use of the default is NOT ASSESSED.
- **Evidence:** `install.sh`, blob `1bef1cbf2864f0f68b90d366309f92d27879db31`: lines 69–75 explicitly retain the `admin/admin` compatibility fallback; line 84 writes `ADMIN_PASSWORD` to the generated environment file; line 119 prints the administrator password to terminal output.
- **Impact / assets:** Fresh deployments can retain a predictable administrator credential; terminal/session logs and recordings may capture the printed password.
- **Remediation:** For production mode require a unique custom password or generate a one-time high-entropy credential; explicitly gate legacy compatibility; force rotation before network exposure; avoid printing secrets and restrict environment-file access.
- **Verification:** Fresh production install refuses the default; generated credentials are unique; logs contain no password; upgrade/reset tests preserve secure behavior; legacy mode is visibly explicit and cannot be selected accidentally.
- **Residual risk:** Existing installations may already have deployed the default; deployed credentials must be checked by the operator.

## Fresh installer revalidation — 2026-12-18

- **CX-SEC-001 remains OPEN — Critical.** Direct default-branch retrieval of `install.sh` (blob `1bef1cbf2864f0f68b90d366309f92d27879db31`) reconfirmed the documented `admin/admin` fallback, writing the selected/default password into `.env`, and printing the administrator password in terminal output. The deployed `.env` and deployed credentials were not inspected; this finding concerns the installer path, not proof that a running instance uses the default.
- **Required remediation:** generate a unique high-entropy initial password or require a custom one; make any legacy fallback an explicit, disabled-by-default compatibility mode; avoid printing secrets; require rotation before public exposure; add fresh-install, upgrade and reset regression tests.
- **Verification boundary:** source retrieval only; no installation was run and no production configuration was accessed or changed. No fix is claimed.

## Evidence refresh — 2026-12-18 13:24 IST

- **CX-SEC-001 remains OPEN — Critical.** Fresh source blob `1bef1cbf2864f0f68b90d366309f92d27879db31` for `install.sh` reconfirms the legacy `admin/admin` bootstrap path. Relevant source lines: 67: ADMIN_USERNAME="${ADMIN_USERNAME:-admin}"; 69: # The requested admin/admin fallback is retained for initial bootstrap compatibility.; 73: ADMIN_PASSWORD=<redacted>; 75:   die "Choose a custom administrator password of at least 12 characters, or leave it blank to use the initial default admin/admin."; 83: ADMIN_USERNAME=$ADMIN_USERNAME; 84: ADMIN_PASSWORD=<redacted>; 119: prints administrator password. This is an installer-source finding; deployed .env and deployed credential state remain NOT ASSESSED.
- **Required remediation:** generate a unique high-entropy initial password or require a custom one; make legacy fallback explicit and disabled by default; avoid printing secrets; force rotation before public exposure; add fresh-install, upgrade and reset regression tests.
- **Verification:** production install rejects default credentials; generated credentials are unique; logs contain no password; legacy compatibility cannot be selected accidentally; upgrade/reset tests pass.
- No install, credential rotation, production access or tests were performed. No finding is VERIFIED.

## Audit evidence refresh — 2026-12-19

- Fresh default-branch retrieval of `install.sh` returned blob `1bef1cbf2864f0f68b90d366309f92d27879db31`.
- Static inspection confirms the installer retains the `admin/admin` fallback, writes the supplied/default administrator credentials to `.env`, and prints the administrator password in terminal output.
- The production `.env`, actual deployed administrator credential, exposure and access logs were not inspected. Keep the finding OPEN; do not infer deployed credential state from the installer alone.
- Required release criteria remain: no predictable production default, explicit legacy compatibility gate, no credential disclosure in logs, and fresh-install/upgrade/reset regression tests.


## Default-branch evidence recheck — 2026-12-19

- **CX-SEC-001 remains OPEN.** Fresh retrieval of `install.sh` returned blob `1bef1cbf2864f0f68b90d366309f92d27879db31`. The installer still defaults a blank administrator username/password to `admin`/`admin`, writes both values to `.env`, and prints the password at the end. File mode hardening and refusal to overwrite an existing `.env` do not neutralize the shared default or terminal disclosure.
- **Required remediation:** remove the shared default for production installs; require a unique operator-supplied or securely generated one-time credential; never print it; require first-login rotation if a temporary bootstrap is unavoidable. Preserve refusal to overwrite existing `.env` and volume-protection behavior.
- **Verification:** fresh-install tests prove no shared credential exists, terminal/log capture contains no password, generated secret is unique, first login/rotation works, and existing data volumes remain untouched. Production `.env` remains NOT ASSESSED. Keep OPEN until tests and deployment review are recorded.

## Evidence refresh — 2026-12-19 07:24 IST

- **Status:** Existing finding remains OPEN; this is source-evidence refresh, not remediation or verification.
- **Source:** `install.sh`; blob SHA `1bef1cbf2864f0f68b90d366309f92d27879db31`.
- Fresh default-branch retrieval confirms install.sh retains the admin/admin fallback when values are not supplied, persists credentials in .env, and prints the administrator password. The deployed .env and live installation state are NOT ASSESSED. Preserve existing safeguards against overwriting .env and deleting Docker volumes during remediation. No application or deployment change was made.
- **Review scope:** Source/configuration retrieval only. No build, automated test, runtime test, deployment inspection or production access was performed in this update.


## Fresh audit evidence — 2026-12-19 08:24 IST

### CX-SEC-001 — insecure initial administrator fallback and credential disclosure

- **Status:** OPEN.
- **Confidence:** High for installer behavior; deployed credentials and exposure NOT ASSESSED.
- **Evidence:** install.sh lines 66–75 default blank administrator username/password to admin and explicitly preserve the admin/admin fallback. Lines 82–91 write administrator and database credentials into .env; lines 118–121 print the administrator password to terminal output. Fresh default-branch blob: 1bef1cbf2864f0f68b90d366309f92d27879db31.
- **Impact:** A predictable initial credential may permit administrator access if the service is reachable before rotation; terminal/log capture can disclose the bootstrap password.
- **Remediation:** Require a unique high-entropy bootstrap secret or one-time generated credential; do not echo secrets; preserve refusal to overwrite .env, mode 0600, internal database networking and no-volume-deletion behavior.
- **Verification:** Blank input cannot produce a known default credential; terminal output contains no password; bootstrap is one-time; clean installation and recovery tests pass; no existing .env or volumes are overwritten/deleted.
- **Residual risk:** Existing deployments may still use the default; deployed instance inventory and credential state remain NOT ASSESSED.


## Evidence refresh — 2026-12-19 09:24 IST

### CX-SEC-001 — insecure administrator bootstrap remains in installer

- **Status:** OPEN; source recheck only. No remediation or runtime verification is claimed.
- **Confidence:** High for the stated committed-source behavior.
- **Evidence:** `install.sh` blob `1bef1cbf2864f0f68b90d366309f92d27879db31` defaults blank username/password to `admin`, writes both administrator and database secrets to `.env`, and prints the administrator password. It also retains important protections: refuses to overwrite existing `.env`, sets mode 0600, uses an internal database network and does not delete volumes.
- **Impact:** A deployment left with the known bootstrap password may be compromised if reachable; terminal capture may disclose the credential.
- **Remediation:** Require a unique high-entropy one-time bootstrap credential or generate one securely without echoing it. Preserve `.env` refusal, mode 0600, internal DB networking and no-volume-deletion behavior.
- **Verification criteria:** Blank input cannot create known defaults; terminal/log output contains no password; bootstrap is one-time; fresh install/recovery tests pass; existing `.env` and volumes remain untouched.
- **Residual risk / limitations:** Deployed credential state and public exposure remain NOT ASSESSED.
- **Standards mapping:** NIST SSDF PW.4/PW.7/PW.8 as applicable; CWE-798/CWE-295 for HRONE, CWE-862/CWE-306 and CWE-116 for CRM as applicable, CWE-798 for bootstrap/device credentials, and relevant OWASP ASVS 5.0 controls for web/API projects. Firmware/network controls are adapted to device provisioning, authenticated transport and signed update requirements.


## Customer Experience installer revalidation — 2026-12-19 10:24 IST

- Fresh `install.sh` blob `1bef1cbf2864f0f68b90d366309f92d27879db31` retains the `admin/admin` fallback when blank values are supplied. The script writes the administrator password to `.env` (mode 600) and prints it to terminal output at completion. A comment says rotate after first login; this is not an enforcement control.
- Preserve existing safeguards: refuse to overwrite an existing `.env`; do not delete Docker volumes; retain isolated database/application network and frontend-only published port.
- **Status:** insecure bootstrap finding remains OPEN. Deployed `.env`, deployed password, exposure and compromise remain NOT ASSESSED. No installer or production change was made.
- **Verification:** blank credentials cannot create a usable default account; first-run credential is high-entropy and delivered through a protected one-time mechanism; terminal/log output contains no secret; upgrade/install preservation tests confirm existing `.env` and volumes are untouched.


## Fresh connected-account audit — 2026-12-19

### CX-SEC-001 — insecure initial administrator bootstrap

- **Status:** OPEN — Critical. **Confidence:** High.
- **Evidence:** Default-branch `install.sh`, blob `1bef1cbf2864f0f68b90d366309f92d27879db31`, explicitly retains the blank-password `admin` fallback, writes the resulting administrator password to `.env`, and prints the administrator password in terminal output. The script itself comments that the fallback is retained for compatibility.
- **Impact / assets:** A publicly reachable deployment installed with the fallback may be accessible using a predictable initial administrator credential; terminal/installer logs may retain the credential.
- **Remediation:** Replace the shared fallback with a generated one-time high-entropy bootstrap secret or require an explicit strong password; do not print secrets; display a safe one-time retrieval/confirmation flow; preserve existing protections against overwriting `.env`, deleting Docker volumes or affecting unrelated services.
- **Verification:** Fresh-install tests prove no shared default credential is accepted; captured stdout/stderr and logs contain no password; generated secret permissions and one-time use are tested; existing volume-preservation and no-overwrite regression tests pass.
- **Residual risk:** Existing deployed credentials and actual public reachability NOT ASSESSED. No live installation was changed.


## Fresh connected-account revalidation — 2026-12-19 18:24 IST

### CX-SEC-001 — Critical — OPEN — insecure initial administrator fallback reconfirmed
- **Confidence:** High for installer behavior; deployed credential state and reachability NOT ASSESSED.
- **Evidence:** Fresh default-branch retrieval of `install.sh`, blob `1bef1cbf2864f0f68b90d366309f92d27879db31`, confirms blank administrator password is replaced with `admin`, written to `.env`, and printed to terminal output. The script comment explicitly retains this compatibility fallback.
- **Impact/assets:** Fresh installations using the default have a predictable administrator credential; terminal/automation logs may retain it. Actual deployed use is NOT ASSESSED.
- **Remediation:** Introduce a secure production bootstrap mode requiring a unique password or generating a high-entropy one-time credential; never echo secrets; enforce rotation before public cutover. Preserve existing no-overwrite, volume-preservation and network-isolation safeguards. Any compatibility mode must be explicit and prohibited for public production deployment.
- **Verification:** automated fresh-install tests reject blank/default credentials in production mode; no secret is echoed or logged; first-login/one-time bootstrap behavior is tested; existing update/install/reset protections pass regression tests.
- **Residual risk:** No deployed `.env`, login flow or runtime was inspected. No credential or installation was changed.

Reviewer: automated source revalidation; human reviewer NOT RECORDED. Status remains OPEN.


## Fresh source reassessment — 2026-12-19 20:24 IST

- **CX-SEC-001 remains OPEN.** Direct default-branch retrieval of `install.sh` (blob `1bef1cbf2864f0f68b90d366309f92d27879db31`) confirms the installer still defaults a blank administrator username/password to `admin/admin`, writes the credential to `.env`, and later prints `Admin password: $ADMIN_PASSWORD` at line 119. Password input itself uses `read -s`, but the completion summary discloses the password. The file explicitly retains the initial default compatibility behavior. The installer must require a unique strong initial credential or securely generated one-time bootstrap and remove shared defaults. Preserve refusal to overwrite existing `.env`, restrictive file permissions and Docker-volume safety.
- No installer, application, database or production configuration was changed or executed in this reassessment.


## Connected-account reassessment — 2026-12-19

- **CX-SEC-001 — CRITICAL — OPEN:** Fresh default-branch retrieval of `install.sh` (blob `1bef1cbf2864f0f68b90d366309f92d27879db31`) reconfirmed the explicit initial `admin/admin` fallback. The password is written to `.env` and printed in the installation completion summary. Password entry itself uses `read -s`, so the terminal does not echo typed characters; the disclosure occurs later in the summary. This distinction supersedes any broader wording suggesting the input prompt echoes the password.
- **Required remediation:** remove the shared default; require a strong unique initial secret or one-time bootstrap token; never print the secret; retain `umask 077`, `chmod 600 .env`, refusal to overwrite an existing `.env`, PostgreSQL network isolation and volume-preservation behaviour. Add installer tests for blank, weak and valid credentials and assert captured stdout/stderr never contains the secret.
- **Verification boundary:** Installer source was retrieved only. No installer was executed, no database/volume touched, and no production configuration changed. The actual exposure of any deployed instance and whether the default remains active in a live installation are NOT ASSESSED. Finding remains OPEN; no fix is VERIFIED.

## Fresh default-branch evidence recheck — 2026-12-19

Direct GitHub retrieval reconfirmed `install.sh` blob `1bef1cbf2864f0f68b90d366309f92d27879db31`: blank administrator credentials still fall back to `admin/admin`; both administrator and database credentials are written to `.env`; the installer prints the administrator password in its completion summary. The password prompt itself uses silent input; the disclosure occurs in the completion output.

CX-SEC-001 remains **OPEN**. No installer or production configuration was changed and no installation test was run during this audit. Preserve the existing refusal to overwrite `.env`, mode-`0600` handling, database network isolation and Docker-volume safeguards when remediating.


## Default-branch reassessment — 2026-12-20

Fresh direct retrieval confirms `install.sh` blob `1bef1cbf2864f0f68b90d366309f92d27879db31` still defaults blank administrator username/password input to `admin/admin`, writes the values into `.env`, and retains the comment that this fallback is for bootstrap compatibility. The installer uses silent password input, but the full remainder of the script was not retrieved in this reassessment; terminal disclosure recorded in earlier source review remains OPEN and was not independently rechecked here.

Remove the shared default for new installations and avoid printing credentials. Preserve refusal to overwrite an existing `.env`, restrictive file permissions, PostgreSQL network isolation and persistent-volume safeguards. Verification must include a fresh-install test, generated/mandatory unique credential behavior, no secret in terminal output/logs, and regression checks proving existing data and volumes are untouched. No installer code or deployment was changed.

## Reassessment — 2026-12-20 (default branch)

Fresh direct retrieval of `install.sh` reconfirmed CX-SEC-001: blank administrator credentials fall back to the shared `admin/admin` default and are persisted in `.env`. The installer completion-summary password disclosure remains an existing OPEN finding, but that exact output path was not independently fetched in this reassessment. Preserve existing `.env` non-overwrite, file-permission, database-isolation and Docker-volume safeguards when correcting bootstrap. No application change or test was performed. Finding remains OPEN.

## Fresh default-branch evidence refresh — 2026-12-20

- **CX-SEC-001 — CRITICAL / OPEN; confidence HIGH.** Current `install.sh` blob: `1bef1cbf2864f0f68b90d366309f92d27879db31`. The installer explicitly defaults a blank administrator username/password to `admin` and persists the resulting credentials in mode-0600 `.env`. It also prints the administrator password in the completion summary. The file comments explicitly retain the admin/admin fallback for bootstrap compatibility.
- **Impact/assets:** Initial administrator account and customer feedback/case-management application. Shared credentials may enable takeover if an instance is reachable and the fallback remains unchanged.
- **Remediation:** Remove shared default; require a unique high-entropy bootstrap secret or one-time setup flow; avoid printing secrets; require credential change before enabling remote access. Preserve refusal to overwrite existing `.env`, mode-0600 permissions, database isolation and Docker-volume safeguards.
- **Verification:** blank password cannot create a default account; generated/entered bootstrap secret is unique and not printed/logged; first-login rotation/one-time token tests pass; existing `.env` and volumes remain untouched on re-run.
- **Residual risk:** Live deployment exposure and existing installed account state NOT ASSESSED. No installer, production deployment or credentials were changed.


## Fresh installer evidence recheck — 2026-12-20 06:24 IST

- **CX-SEC-001 — CRITICAL / OPEN / High confidence:** `install.sh` current blob `1bef1cbf2864f0f68b90d366309f92d27879db31` was fetched directly. Blank administrator username/password inputs fall back to admin/admin; both are written to `.env`. The completion output prints ADMIN_PASSWORD. Password input is silent, but the later summary disclosure remains. This creates a shared bootstrap credential and terminal/log exposure risk.
- **Remediation:** require a unique high-entropy bootstrap secret or one-time interactive password with no shared fallback; never print the password; preserve restrictive `.env` permissions, existing-file refusal, database isolation and Docker-volume safety. Forced first-login rotation is an additional control, not a substitute for removing the shared default.
- **Verification:** blank inputs cannot create a known default credential; custom credentials are not echoed to stdout/stderr; generated `.env` remains mode 0600; fresh-install and existing-data preservation tests pass.
- **Verification boundary:** installer source retrieval only. No installation, shell test, container build, credential change or production action was performed. Finding remains OPEN; no finding is VERIFIED.

## Fresh installer verification — 2026-12-20 09:24 IST

- **CX-SEC-001 — CRITICAL / OPEN / High confidence:** Direct retrieval reconfirmed `install.sh` blob `1bef1cbf2864f0f68b90d366309f92d27879db31`. Blank administrator username/password inputs default to `admin/admin` and are persisted in `.env`. Existing source evidence also records that the completion summary prints the administrator password; the exact output lines were not separately re-fetched in this run. **Impact/assets:** initial administrator account and customer feedback/case-management application; shared bootstrap credentials may permit takeover if a deployment is reachable. **Remediation:** remove shared defaults, require a unique high-entropy one-time bootstrap secret or secure setup flow, never print/log secrets, and require credential rotation before remote access. Preserve refusal to overwrite existing `.env`, mode-0600 permissions, PostgreSQL isolation and Docker-volume safeguards. **Verification:** blank inputs cannot create known credentials; stdout/stderr contain no secrets; generated env mode is 0600; fresh-install and rerun/data-volume preservation tests pass. **Residual risk:** live deployment exposure and installed account state **NOT ASSESSED**.
- **Control mapping:** NIST SSDF PW.4/PW.7; CWE-798 (hard-coded credentials), CWE-532 (sensitive information in log output); proportionate OWASP ASVS 5.0 Level 2 target.
- **Run boundary:** installer source retrieval only; no shell execution, installation, credential change, container build or deployment. Finding remains OPEN and is not VERIFIED.

## 2026-12-20 — CX-SEC-001 and CX-SEC-010 recheck

- **CX-SEC-001 — Critical — OPEN — confidence HIGH.** Current install.sh blob 1bef1cbf2864f0f68b90d366309f92d27879db31 was fetched directly. Lines 66-75 retain the blank-input admin/admin fallback; lines 80-90 persist the selected/default credential in mode-0600 .env; lines 118-121 print the administrator username/password to terminal output. Restrictive file permissions and refusal to overwrite an existing .env are positive safeguards, but do not mitigate a shared default or stdout disclosure.
  - **Impact/assets:** Initial administrator access to feedback, showroom and case-management data; installation terminal logs/history may retain the bootstrap password.
  - **Remediation:** Require a unique operator-supplied password or generate a high-entropy one-time credential for production; make legacy compatibility explicitly opt-in and disabled by default; never echo the password; require rotation before remote access. Preserve .env no-overwrite, mode 0600, internal PostgreSQL isolation and Docker-volume safeguards.
  - **Owner/dependencies:** Accountable owner not established; depends on approved bootstrap compatibility decision and installer regression tests.
  - **Acceptance criteria:** blank input cannot create a shared default in production mode; captured stdout/stderr contains no password; one-time setup/rotation tests pass; rerun refuses to overwrite .env and preserves volumes.
  - **Verification evidence:** source retrieval only; installer was not executed and no test was run. Reviewer: automated source revalidation, 2026-12-20; human reviewer NOT RECORDED.
  - **Residual risk:** Deployed .env, active admin password, live reachability and compromise remain NOT ASSESSED.

- **CX-SEC-010 — High — OPEN — confidence HIGH.** Current docker-compose.yml blob bbff2228b81144b59656d3e057c07c62643ae671 still publishes the frontend host port to container port 80 at line 63 without explicit host-interface binding. PostgreSQL and the API are not published in this Compose file and remain on the internal service network.
  - **Remediation:** Verify Mailcow reverse-proxy and host firewall topology, then constrain publication to the approved interface only after staging validation; keep DB/API private.
  - **Acceptance criteria:** Compose render and socket inspection show only approved ingress; direct disallowed LAN/WAN requests fail; Mailcow proxy path works; DB/API remain unreachable externally.
  - **Owner/dependencies:** Deployment/network owner not established; depends on approved proxy topology and staging window.
  - **Verification evidence:** Compose source retrieval only; no host listener, firewall, Mailcow proxy or external probe was run. Reviewer: automated source revalidation, 2026-12-20; human reviewer NOT RECORDED.
  - **Residual risk:** Actual host exposure and deployment overrides remain NOT ASSESSED.

No installer, credential, production host, firewall, proxy, container or persistent volume was changed. Both findings remain OPEN and not VERIFIED.
