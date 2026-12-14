# Jayalakshmi Silks — Customer Experience Portal

A self-hosted, multi-showroom customer feedback portal with persistent feedback records, event analytics and a protected case-management dashboard.

## Included

- Mobile-friendly customer page for all six showroom slugs.
- 1–5 star rating capture.
- Ratings below 4 stars (1–3) immediately open WhatsApp Customer Care with the showroom and selected rating pre-filled. Ratings of 4–5 remain eligible to continue to the Google review link.
- WhatsApp support remains available to every visitor through the Contact Customer Care link.
- Customer feedback submission with optional name and mandatory contact phone number.
- SQLite persistence on a Docker named volume.
- System admin dashboard protected by HTTP Basic authentication.
- Separate department case portal at `/casemgmt` with individual accounts and role-based case access.
- Case workflow: pending → assigned → in progress → resolved.
- Showroom, campaign and QR attribution in event records.
- Health endpoint and repeatable Ubuntu/Docker installer.

## Showroom routes

| Slug | Showroom |
|---|---|
| `palarivattom` | Palarivattom |
| `calicut` | Calicut |
| `thrissur` | Thrissur |
| `mangalore` | Mangalore |
| `trivandrum` | Trivandrum |

Customer route: `/palarivattom` (and corresponding route for each slug). Dashboard: `/`.

## Showroom administration

Sign in to the admin dashboard at `http://cloud.jayalakshmi.in/`. Under **Showroom management**, enter a showroom name, a unique short code, and (optionally) its customer-care response promise. The code is normalised to uppercase and becomes the lowercase customer URL path. For example:

- Palarivattom / `PVM` → `http://cloud.jayalakshmi.in/pvm`
- Kochi / `COK` → `http://cloud.jayalakshmi.in/cok`

The dashboard lists every showroom with its customer URL and a QR-code link. Showroom records are stored in the existing SQLite database volume, so application updates do not remove them. Duplicate codes are rejected. Existing Palarivattom records are migrated to the PVM key during application startup; the old `/palarivattom` URL remains compatible.

## Install on Ubuntu

This repository is private. First make sure the server has authenticated GitHub access to `binesheb/jayalakshmi-customer-experience` (for example, deploy key or an approved Git credential helper). Do not put a personal access token in the clone URL, shell history, repository, or `.env`.

Then run from a server shell:

```bash
git clone git@github.com:binesheb/jayalakshmi-customer-experience.git
cd jayalakshmi-customer-experience
sudo INSTALL_DIR="$PWD" bash install.sh
```

The installer:
1. Installs Docker Engine and the Compose plugin if missing.
2. Clones or fast-forward updates the repository in `/opt/jayalakshmi-customer-experience` (override with `INSTALL_DIR`).
3. Creates a protected `.env` file with a unique randomly generated admin password and preserves any existing valid credentials.
4. Builds and starts the service.
5. Waits for the health endpoint and prints deployment URLs and first-install credentials.

If cloning is done manually into the intended directory, run:

```bash
sudo INSTALL_DIR="$PWD" bash install.sh
```

The default host port is 3004. The application listens inside the container on port 8000.

## Admin access

- Dashboard: `http://SERVER-IP:3004/`
- First-install username: `admin`
- First-install password: generated during installation and printed after a successful health check

The installer prints the generated credentials after a successful first install. They are stored in `.env` with file mode 600. Existing valid credentials are preserved. If `.env` is missing from an existing checkout, run the installer against that exact directory: `sudo INSTALL_DIR="$PWD" bash install.sh`.

**Security warning:** The installer generates a strong random bootstrap password. Store it securely and restrict dashboard access. Do not expose the dashboard over plain public HTTP. Do not expose the dashboard over plain public HTTP. Put it behind HTTPS and restrict administrative access at the reverse proxy/firewall. HTTP Basic credentials are only protected in transit by TLS.

Change the password by editing `.env` and recreating the service:

```bash
sudo docker compose up -d --force-recreate
```

## Update safely

