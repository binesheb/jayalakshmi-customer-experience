# Troubleshooting and Recovery — PostgreSQL release

This runbook diagnoses the PostgreSQL-based Customer Experience service without deleting customer records or interfering with Mailcow.

## Safety rules

1. Do not run `docker compose down -v`, `docker volume prune`, `docker system prune --volumes` or manually remove named volumes.
2. Do not run `reset-data.sh`; destructive reset is deliberately disabled in this release.
3. Do not overwrite a production `.env` with `.env.example`.
4. Do not stop or reconfigure Mailcow to troubleshoot this application.
5. Redact credentials, customer names, phone numbers, feedback, cookies and tokens before sharing logs.
6. Preserve PostgreSQL and branding volumes during all routine troubleshooting.

## 1. Confirm repository and deployment

```bash
sudo su
cd /mnt/storage/appdata/jayalakshmi-customer-experience
pwd
git branch --show-current
git log -1 --oneline
git status --short
docker compose ps
```

The release branch is `postgresql-fresh-install`. The checkout should be clean before running `update.sh`.

## 2. Health and logs

Use the port selected during installation:

```bash
curl -fsS http://127.0.0.1:<APP_PORT>/api/health
curl -fsS https://feedback.jayalakshmi.in/api/health
docker compose logs --tail=150 db
docker compose logs --tail=150 customer-experience
```

Interpretation:
- Local and public health return HTTP 200: application and reverse-proxy path are responding.
- Local works but public fails: inspect Mailcow Nginx, DNS, TLS and upstream routing.
- PostgreSQL unhealthy: inspect DB logs, free disk space, volume mount and credentials in the protected local `.env`.
- App unhealthy while PostgreSQL is healthy: inspect Python traceback and DATABASE_URL configuration.

## 3. Dashboard or cases API failure

```bash
curl -sS -u <ADMIN_USERNAME> -w '\nHTTP_STATUS:%{http_code}\n' \
  'https://feedback.jayalakshmi.in/api/admin/summary?days=30'
curl -sS -u <ADMIN_USERNAME> -w '\nHTTP_STATUS:%{http_code}\n' \
  'https://feedback.jayalakshmi.in/api/admin/cases'
```

Enter the password at curl's prompt; do not put it directly into shell history.

- HTTP 200: API request succeeded.
- HTTP 401: verify authorised credentials; do not reset the database.
- HTTP 500: inspect app traceback and identify failing SQL before any database action.
- HTTP 502/504: check app health and Mailcow upstream configuration.

## 4. PostgreSQL diagnostics

```bash
docker compose ps
docker compose exec db pg_isready -U jcx_app -d jayalakshmi_customer_experience
docker compose exec db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "select version(), now();"'
```

Do not publish port 5432. PostgreSQL is reachable only from the dedicated Compose network.

## 5. Application container unhealthy

```bash
docker compose logs --tail=200 customer-experience
docker compose logs --tail=200 db
docker compose restart customer-experience
docker compose ps
```

Check for:
- Missing or invalid `.env` variables.
- PostgreSQL readiness or authentication failures.
- Disk space or volume permission problems.
- Port conflict on the selected host port.
- Python import or SQL exceptions.

Do not restart Mailcow for an application-only issue.

## 6. Port conflict

Read the selected port from the protected `.env` without printing secrets:

```bash
grep '^APP_PORT=' .env
ss -lntp
```

Change only APP_PORT after confirming the replacement port is available, then apply the reviewed Compose change during a maintenance window. Check the Mailcow upstream target if the port changes.

## 7. Safe updater

`update.sh`:
- Requires a clean worktree and the expected branch.
- Requires both Compose services.
- Creates a PostgreSQL logical backup using `pg_dump` before changing application code.
- Stops if PostgreSQL is not running or the backup is empty.
- Fast-forwards only, builds the app image and updates only the application service.
- Waits for the health endpoint and retains the newest seven local pre-update dumps.

Run:

```bash
sudo bash update.sh
```

Keep separate encrypted off-host backups; local backups do not protect against host or disk failure.

## 8. Manual PostgreSQL backup

```bash
mkdir -p backups
chmod 700 backups
docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "backups/manual-$(date +%Y%m%d-%H%M%S).sql"
chmod 600 backups/*.sql
```

Verify the dump is non-empty and move it to approved encrypted off-host storage. Test restores periodically in an isolated database. Dumps contain customer personal information.

## 9. Git working tree is dirty

```bash
git status --short
git diff
git diff --cached
```

Inspect every change. Preserve intentional work. Do not use `git reset --hard` or discard files blindly.

## 10. Reverse proxy

Mailcow Nginx owns host ports 80 and 443. The feedback vhost is maintained in the Mailcow configuration and forwards to the selected application host port (historically 3004). If the local app health endpoint works but public HTTPS fails, inspect the existing Mailcow vhost, certificate and upstream. Do not install another reverse proxy or overwrite Mailcow certificate files.

## 11. Data reset and SQLite boundary

This release starts with a new PostgreSQL database and does not import the former SQLite database. `reset-data.sh` is intentionally disabled; it performs no operation and exits with an explanatory error. Do not remove PostgreSQL or branding volumes. Any future destructive reset requires written approval, a verified PostgreSQL backup and a separately reviewed recovery procedure.

## 12. Smoke tests

`scripts/smoke-test.sh` mutates test data: uploads a logo, creates notifications, records an event, submits feedback and changes a case status. Run it only against a disposable test deployment or where generated records are acceptable.

## 13. Escalation bundle

Provide the timestamp, affected endpoint, HTTP status, branch and commit, `docker compose ps`, relevant redacted logs, and whether local/public health both work. Never provide `.env`, passwords, cookies, tokens, database dumps or unredacted customer data.
