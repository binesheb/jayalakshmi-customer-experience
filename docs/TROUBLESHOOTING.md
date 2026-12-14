# Troubleshooting and Recovery Runbook

This runbook is designed to diagnose the Jayalakshmi Silks Customer Experience application without destroying customer feedback or interfering with Mailcow.

## Golden rules

1. Do not run `reset-data.sh` to fix an application problem.
2. Do not run `docker compose down -v`, `docker volume rm`, `docker volume prune` or `docker system prune --volumes` manually. The reviewed `reset-data.sh` is the sole documented destructive reset path and requires explicit confirmation plus a pre-reset backup.
3. Do not delete, rename or recreate `customer_experience_data`.
4. Do not overwrite `.env` with `.env.example` on a live server.
5. Do not stop or reconfigure Mailcow as a first response to an application problem.
6. Never share administrator passwords, customer phone numbers, feedback messages, session cookies or the contents of `.env` in logs or support chats.
7. Capture the error, current commit, service status and relevant logs before changing anything.

## 1. Confirm the correct production directory and user

The production checkout is:

```text
/mnt/storage/appdata/jayalakshmi-customer-experience
```

Become root and change to that exact directory:

```bash
sudo su
cd /mnt/storage/appdata/jayalakshmi-customer-experience
pwd
git status --short
```

If `pwd` is different, stop. A similarly named directory such as `/mnt/storage/jayalakshmi-customer-experience` is not the documented production checkout.

Run deployment scripts as root from the correct checkout. If Git reports `detected dubious ownership` when running as the normal `jspl` account, do not change ownership of the production repository casually. The updater supplies a temporary safe-directory setting when run as root. Use the documented root workflow.

## 2. Standard non-destructive diagnostic snapshot

Run these commands from the production repository:

```bash
pwd
git rev-parse --short HEAD
git status --short
docker compose ps
curl -i --max-time 10 http://127.0.0.1:3004/api/health
curl -i --max-time 15 https://feedback.jayalakshmi.in/api/health
docker compose logs --tail=150 customer-experience
```

Review output for:
- Correct repository path and expected branch.
- Unexpected local Git changes.
- Container state and health.
- HTTP status and response from both health checks.
- Python traceback, SQLite error, failed import, port binding or startup error.

Redact credentials, customer contact details and tokens before sharing logs.

## 3. Dashboard says “Live data unavailable” or keeps retrying

The dashboard loads more than one protected API request. A failure in one request can cause the dashboard to show an offline/live-data error even when the login page itself works.

Test each endpoint independently:

```bash
curl -sS -u jsplitadmin \
  -w '\nHTTP_STATUS:%{http_code}\n' \
  'https://feedback.jayalakshmi.in/api/admin/summary?days=30'

curl -sS -u jsplitadmin \
  -w '\nHTTP_STATUS:%{http_code}\n' \
  'https://feedback.jayalakshmi.in/api/admin/cases'
```

Enter the password at curl's prompt. Replace the username if the authorised production account has changed. Do not put the password directly in the command.

Interpretation:
- Both endpoints return HTTP 200: reload the dashboard and inspect browser developer-console/network errors if the page still appears offline.
- Summary returns 200 but cases returns 500: inspect the application traceback; the cases SQL query or schema compatibility is a likely area to examine.
- HTTP 401: authentication failed or the request used the wrong account. Do not reset the database.
- HTTP 502/504: inspect the Mailcow Nginx upstream and application container health.
- HTTP 404: confirm the hostname, path and reverse-proxy route.

### Known fixed SQL JOIN regression

A previous production incident caused `/api/admin/cases` to return HTTP 500 with:

```text
sqlite3.OperationalError: no such column: s.name
```

The query selected `s.name` but Python's adjacent string literals had left the `LEFT JOIN showrooms s` clause outside the SQL string. The fix was committed to GitHub in commit:

```text
4e56bd462536c22ad65214f5f8fb321df3883e90
```

