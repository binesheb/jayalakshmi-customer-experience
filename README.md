# Jayalakshmi Silks — Customer Experience Portal

A self-hosted, multi-showroom customer feedback portal with persistent feedback records, event analytics, a system-administrator dashboard and a role-scoped department case portal.

## Production status and important links

- Production URL: https://feedback.jayalakshmi.in
- System administrator dashboard: https://feedback.jayalakshmi.in/
- Department case portal: https://feedback.jayalakshmi.in/userlogin
- Customer portal: `/{showroom-slug}` (for example `/pvm`)
- Production host: `jsplserver` (Ubuntu 26.04.1 LTS)
- Repository deployment path: `/mnt/storage/appdata/jayalakshmi-customer-experience`
- Docker Compose service: `customer-experience`
- Container name: `jayalakshmi-customer-experience`
- Host upstream port: `3004`; container port: `8000`
- Health endpoint: `/api/health`
- Persistent database: SQLite at `/data/customer-experience.db` inside the container, on the Compose-managed `customer_experience_data` volume.

**Administrator security:** fresh installations generate a unique random initial password and display it once. The application and Compose configuration reject missing or legacy default bootstrap passwords. Existing database credentials are preserved during upgrades. See the installation guide for first-login and reset procedures.

**Production rule:** never run `docker compose down -v`, `reset-data.sh`, or manually remove the database volume as part of an update or troubleshooting. These actions destroy customer feedback and operational records.

## Documentation

- [Installation and deployment guide](docs/INSTALLATION.md)
- [Troubleshooting and recovery guide](docs/TROUBLESHOOTING.md)

The guides cover fresh Ubuntu installation, first login, production deployment, safe updates, backups, health checks, common failures, and recovery without deleting customer data.

## Features

- Customer feedback pages for configured showrooms, designed for mobile use.
- 1–5 star rating capture and customer feedback submission.
- 1–3 star ratings route customers to WhatsApp Customer Care; 4–5 star ratings leave the Google review option available.
- WhatsApp Customer Care remains accessible to every visitor.
- Customer feedback records with reference numbers, optional name, contact phone and message.
- SQLite persistence on a Docker named volume.
- System administrator dashboard protected by HTTP Basic authentication.
- Separate department case portal at `/userlogin`, with individual accounts and role-based case access.
- Case workflow: pending → assigned → in progress → resolved.
- Showroom, campaign and QR attribution in event records.
- Showroom management, branding uploads, notifications and operational analytics.
- Health endpoint and repeatable Ubuntu/Docker installation and update scripts.

## Showrooms and customer URLs

The application seeds these six showroom identities into a new database:

| Code | Showroom | Customer URL |
|---|---|---|
| PVM | Palarivattom | `/pvm` |
| COK | Jayalakshmi Silks MG Road Kochi | `/cok` |
| CALICUT | Calicut | `/calicut` |
| THRISSUR | Thrissur | `/thrissur` |
| MANGALORE | Mangalore | `/mangalore` |
| TRIVANDRUM | Trivandrum | `/trivandrum` |

The legacy `/palarivattom` route remains compatible with the PVM identity. Administrators can add and manage showroom names, codes, active status and response promises in the dashboard under **Showroom management**. A showroom code is normalised into a lowercase URL slug. Only active, configured showroom records are served; unknown slugs return 404.

Showroom records, aliases, feedback and analytics are stored in SQLite. Normal application updates preserve these records. The startup migration keeps the legacy Palarivattom identity compatible and removes the mistakenly seeded `MG-ROAD` / `mg-road` Ernakulam directory entry while retaining historical feedback and analytics rows.

## Installation and first login

For a fresh Ubuntu server, follow [docs/INSTALLATION.md](docs/INSTALLATION.md). The short version is:

```bash
sudo apt-get update
sudo apt-get install -y git
git clone https://github.com/binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
sudo bash install.sh
```

The installer prompts for the host port, installs Docker and the Compose plugin if needed, writes a protected `.env`, builds the container and waits for `/api/health`.

### Initial administrator credentials

On a genuinely new database only, the initial account is seeded from `ADMIN_USERNAME` and `ADMIN_PASSWORD` in `.env`; the installer currently sets `admin` / `admin`. Change the password immediately after the first login using **Administrator account** in the dashboard. The password is stored as a PBKDF2 hash in SQLite.

**Existing installations:** credentials are stored in the database and are not reset by editing `.env`, rebuilding the image or rerunning the installer. The production account has already been configured independently; do not assume the fresh-install credentials apply to an existing deployment. Use the dashboard's account controls or the documented recovery procedure if credentials need to be changed.

## Production deployment on jsplserver

The production service runs in Docker Compose on `jsplserver`.

