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
- Initial system administrator login: username `admin`, password `admin`. Change it immediately after first login using the **Administrator account** panel in the dashboard.
- Separate department case portal at `/userlogin` with individual accounts and role-based case access.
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

Sign in to the admin dashboard at `https://feedback.jayalakshmi.in/`. Under **Showroom management**, enter a showroom name, a unique short code, and (optionally) its customer-care response promise. The code is normalised to uppercase and becomes the lowercase customer URL path. For example:

- Palarivattom / `PVM` → `https://feedback.jayalakshmi.in/pvm`
- Kochi / `COK` → `https://feedback.jayalakshmi.in/cok`

The dashboard lists configured showrooms with their customer URL and QR-code link. The production public base URL is configured by `PUBLIC_BASE_URL` (default `https://feedback.jayalakshmi.in`). The administrator dashboard is at `/`, department case management is at `/userlogin`, and each customer-facing showroom page is at `/{showroom-slug}`. Only real, active showroom records are published; unknown showroom paths return 404. The mistakenly added `MG-ROAD` / `mg-road` Ernakulam entry is removed automatically on startup. Historical feedback and analytics rows are retained. Showroom records are stored in the existing SQLite database volume, so application updates do not remove valid records. Duplicate codes are rejected. Existing Palarivattom records are migrated to the PVM key during application startup; the old `/palarivattom` URL remains compatible.

## Install on Ubuntu

The first installation starts with system administrator credentials `admin` / `admin`. Credentials are seeded into SQLite only when the database is first created. After first login, change them in the **Administrator account** panel; the password is stored as a PBKDF2 hash.

Run from the repository directory:

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience
sudo bash install.sh
```

The installer installs Docker if required, prompts for the host port, writes the port and initial administrator defaults to a protected `.env` file, builds the service, and waits for the health endpoint.

**Important:** Re-running the installer does not reset credentials already stored in an existing database. Changing `.env` cannot override the administrator account in SQLite. Use the explicit reset procedure below only when you intend to erase all customer and operational data.

## First login and changing the administrator password

- Dashboard: `http://SERVER-IP:YOUR-CHOSEN-PORT/`
- Initial username: `admin`
- Initial password: `admin`
- Sign in, then use **Administrator account** to set a new username and password of at least 12 characters.
- Sign out and verify that the new credentials work.
- Do not expose the default credentials over a public, unencrypted connection.

## Full data reset (DESTRUCTIVE)

Only use this when intentionally starting over and permanently deleting all feedback, analytics, showroom configuration, administrator credentials, departments and staff accounts.

```bash
cd /mnt/storage/appdata/jayalakshmi-customer-experience
sudo bash reset-data.sh
```

The script requires the exact confirmation phrase `RESET-ALL-CUSTOMER-DATA`. It deletes only volumes declared by this Compose project, recreates the application, waits for health, and verifies that `admin/admin` is accepted by the administrator API. It retains the Git repository and `.env` port configuration. The reset is irreversible; export anything that must be retained first.

## Update safely

The installer and updater both use the directory containing their script when it is a Git checkout. From the repository directory, run:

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

- `APP_PORT`: host port selected during installation (required)
- `ADMIN_USERNAME`, `ADMIN_PASSWORD`: credentials entered during installation (required)
- `APP_TIMEZONE`: reserved for reporting display; timestamps are stored in UTC

Business-facing settings are in `frontend/config.js`. Verify the Google review URL against the official Palarivattom Business Profile before launch. WhatsApp customer-care number is configured as `919745064646`.


## Department case management

Open `/userlogin` for the separate department login and case workspace. It uses separate department accounts; the existing system-admin dashboard login remains unchanged.

Roles:
- **Department Admin:** can view all cases in their department, assign cases to active users in that department, update status and internal notes.
- **Department User:** can view and update only cases assigned to their own username.
- **System Admin:** uses the existing dashboard's HTTP Basic account and the protected `/api/admin/casemgmt/*` endpoints to create departments and department accounts.

The first startup creates a **Customer Care** department and places existing unassigned feedback cases into it. No default department login or shared password is created. The system admin must provision named accounts.

All departments and staff accounts must be created by a signed-in System Admin in the main dashboard under **Department access management**. There is no public registration, self-signup, or department-user account creation page. The admin creates the department first, then creates each staff account, selects its department and assigns either **Department Admin** or **Department User**. Initial passwords must be at least 12 characters and should be shared securely with the staff member.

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
https://feedback.jayalakshmi.in/palarivattom?source=qr&campaign=counter-card&qr=pvm-counter-01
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
