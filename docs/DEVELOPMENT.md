# Developer guide

This document is the starting point for future feature work. Keep it aligned with the code, tests, deployment scripts and user-facing documentation.

## Repository map

```text
.
├── app/
│   └── main.py                 # FastAPI routes, models, SQL and business logic
├── frontend/
│   ├── index.html              # Customer feedback page
│   ├── app.js                  # Customer feedback interactions
│   ├── config.js               # Brand/showroom/contact configuration
│   ├── admin.html              # Administrator dashboard shell
│   ├── casemgmt.html           # Department portal shell
│   └── styles.css              # Shared styles
├── nginx/
│   └── default.conf            # Container reverse-proxy configuration
├── scripts/
│   └── smoke-test.sh           # End-to-end API smoke test (writes test data)
├── docs/                       # Architecture, installation, operations and contracts
├── .github/workflows/
│   └── build.yml               # PostgreSQL integration and Docker build workflow
├── docker-compose.yml          # Runtime services, networks and persistent volumes
├── Dockerfile                  # API image build
├── install.sh                  # Fresh installation only
├── update.sh                   # Backup-first, fast-forward production updater
└── reset-data.sh               # Deliberately disabled destructive reset entry point
```

## Development prerequisites

- Git.
- Python 3.12.
- Docker Engine and Docker Compose v2.
- A PostgreSQL 17 instance for API integration work.
- `curl` and Bash for the smoke test and deployment scripts.

Use a disposable development database. Never point test scripts at the production database: the smoke test uploads branding, creates notifications, inserts events and feedback, and changes case status.

## Local setup

1. Clone the repository and create a feature branch from `main`.
2. Create a local `.env` based on `.env.example`.
3. Replace every example secret with a unique development-only value.
4. Start PostgreSQL and the application using Compose.
5. Run the smoke test only against the disposable local deployment.

Example:

```bash
git clone https://github.com/binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
git switch -c feature/short-description

cp .env.example .env
# Edit .env. Never commit it.
chmod 600 .env

docker compose config --quiet
docker compose up -d --build
docker compose ps

BASE_URL=http://127.0.0.1:3004 \
ADMIN_USERNAME=admin \
ADMIN_PASSWORD='replace-with-your-local-secret' \
bash scripts/smoke-test.sh
```

The example assumes the local `.env` and smoke-test credentials match. Use a separate local database/volume namespace if multiple worktrees or environments run on the same Docker host.

## Validation before a pull request

Run the checks relevant to the change:

```bash
# Python syntax
python3 -m py_compile app/main.py

# Deployment shell syntax
bash -n install.sh update.sh reset-data.sh scripts/smoke-test.sh

# Compose interpolation and schema
docker compose config --quiet

# PostgreSQL-backed API smoke test (mutates the target database)
BASE_URL=http://127.0.0.1:3004 \
ADMIN_USERNAME=admin \
ADMIN_PASSWORD='your-local-test-password' \
bash scripts/smoke-test.sh

# Review all changes
git status --short
git diff --check
git diff
```

GitHub Actions runs the PostgreSQL-backed API smoke test and builds the Docker image. A green workflow is necessary but does not replace an installation test or a PostgreSQL restore drill.

## Feature development workflow

1. Read `docs/ARCHITECTURE.md`, `docs/DATABASE.md`, the relevant UI and API code, and the current roadmaps.
2. Identify the user-facing behaviour and acceptance criteria before editing.
3. Keep API contracts and UI behaviour in sync.
4. Add or update regression tests for success, invalid input, unauthorised access and relevant edge cases.
5. For schema changes, consider existing production data, migration ordering, indexes, rollback behaviour and backup/restore compatibility.
6. Update relevant documentation in the same pull request.
7. Run local validation, open a pull request to `main`, and inspect CI results.
8. Do not merge if CI fails, a migration is destructive without approval, or the docs claim behaviour not verified by code.

## API conventions

- Define request payloads with Pydantic models.
- Validate and constrain user-controlled values at the API boundary.
- Use parameterised SQL through the database wrapper in `app/main.py`.
- Keep administrative routes behind the `admin` dependency.
- Keep department portal permissions scoped to the authenticated department actor.
- Return clear HTTP errors; do not leak SQL, stack traces, secrets or internal configuration to clients.
- Add tests for authentication and authorisation boundaries whenever a route is added or changed.

## Database change conventions

- PostgreSQL is the only supported runtime database in this release.
- The schema is currently initialised by `init_db()` in `app/main.py`.
- Document schema changes in `docs/DATABASE.md` and update the implementation roadmap.
- Prefer additive, backward-compatible changes. For a non-additive change, provide a reviewed migration and rollback/restore plan before deployment.
- Do not introduce SQLite-specific SQL or assume SQLite semantics.
- Preserve `TIMESTAMPTZ` for timestamps and use the configured reporting timezone for business-day aggregation.
- Never use production data in automated tests.

## Frontend conventions

- Keep customer, administrator and department experiences separate by responsibility.
- Preserve canonical showroom short codes and legacy URL aliases unless an explicit migration is planned.
- Keep public destinations and brand-specific values in `frontend/config.js`, not duplicated across multiple files.
- Ensure the customer can submit feedback without selecting a star rating.
- Test responsive layouts, keyboard interaction, empty states, loading states and API failures.
- Do not place secrets or privileged API credentials in browser JavaScript.

## Documentation ownership

| Document | Update when |
|---|---|
| `README.md` | Main features, quick start, operator commands or repository entry point changes |
| `docs/ARCHITECTURE.md` | Services, trust boundaries, data flow or deployment topology changes |
| `docs/DATABASE.md` | Tables, columns, indexes, constraints or persistence changes |
| `docs/INSTALLATION.md` | Fresh-install requirements or installer behaviour changes |
| `docs/production-deployment.md` | Production host, proxy, port or rollout process changes |
| `docs/TROUBLESHOOTING.md` | New operational failure modes or recovery steps are introduced |
| `docs/analytics-events.md` | Event names, meanings or dashboard calculations change |
| `SECURITY-REMEDIATION-ROADMAP.md` | A security finding is added, verified, mitigated or accepted |
| `docs/IMPLEMENTATION-ROADMAP.md` | Scope, workstream status or acceptance criteria change |
| `CHANGELOG.md` | A user-visible or operationally significant change is merged |

## Release and deployment rules

- `main` is the canonical installation and update branch.
- `install.sh` is for a fresh installation; it refuses to overwrite an existing `.env`.
- `update.sh` is for an existing deployment and requires a clean worktree.
- Do not use `install.sh` as an update mechanism.
- Do not run `docker compose down -v`, `docker volume prune`, `reset-data.sh`, or global Docker cleanup on a shared host.
- Keep `.env` mode 0600 and outside version control.
- Backups must be encrypted and copied off-host under an approved retention policy.
- Verify health and key user journeys after deployment. Record the deployed commit.

## Definition of done

A change is ready to merge only when:
- Acceptance criteria are met and reviewed.
- Automated checks pass.
- Relevant manual regression checks are recorded.
- Security and data impact have been considered.
- Documentation and examples are updated.
- No secrets, real customer data, local databases or generated backups are committed.
- Roadmap statuses accurately distinguish implemented, tested, deployed and pending work.