The updater is designed for the server deployment at `/mnt/storage/appdata/jayalakshmi-customer-experience`. From the repository directory, run:

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience
sudo bash update.sh
```

For an installation in a different directory, pass its actual path:

```bash
sudo INSTALL_DIR="$PWD" bash update.sh
```

The updater checks the Git branch and working tree, fetches the latest `main`, and only accepts a fast-forward update. It validates the Compose configuration, builds the application, restarts only the `customer-experience` service, and waits for `/api/health` to respond. It preserves `.env` and the Docker database volume. It does not run `docker compose down`, `docker compose down -v`, reset Git history, or delete application data. If local tracked changes exist or the update cannot be fast-forwarded, it stops and asks for manual review.

If the health check fails, the script prints the service status and recent logs. Review those logs before attempting another update.

## Useful commands

```bash
sudo docker compose ps
sudo docker compose logs -f --tail=100
sudo docker compose down                 # keeps named database volume
sudo docker compose down -v              # DESTRUCTIVE: deletes database volume
```

Persistent database file is stored in the Docker volume `customer_experience_data`. Back it up before upgrades or migrations. Never use `down -v` unless intentionally deleting all stored feedback and analytics.

## Configuration

Copy `.env.example` to `.env` only if configuring manually. Set a unique strong `ADMIN_PASSWORD` before production deployment. Variables:

- `APP_PORT`: host port (default 3004)
- `ADMIN_USERNAME`, `ADMIN_PASSWORD`: dashboard credentials
- `APP_TIMEZONE`: reserved for reporting display; timestamps are stored in UTC

Business-facing settings are in `frontend/config.js`. Verify the Google review URL against the official Palarivattom Business Profile before launch. WhatsApp customer-care number is configured as `919745064646`.


## Department case management

Open `/casemgmt` for the separate department login and case workspace. It uses separate department accounts; the existing system-admin dashboard login remains unchanged.

Roles:
- **Department Admin:** can view all cases in their department, assign cases to active users in that department, update status and internal notes.
- **Department User:** can view and update only cases assigned to their own username.
- **System Admin:** uses the existing dashboard's HTTP Basic account and the protected `/api/admin/casemgmt/*` endpoints to create departments and department accounts.

The first startup creates a **Customer Care** department and places existing unassigned feedback cases into it. No default department login or shared password is created. The system admin must provision named accounts.

Create a department (system-admin HTTP Basic authentication):
```bash
curl -u 'ADMIN_USERNAME:ADMIN_PASSWORD' -H 'Content-Type: application/json' \
  -d '{"name":"Customer Care"}' http://127.0.0.1:3004/api/admin/casemgmt/departments
```

List departments and note the returned `department_id`:
```bash
curl -u 'ADMIN_USERNAME:ADMIN_PASSWORD' http://127.0.0.1:3004/api/admin/casemgmt/departments
```

Create a department admin or user (use a unique username and a strong password of at least 12 characters):
```bash
curl -u 'ADMIN_USERNAME:ADMIN_PASSWORD' -H 'Content-Type: application/json' \
  -d '{"username":"care.admin","display_name":"Customer Care Admin","password":"REPLACE_WITH_STRONG_PASSWORD","role":"department_admin","department_id":1}' \
  http://127.0.0.1:3004/api/admin/casemgmt/users
```

For a regular department user, set `"role":"department_user"`. Passwords are stored as PBKDF2-HMAC-SHA256 hashes. Department portal sessions are random, server-side records with an eight-hour expiry; cookies are HttpOnly/SameSite=Strict and Secure by default. The portal expects HTTPS in production. For temporary local HTTP testing only, set `CASEMGMT_COOKIE_SECURE=false` in the service environment, then restore it to `true` before public deployment. Never expose the login over plain public HTTP.

Case updates are scoped and checked on the server, not just hidden in the interface. Existing system-admin APIs remain separate and are not replaced by department credentials.

## API

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/health` | Public | Health check |
| POST | `/api/events` | Public | Record supported analytics event |
| POST | `/api/feedback` | Public | Submit a customer feedback case |
| GET | `/api/admin/summary` | Admin | Event/rating/case summary |
| GET | `/api/admin/cases` | Admin | List feedback cases |
| PATCH | `/api/admin/cases/{reference}` | System Admin | Assign/update case status |
| POST | `/api/casemgmt/login` | Public login | Create department session |
| GET | `/api/casemgmt/cases` | Department account | List cases within role scope |
| PATCH | `/api/casemgmt/cases/{reference}` | Department account + CSRF | Update an authorised case |
| POST | `/api/admin/casemgmt/departments` | System Admin | Create department |
| POST | `/api/admin/casemgmt/users` | System Admin | Create department account |

Events: `page_view`, `rating_selected`, `google_review_click`, `whatsapp_support_click`, `feedback_submitted`.

## Analytics definitions

- A page visit is not automatically a QR scan. QR attribution is captured only when a QR-specific URL parameter is supplied.
- A WhatsApp click is not a complaint submission.
- A Google review-link click is not proof that a review was published.
- A 1–3 star rating immediately routes the customer to Customer Care on WhatsApp; a 4–5 star rating leaves the Google review option available.
- Complaint submissions are stored separately as cases and can be assigned and resolved.

Example QR URL:

```
https://reviews.jayalakshmi.in:3004/palarivattom?source=qr&campaign=counter-card&qr=pvm-counter-01
```

Use a unique `qr` token per physical placement. For production use, place the app behind HTTPS and preferably publish on standard HTTPS port 443 (for example `https://reviews.jayalakshmi.in/palarivattom`).

## Data and privacy

Customer name is optional. A valid contact phone number and feedback message are required. Do not collect unnecessary sensitive personal information. Restrict dashboard access to authorised staff, establish a retention policy, and back up the database securely. The case portal includes department-admin and department-user roles. Detailed immutable audit history, bulk export, automated notifications and consent/retention management are not yet included.

## Production-readiness notes

The app is a deployable first release, not yet a fully hardened enterprise service. Before broad public launch:
- Change the default admin password.
- Verify the Google review URL and the WhatsApp number.
- Configure HTTPS reverse proxy and firewall rules.
- Restrict dashboard access to the corporate network/VPN or add stronger identity controls.
- Configure encrypted off-host backups and test restore.
- Add rate limiting, spam controls and retention/deletion tooling.
- Confirm the customer-care team can meet the published 24-hour response target.
- Test the deployed service using `scripts/smoke-test.sh`.

## Development

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ADMIN_PASSWORD='local-dev-password' DATABASE_PATH=./data/dev.db uvicorn app.main:app --reload --port 8000
```