- Public URL: `https://feedback.jayalakshmi.in`
- TLS/reverse proxy: Mailcow Nginx on host ports 80/443
- Mailcow virtual host: `/opt/mailcow-dockerized/data/conf/nginx/feedback.conf`
- Reverse-proxy upstream: `http://172.22.1.1:3004`
- Docker mapping: host port 3004 to container port 8000
- Public base URL: `PUBLIC_BASE_URL=https://feedback.jayalakshmi.in`
- Database path in container: `/data/customer-experience.db`

Mailcow Nginx owns host ports 80 and 443. **Do not install a second reverse proxy on those ports, change Mailcow's port bindings, overwrite certificate/key files, or remove the feedback hostname from Mailcow's `ADDITIONAL_SAN` configuration.** The feedback hostname uses the existing Mailcow HTTP-01 ACME certificate flow; it is an individual hostname certificate, not a wildcard certificate.

Keep port 3004 private to the host/network where possible. Public users should access the application through HTTPS without specifying a port.

## Safe application updates

From the production checkout:

```bash
sudo su
cd /mnt/storage/appdata/jayalakshmi-customer-experience
git status --short
bash update.sh
```

The working tree must be clean before the updater runs. If `git status --short` lists changes, stop and inspect them before proceeding. Do not blindly discard changes. If a change is confirmed to be an unwanted local edit and the canonical correction is already committed to GitHub, restore only the named file, then recheck status. For example, when intentionally discarding both staged and unstaged edits to `app/main.py`:

```bash
git restore --source=HEAD --staged --worktree -- app/main.py
git status --short
```

The updater:
1. Verifies it is running as root in the expected Git checkout and on `main`.
2. Requires `.env`, Docker Compose and a clean working tree.
3. Fetches `origin/main` and permits only a fast-forward update.
4. Validates the Compose configuration.
5. Builds the `customer-experience` image.
6. Recreates only the `customer-experience` service.
7. Waits for the local health endpoint.
8. Reports the deployed commit and Compose status.

It preserves `.env` and the Docker database volume. It does not run `docker compose down`, `docker compose down -v`, force-reset Git history, or delete application data. If the working tree is dirty or the remote cannot be fast-forwarded, it stops before changing files or containers.

## Health checks and routine operations

Run these from the repository directory:

```bash
# Container state
docker compose ps

# Health check through the local host port
curl -fsS http://127.0.0.1:3004/api/health

# Health check through the public HTTPS endpoint
curl -fsS https://feedback.jayalakshmi.in/api/health

# Recent application logs
docker compose logs --tail=120 customer-experience

# Follow application logs
docker compose logs -f --tail=100 customer-experience

# Authenticated cases API (prompts for password; do not put password in shell history)
curl -sS -u jsplitadmin \
  -w '\nHTTP_STATUS:%{http_code}\n' \
  'https://feedback.jayalakshmi.in/api/admin/cases'
```

The final authenticated example uses the current production administrator username as an example. Substitute the actual authorised username if it changes. Enter the password only at curl's prompt; never paste credentials into tickets, chat or command history.

Expected results:
- `/api/health`: JSON indicating healthy status and HTTP 200.
- Authenticated `/api/admin/cases`: HTTP 200 and a JSON `cases` array.
- `docker compose ps`: the application service should be running and healthy.

## Database persistence and backups

The SQLite database and branding assets live under `/data` in the persistent Compose volume. Container image rebuilds and normal `docker compose up -d` updates do not remove that volume.

Before application upgrades, schema migrations or host maintenance:
1. Identify the actual Compose volume with `docker volume ls` and `docker compose config`; Compose may prefix the declared volume name with the project name.
2. Take a consistent SQLite backup using SQLite's online backup API or stop the application cleanly before copying the database and its WAL state.
3. Copy the backup off the server and restrict access because feedback records contain customer contact information.
4. Periodically perform a restore test in a separate test environment.

Do not assume that a plain copy of the live `customer-experience.db` file is a complete backup while SQLite is actively writing in WAL mode. See the installation guide for a safe backup example.

## Destructive reset — avoid in production

`reset-data.sh` is a destructive development/administrative utility. It executes `docker compose down -v`, deletes the Compose-managed application volume and permanently removes customer feedback, case history, analytics, showroom configuration, administrator credentials and department accounts. It reseeds the initial `admin` / `admin` account.