The corrected query constructs one SQL string containing the feedback table, showroom LEFT JOIN and WHERE clause. The repository's GitHub Actions validation passed for that commit. If the same error reappears, verify the deployed commit and source file before changing the database:

```bash
git log -1 --oneline
grep -n -A8 -B2 'SELECT f.*, COALESCE(s.name' app/main.py
```

Do not add or remove database columns to work around a missing JOIN. The known error was a query-construction bug, not a missing showroom-name column in the production schema.

## 4. Login page loads but admin login fails

First determine whether this is a browser/session issue or a real API authentication failure.

- Confirm the correct admin URL: `https://feedback.jayalakshmi.in/`.
- Use the authorised current production username.
- Try a private browser window and clear only the site's browser cookies if the session is stale.
- Check the authenticated summary endpoint with curl; HTTP 200 means the credentials work at the API.
- Check container logs for authentication or database errors.

Important credential behavior:
- The first system-admin record is seeded only when the database has no admin credential row.
- On a fresh install, the installer seeds `admin` / `admin`.
- After first creation, the database is authoritative. Editing `.env`, rebuilding the image or rerunning the installer does not overwrite the stored credential.
- Production credentials may differ from the fresh-install defaults.

Do not run `reset-data.sh` to regain access. It deletes all customer data. Use the approved administrator account recovery process and take a verified database backup before any direct credential repair.

## 5. API returns HTTP 500

Collect the full traceback:

```bash
docker compose logs --tail=200 customer-experience
```

Then:
1. Identify the failing endpoint and Python function from the traceback.
2. Identify the exact SQL statement or code path.
3. Check the deployed Git commit: `git log -1 --oneline`.
4. Confirm whether the error is a code regression, expected migration, invalid input or infrastructure failure.
5. Prefer a code correction and tested deployment over manual database edits.
6. Preserve the SQLite volume and make a backup before any schema-level intervention.

Never assume that an SQLite error means the database should be recreated.

## 6. Container is stopped, restarting or unhealthy

```bash
docker compose ps
docker compose logs --tail=200 customer-experience
docker inspect jayalakshmi-customer-experience --format '{{json .State.Health}}'
```

Check:
- Startup traceback or dependency import failure.
- Port conflict on host port 3004.
- Missing `.env` or invalid `APP_PORT`.
- Disk space and filesystem read/write errors.
- Docker daemon status.

If the logs show a transient application issue and the configuration is known-good, a project-scoped restart is non-destructive:

```bash
docker compose restart customer-experience
docker compose ps
curl -fsS http://127.0.0.1:3004/api/health
```

Do not restart or stop the Mailcow stack for an application-only failure.

## 7. Updater says “Working tree has local changes”

The updater deliberately refuses to deploy if the checkout has staged or unstaged changes. Before applying code, it creates a consistent SQLite online backup from the running application container in the ignored `backups/` directory. It retains the seven newest pre-update backups; arrange separate off-host backups for disaster recovery.

Inspect both the status and diff:

```bash
git status --short
git diff -- app/main.py
git diff --cached -- app/main.py
```

Decide whether the change is intentional:
- If it is intentional, commit it through the normal development/review workflow or preserve it and resolve the deployment plan.
- If it is unwanted and the canonical version is already committed to GitHub, restore only that file from the current local HEAD:

```bash
git restore --source=HEAD --staged --worktree -- app/main.py
git status --short
```

This discards staged and unstaged edits to that one path. It does not update the file to GitHub by itself; the updater then fast-forwards to the remote commit.

Do not use `git reset --hard` as a general fix. Do not restore an unknown file without inspecting its diff.

## 8. “Dubious ownership” from Git

This may occur when the repository is root-owned but Git is run as the unprivileged `jspl` user.

Recommended production workflow:

```bash
sudo su
cd /mnt/storage/appdata/jayalakshmi-customer-experience
bash update.sh
```

