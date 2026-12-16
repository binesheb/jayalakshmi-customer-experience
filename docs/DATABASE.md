# Database reference

Last reviewed against `app/main.py` on 16 December 2026.

## Database engine

- Engine: PostgreSQL 17.
- Driver: psycopg 3 (`psycopg[binary]`).
- Connection: `DATABASE_URL`, supplied by Docker Compose.
- Database and application run as separate services.
- PostgreSQL port 5432 is not published on the host.
- Timestamps use PostgreSQL `TIMESTAMPTZ`; reporting uses `Asia/Kolkata`.

The current schema is declared in `init_db()` in `app/main.py`. That function creates tables and indexes if they do not exist and seeds initial reference records. It is not a general-purpose migration framework.

## Tables

| Table | Purpose | Important relationships / constraints |
|---|---|---|
| `admin_credentials` | Single system administrator credential record | Singleton key constrained to `id = 1`; stores password hash, not plaintext |
| `events` | Customer portal interaction events | Unique `event_id`; optional rating constrained to 1–5 |
| `admin_preferences` | Administrator UI preferences | Singleton row |
| `admin_notifications` | Administrator notification feed | Optional showroom/reference context; `read_at` marks read state |
| `feedback` | Customer feedback and operational cases | Unique reference; optional rating constrained to 1–5; case status and assignment fields |
| `showrooms` | Showroom identity and public URL configuration | Unique `code` and `slug`; active flag |
| `showroom_aliases` | Legacy URL-to-showroom mapping | `old_slug` primary key; references `showrooms.id` |
| `departments` | Case-management departments | Unique department name; active flag |
| `department_users` | Department user accounts and roles | Unique username; references `departments.id`; roles constrained to `department_admin` or `department_user` |
| `casemgmt_sessions` | Department portal sessions | Stores token hash and CSRF hash, not raw session token; references `department_users.id` with cascade on user deletion |

## Indexes

The current schema initialiser creates these indexes to support common dashboard, event, case and session lookups:

| Index | Table | Indexed columns / predicate |
|---|---|---|
| `idx_admin_notifications_created` | `admin_notifications` | `created_at` |
| `idx_events_created` | `events` | `created_at` |
| `idx_events_showroom_created_event` | `events` | `showroom`, `created_at`, `event_name` |
| `idx_feedback_created_status` | `feedback` | `created_at`, `status` |
| `idx_feedback_showroom_created` | `feedback` | `showroom`, `created_at` |
| `idx_feedback_open_showroom_created` | `feedback` | `showroom`, `created_at` where status is not resolved |
| `idx_feedback_department_status_created` | `feedback` | `department_id`, `status`, `created_at` |
| `idx_sessions_user_expires` | `casemgmt_sessions` | `user_id`, `expires_at` |

## Important feedback fields

- `reference`: customer-visible case reference and unique identifier.
- `showroom`: showroom code/identifier associated with the case.
- `rating`: nullable; customers may submit without selecting a star rating.
- `message`: customer-submitted feedback.
- `customer_name` and `phone`: optional customer contact details.
- `status`: workflow state; current documented states are `pending`, `assigned`, `in_progress`, `resolved`.
- `assigned_to`: assigned staff member/agent label.
- `first_response_at`: used for first-response reporting.
- `resolved_at`: used for resolution reporting.
- `internal_note`: internal case note; treat as confidential.
- `department_id`: department association where assigned.

## Important event fields

- `event_id`: unique client event identifier.
- `event_name`: event name.
- `showroom`: showroom identifier.
- `source`, `campaign`, `qr`: attribution metadata.
- `rating`: optional rating value.
- `created_at`: event timestamp.

The event contract and interpretation limits are documented in `docs/analytics-events.md`.

## Initial reference data

The application seeds six showroom identities:

| Code | Showroom | Canonical path |
|---|---|---|
| `CLT` | Calicut | `/clt` |
| `COK` | Jayalakshmi Silks MG Road Kochi | `/cok` |
| `MLR` | Mangalore | `/mlr` |
| `PVM` | Palarivattom | `/pvm` |
| `TCR` | Thrissur | `/tcr` |
| `TVM` | Trivandrum | `/tvm` |

Legacy paths remain available through aliases. New links and QR codes should use the canonical short codes.

## Backup and restore

Create a logical backup from the running PostgreSQL service:

```bash
install -d -m 700 backups
docker compose exec -T db sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' \
  > "backups/manual-$(date +%Y%m%d-%H%M%S).sql"
chmod 600 backups/*.sql
```

A successful backup must be non-empty and should be restore-tested in an isolated PostgreSQL instance before it is considered recoverable. Store encrypted copies off-host. Dumps contain confidential customer and operational information.

Restore commands must be written and tested for the target PostgreSQL version and destination. Do not restore over production without a maintenance window, verified backup and approved recovery plan.

## Schema evolution policy

1. Never assume `CREATE TABLE IF NOT EXISTS` updates an existing table definition.
2. For any column, constraint or index change, write an explicit, repeatable migration.
3. Make migrations safe for the currently deployed application version where practical.
4. Take and verify a backup before production schema changes.
5. Test both a clean database and an upgrade from a representative previous schema.
6. Document rollback limitations; a schema rollback may require restoring a backup.
7. Update this reference and the implementation roadmap in the same pull request.

No SQLite migration/import is provided by this release. Do not copy SQLite SQL or database files into a PostgreSQL deployment and assume compatibility.