**Do not use `reset-data.sh` to fix login, dashboard, database, deployment or API errors.** Use the non-destructive steps in [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Configuration

The `.env.example` file documents the supported deployment variables:

| Variable | Purpose |
|---|---|
| `APP_PORT` | Host port mapped to container port 8000; required by Compose |
| `PUBLIC_BASE_URL` | Canonical public URL used in generated customer links |
| `ADMIN_USERNAME` | Initial system administrator username for an empty database |
| `ADMIN_PASSWORD` | Initial system administrator password for an empty database |
| `APP_TIMEZONE` | Reporting/display timezone setting; timestamps are stored in UTC |

Protect `.env` with mode `600`. Do not commit it or share its contents. Changing administrator values in `.env` does not overwrite credentials already stored in SQLite.

Business-facing WhatsApp and Google review destinations are configured in `frontend/config.js`. Verify each Google Business Profile destination and the Customer Care WhatsApp number before public launch.

## Company branding and notifications

The system administrator can upload the company logo and favicon from **Settings**. Supported logo formats are PNG, JPG and WebP; favicon formats are PNG or ICO. Each upload is limited to 5 MB. Branding files are stored in `/data/branding` on the persistent volume and survive ordinary container rebuilds.

Toast alerts and notification history are controlled in **Settings → Notification settings**. Events include customer page views, rating selections, Google review clicks, WhatsApp support clicks, feedback submissions, low ratings, case assignment, case status changes, case resolution, department responses and escalation conditions. The dashboard polls for notifications while the administrator session is open. The 15-minute unassigned and 24-hour open-case escalation checks run when the notification feed is polled; they are not independent background jobs. Use **Send test notification** to verify the notification pipeline.

## Department case management

Open `/userlogin` for the separate department login and case workspace. Department accounts are separate from the system administrator account.

Roles:
- **Department Admin:** can view all cases in their department, assign cases to active users in that department, update status and internal notes.
- **Department User:** can view and update only cases assigned to their own username.
- **System Admin:** uses the main dashboard and protected `/api/admin/casemgmt/*` endpoints to create departments and department accounts.

The first startup creates a **Customer Care** department and assigns existing unassigned feedback cases to it. No shared department login is created. A System Admin must create departments and named staff accounts in **Department access management**. Department-user passwords must be at least 12 characters. There is no public registration or self-signup. Case portal sessions expire after eight hours; account changes and password resets revoke existing sessions.

## API overview

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/health` | Public | Health check |
| POST | `/api/events` | Public | Record supported analytics event |
| POST | `/api/feedback` | Public | Submit customer feedback |
| GET | `/api/admin/summary` | System Admin | Analytics and operational summary |
| GET | `/api/admin/cases` | System Admin | List feedback cases |
| PATCH | `/api/admin/cases/{reference}` | System Admin | Update case status/assignment |
| POST | `/api/casemgmt/login` | Public login | Create department session |
| GET | `/api/casemgmt/cases` | Department account | List cases within role scope |
| PATCH | `/api/casemgmt/cases/{reference}` | Department account + CSRF | Update an authorised case |
| POST | `/api/admin/casemgmt/departments` | System Admin | Create department |
| POST | `/api/admin/casemgmt/users` | System Admin | Create department account |

Tracked event names include `page_view`, `rating_selected`, `google_review_click`, `whatsapp_support_click` and `feedback_submitted`.

## Analytics interpretation

- A page visit is not automatically a QR scan. QR attribution is recorded only when a QR-specific URL parameter is supplied.
- A WhatsApp click is not proof that a complaint was submitted.
- A Google review-link click is not proof that a review was published.
- 1–3 star ratings route the customer to Customer Care on WhatsApp; 4–5 star ratings leave the Google review option available.
- Submitted complaints are stored separately as cases and can be assigned and resolved.

Example QR URL:

```text
https://feedback.jayalakshmi.in/pvm?source=qr&campaign=counter-card&qr=pvm-counter-01
```

Use a unique `qr` token for each physical placement.

## Privacy and security

Customer name is optional; phone and feedback message are required. Do not collect unnecessary sensitive information. Restrict dashboard access to authorised staff, protect the `.env` file and backups, establish a retention policy, and use HTTPS. Customer records contain personal contact information and must be handled accordingly.

The current release does not include all enterprise hardening controls. Before expanding usage, plan rate limiting and spam controls, off-host encrypted backups and tested restores, retention/deletion tooling, and appropriate network restrictions for administrator access. Confirm that Customer Care can meet the published response promise.

## Smoke tests

The repository includes `scripts/smoke-test.sh`. **It is not a read-only production check:** it uploads a test logo, creates test notifications and records a page-view event. Run it only against a disposable test deployment or after explicitly accepting those test records in the target environment.

Example against a test instance:

```bash
BASE_URL=http://127.0.0.1:3004 \
ADMIN_USERNAME=admin \
ADMIN_PASSWORD='your-test-password' \
bash scripts/smoke-test.sh
```

For non-mutating production checks, use the health, authenticated summary/cases and log commands in [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ADMIN_PASSWORD='local-dev-password' DATABASE_PATH=./data/dev.db uvicorn app.main:app --reload --port 8000
```

Use a separate development database. Never point local development or automated tests at the production volume.