The updater sets Git's `safe.directory` for the exact checkout during its own execution. Avoid broad global safe-directory wildcards and avoid recursively changing ownership unless an administrator has deliberately chosen that ownership model.

## 9. “update.sh: No such file or directory”

You are probably in the wrong directory. Confirm:

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience
pwd
ls -l update.sh
```

Do not run commands from a similarly named directory such as `/mnt/storage/jayalakshmi-customer-experience`.

## 10. HTTP 502/504 or public URL unavailable

Check the app directly before changing the reverse proxy:

```bash
curl -i --max-time 10 http://127.0.0.1:3004/api/health
docker compose ps
docker compose logs --tail=100 customer-experience
```

If the local health check works but the public endpoint fails, the issue may be DNS, TLS, Mailcow Nginx or upstream routing.

Known JSPL proxy details:
- Mailcow Nginx owns host ports 80 and 443.
- Feedback vhost: `/opt/mailcow-dockerized/data/conf/nginx/feedback.conf`.
- Upstream: `http://172.22.1.1:3004`.
- Certificate provisioning uses the existing Mailcow `ADDITIONAL_SAN` and HTTP-01 ACME flow.

Do not start another Nginx/Traefik/Caddy listener on 80/443. Do not overwrite Mailcow certificates. Back up the vhost before a reviewed change and validate/reload using the supported Mailcow procedure.

## 11. SQLite database or data persistence concerns

Database path inside the container:

```text
/data/customer-experience.db
```

The app uses SQLite WAL mode. The database is stored in a Docker-managed persistent volume mounted at `/data`.

Inspect the Compose volume mapping:

```bash
docker compose config
docker volume ls
docker inspect jayalakshmi-customer-experience
```

Before copying a live database, use SQLite's online backup API. Example:

```bash
docker exec jayalakshmi-customer-experience python -c 'import sqlite3; src=sqlite3.connect("/data/customer-experience.db"); dst=sqlite3.connect("/data/customer-experience-backup.db"); src.backup(dst); dst.close(); src.close(); print("SQLite backup created")'
docker cp jayalakshmi-customer-experience:/data/customer-experience-backup.db ./customer-experience-backup.db
chmod 600 ./customer-experience-backup.db
```

Copy the backup to approved off-host storage and verify it. It contains customer contact information and must be access-controlled.

Never copy only the live main database file while WAL writes are active and assume it is a consistent backup. Never remove the volume to solve a database error.

## 12. Smoke-test script changes data

`scripts/smoke-test.sh` is not read-only. It:
- uploads a test logo,
- creates a test notification,
- records an analytics page-view event,
- checks the notification feed.

Run it only against a disposable test deployment or when the generated test records are acceptable. Use the non-mutating health and authenticated API checks for production verification.

## 13. Destructive commands — prohibited for routine repair

Do not run these as routine troubleshooting:

```bash
docker compose down -v
docker volume rm ...
docker volume prune
docker system prune --volumes
bash reset-data.sh
```

They can delete the only copy of feedback, case history, analytics, administrator credentials, department users, showroom configuration and branding.

If a full reset is genuinely required, obtain explicit business approval and use the reviewed script from the production repository. It creates a protected SQLite online backup under `backups/`, requires two confirmations, validates the `/data` volume labels and deletes only that volume. The backup contains personal data and must be access-controlled. The reset is still irreversible from the running application; restoring the backup requires a separate controlled recovery procedure.

## 14. Escalation information to collect

When escalating an unresolved problem, provide:
- Exact timestamp and affected URL/API path.
- HTTP status code.
- `git log -1 --oneline` output.
- `docker compose ps` output.
- Relevant application logs with secrets and customer details redacted.
- Whether local and public health endpoints both work.
- Whether the failure affects admin login, dashboard summary, case list, department portal or customer submission.

Never provide passwords, `.env` contents, cookies, access tokens or unredacted customer feedback/phone numbers.
