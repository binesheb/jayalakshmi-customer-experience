from __future__ import annotations

import os
import secrets
import hashlib
import hmac
import re
import sqlite3
import uuid
import json
from datetime import datetime, timezone, timedelta
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, UploadFile, File, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
DB_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "customer-experience.db"))
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://feedback.jayalakshmi.in").rstrip("/")
ADMIN_USER = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
BRANDING_DIR = Path(os.getenv("BRANDING_PATH", str(Path(DB_PATH).parent / "branding")))
security = HTTPBasic()
app = FastAPI(title="Jayalakshmi Silks Customer Experience API", version="1.0.0")


@contextmanager
def db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _notify(conn, notification_type: str, title: str, message: str, reference: str = "", showroom: str = "", created_at: str | None = None):
    stamp = created_at or datetime.now(timezone.utc).isoformat()
    conn.execute("INSERT INTO admin_notifications(notification_type,title,message,reference,showroom,created_at) VALUES(?,?,?,?,?,?)",
                 (notification_type, title, message, reference or "", showroom or "", stamp))


def init_db() -> None:
    with db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS admin_credentials (
          id INTEGER PRIMARY KEY CHECK(id=1),
          username TEXT NOT NULL,
          password_hash TEXT NOT NULL,
          updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          event_id TEXT NOT NULL UNIQUE,
          event_name TEXT NOT NULL,
          showroom TEXT NOT NULL,
          source TEXT NOT NULL DEFAULT 'direct',
          campaign TEXT NOT NULL DEFAULT '',
          qr TEXT NOT NULL DEFAULT '',
          rating INTEGER,
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS admin_preferences (
          id INTEGER PRIMARY KEY CHECK(id=1), toast_enabled INTEGER NOT NULL DEFAULT 1, updated_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS admin_notifications (
          id INTEGER PRIMARY KEY AUTOINCREMENT, notification_type TEXT NOT NULL, title TEXT NOT NULL,
          message TEXT NOT NULL, reference TEXT NOT NULL DEFAULT '', showroom TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL, read_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_admin_notifications_created ON admin_notifications(created_at);
        CREATE TABLE IF NOT EXISTS feedback (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          reference TEXT NOT NULL UNIQUE,
          showroom TEXT NOT NULL,
          rating INTEGER CHECK(rating BETWEEN 1 AND 5),
          message TEXT NOT NULL,
          customer_name TEXT NOT NULL DEFAULT '',
          phone TEXT NOT NULL DEFAULT '',
          status TEXT NOT NULL DEFAULT 'pending',
          assigned_to TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL,
          first_response_at TEXT,
          resolved_at TEXT,
          internal_note TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS showrooms (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL,
          code TEXT NOT NULL UNIQUE,
          slug TEXT NOT NULL UNIQUE,
          response_promise TEXT NOT NULL DEFAULT 'Our customer care team aims to review your concern and get back to you within 24 hours.',
          active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS showroom_aliases (
          old_slug TEXT PRIMARY KEY,
          showroom_id INTEGER NOT NULL REFERENCES showrooms(id),
          created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS departments (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          name TEXT NOT NULL UNIQUE,
          active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS department_users (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          username TEXT NOT NULL UNIQUE,
          display_name TEXT NOT NULL,
          password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('department_admin','department_user')),
          department_id INTEGER NOT NULL REFERENCES departments(id),
          active INTEGER NOT NULL DEFAULT 1,
          created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS casemgmt_sessions (
          token_hash TEXT PRIMARY KEY,
          user_id INTEGER NOT NULL REFERENCES department_users(id) ON DELETE CASCADE,
          csrf_hash TEXT NOT NULL,
          expires_at TEXT NOT NULL,
          created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);
        CREATE INDEX IF NOT EXISTS idx_events_showroom ON events(showroom);
        CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback(created_at);
        CREATE INDEX IF NOT EXISTS idx_feedback_status ON feedback(status);
        -- Cover the dashboard's repeated showroom/date/event aggregates and case queue.
        CREATE INDEX IF NOT EXISTS idx_events_showroom_created_event ON events(showroom, created_at, event_name);
        CREATE INDEX IF NOT EXISTS idx_events_created_event ON events(created_at, event_name);
        CREATE INDEX IF NOT EXISTS idx_feedback_showroom_created ON feedback(showroom, created_at);
        CREATE INDEX IF NOT EXISTS idx_feedback_created_status ON feedback(created_at, status);
        CREATE INDEX IF NOT EXISTS idx_feedback_open_showroom_created ON feedback(showroom, created_at) WHERE status != 'resolved';
        CREATE INDEX IF NOT EXISTS idx_admin_notifications_id ON admin_notifications(id);
        """)

        # Seed the first system administrator once. After that, credentials are
        # managed in the dashboard and survive container rebuilds.
        conn.execute("INSERT OR IGNORE INTO admin_preferences(id,toast_enabled,updated_at) VALUES(1,1,?)",
                     (datetime.now(timezone.utc).isoformat(),))
        existing_admin = conn.execute("SELECT id FROM admin_credentials WHERE id=1").fetchone()
        if not existing_admin:
            if not ADMIN_PASSWORD or ADMIN_PASSWORD == "admin":
                raise RuntimeError(
                    "Secure first-run administrator bootstrap is required. "
                    "Set a unique ADMIN_PASSWORD (at least 16 characters) before initializing a new database."
                )
            if len(ADMIN_PASSWORD) < 16:
                raise RuntimeError("ADMIN_PASSWORD must contain at least 16 characters for first-run bootstrap.")
            initial_username = ADMIN_USER or "admin"
            conn.execute(
                "INSERT INTO admin_credentials(id,username,password_hash,updated_at) VALUES(1,?,?,?)",
                (initial_username, _password_hash(ADMIN_PASSWORD), datetime.now(timezone.utc).isoformat()),
            )

        feedback_columns = {row["name"] for row in conn.execute("PRAGMA table_info(feedback)").fetchall()}
        if "department_id" not in feedback_columns:
            conn.execute("ALTER TABLE feedback ADD COLUMN department_id INTEGER REFERENCES departments(id)")
        default_dept = conn.execute("SELECT id FROM departments WHERE name='Customer Care'").fetchone()
        if not default_dept:
            cur = conn.execute("INSERT INTO departments(name,created_at) VALUES(?,?)",
                               ("Customer Care", datetime.now(timezone.utc).isoformat()))
            default_department_id = cur.lastrowid
        else:
            default_department_id = default_dept["id"]
        conn.execute("UPDATE feedback SET department_id=? WHERE department_id IS NULL", (default_department_id,))
        # Migrate legacy feedback tables to permit a missing star rating.
        feedback_info = conn.execute("PRAGMA table_info(feedback)").fetchall()
        rating_info = next((column for column in feedback_info if column["name"] == "rating"), None)
        if rating_info and rating_info["notnull"]:
            conn.execute("CREATE TABLE feedback_new (id INTEGER PRIMARY KEY AUTOINCREMENT, reference TEXT NOT NULL UNIQUE, showroom TEXT NOT NULL, rating INTEGER CHECK(rating BETWEEN 1 AND 5), message TEXT NOT NULL, customer_name TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', assigned_to TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, first_response_at TEXT, resolved_at TEXT, internal_note TEXT NOT NULL DEFAULT '', department_id INTEGER REFERENCES departments(id))")
            conn.execute("INSERT INTO feedback_new (id,reference,showroom,rating,message,customer_name,phone,status,assigned_to,created_at,first_response_at,resolved_at,internal_note,department_id) SELECT id,reference,showroom,rating,message,customer_name,phone,status,assigned_to,created_at,first_response_at,resolved_at,internal_note,department_id FROM feedback")
            conn.execute("DROP TABLE feedback")
            conn.execute("ALTER TABLE feedback_new RENAME TO feedback")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback(created_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_status ON feedback(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_showroom_created ON feedback(showroom, created_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_created_status ON feedback(created_at, status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_open_showroom_created ON feedback(showroom, created_at) WHERE status != 'resolved'")
        # Backward-compatible migration for existing SQLite databases.
        showroom_columns = {row["name"] for row in conn.execute("PRAGMA table_info(showrooms)").fetchall()}
        # Older installations may have a showrooms table without the
        # canonical display-name column. Add it in place and preserve any
        # legacy display-name field where available.
        if "name" not in showroom_columns:
            conn.execute("ALTER TABLE showrooms ADD COLUMN name TEXT NOT NULL DEFAULT ''")
            legacy_name_column = next(
                (column for column in ("showroom_name", "display_name", "branch_name", "title")
                 if column in showroom_columns),
                None,
            )
            if legacy_name_column:
                conn.execute(
                    f'UPDATE showrooms SET name=COALESCE(NULLIF(TRIM("{legacy_name_column}"), ""), code, slug)'
                )
            else:
                conn.execute("UPDATE showrooms SET name=COALESCE(NULLIF(TRIM(code), ''), slug)")
            showroom_columns.add("name")
        if "business_id" not in showroom_columns:
            conn.execute("ALTER TABLE showrooms ADD COLUMN business_id TEXT NOT NULL DEFAULT ''")

        # Seed existing showroom identities and the requested Kochi codes.
        known = [
            ("Palarivattom", "PVM", "pvm"),
            ("Jayalakshmi Silks MG Road Kochi", "COK", "cok"),
            ("Calicut", "CALICUT", "calicut"),
            ("Thrissur", "THRISSUR", "thrissur"),
            ("Mangalore", "MANGALORE", "mangalore"),
            ("Trivandrum", "TRIVANDRUM", "trivandrum"),
        ]
        now = datetime.now(timezone.utc).isoformat()
        for name, code, slug in known:
            # Do not recreate a seeded showroom that an admin has renamed; its old
            # URL is retained in showroom_aliases for backward compatibility.
            exists = conn.execute(
                "SELECT 1 FROM showrooms WHERE code=? OR slug=? UNION ALL "
                "SELECT 1 FROM showroom_aliases WHERE old_slug=? LIMIT 1",
                (code, slug, slug),
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO showrooms(name,code,slug,created_at) VALUES(?,?,?,?)",
                    (name, code, slug, now),
                )
        conn.execute("UPDATE events SET showroom='pvm' WHERE showroom='palarivattom'")
        conn.execute("UPDATE feedback SET showroom='pvm' WHERE showroom='palarivattom'")
        conn.execute("UPDATE showrooms SET name='Jayalakshmi Silks MG Road Kochi' WHERE code='COK' AND slug='cok'")
        # Remove the mistakenly seeded MG Road Ernakulam showroom. Feedback and
        # analytics rows are retained; only the invalid directory identity is removed.
        conn.execute("DELETE FROM showroom_aliases WHERE old_slug='mg-road'")
        invalid_showrooms = conn.execute("SELECT id FROM showrooms WHERE code='MG-ROAD' OR slug='mg-road'").fetchall()
        for invalid in invalid_showrooms:
            conn.execute("DELETE FROM showroom_aliases WHERE showroom_id=?", (invalid["id"],))
            conn.execute("DELETE FROM showrooms WHERE id=?", (invalid["id"],))
        # Default Google Business Profile Place IDs. Only fill blank values so
        # IDs explicitly maintained by an administrator are never overwritten.
        default_business_ids = {
            "PVM": "ChIJPQw44W8NCDsRAPEjEOutvs0",
            "COK": "ChIJXb1Ev00NCDsRg_kHxxQvHuc",
            "CALICUT": "ChIJZX-sx2pZpjsRRQvOy74JmBQ",
            "THRISSUR": "ChIJYft7EEHupzsRIblYORmBtsI",
            "MANGALORE": "ChIJnxtrsjdbozsRlO7Gf4TEvwg",
            "TRIVANDRUM": "ChIJa6xaCKS7BTsReUnES8ErEyE",
        }
        for showroom_code, place_id in default_business_ids.items():
            conn.execute(
                "UPDATE showrooms SET business_id=? WHERE code=? AND (business_id IS NULL OR TRIM(business_id)='')",
                (place_id, showroom_code),
            )


@app.on_event("startup")
def startup() -> None:
    init_db()


class EventIn(BaseModel):
    event: str = Field(min_length=2, max_length=50)
    showroom: str = Field(default="palarivattom", min_length=2, max_length=60)
    source: str = Field(default="direct", max_length=80)
    campaign: str = Field(default="", max_length=120)
    qr: str = Field(default="", max_length=120)
    rating: Optional[int] = Field(default=None, ge=1, le=5)


class FeedbackIn(BaseModel):
    showroom: str = Field(default="palarivattom", min_length=2, max_length=60)
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    message: str = Field(min_length=5, max_length=4000)
    customer_name: str = Field(default="", max_length=120)
    phone: str = Field(min_length=7, max_length=30)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        digits = "".join(character for character in value if character.isdigit())
        if not 7 <= len(digits) <= 15:
            raise ValueError("Enter a valid phone number including country code if needed.")
        return value.strip()


class ShowroomCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    code: str = Field(min_length=2, max_length=12, pattern="^[A-Za-z0-9-]+$")
    business_id: str = Field(min_length=3, max_length=200)
    response_promise: str = Field(default="Our customer care team aims to review your concern and get back to you within 24 hours.", max_length=300)


class ShowroomUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    code: str = Field(min_length=2, max_length=12, pattern="^[A-Za-z0-9-]+$")
    business_id: str = Field(min_length=3, max_length=200)
    response_promise: str = Field(default="", max_length=300)
    active: bool = True


class CaseUpdate(BaseModel):
    status: str = Field(pattern="^(pending|assigned|in_progress|resolved)$")
    assigned_to: str = Field(default="", max_length=120)
    internal_note: str = Field(default="", max_length=4000)


class AdminCredentialsUpdate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern="^[A-Za-z0-9._@-]+$")
    new_password: str = Field(min_length=12, max_length=128)


class AdminPreferencesUpdate(BaseModel):
    toast_enabled: bool


def admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    with db() as conn:
        row = conn.execute("SELECT username,password_hash FROM admin_credentials WHERE id=1").fetchone()
    if row:
        valid_user = secrets.compare_digest(credentials.username.encode(), row["username"].encode())
        valid_pass = _password_verify(credentials.password, row["password_hash"])
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Administrator account has not been provisioned. Complete secure first-run setup.",
        )
    if not (valid_user and valid_pass):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin credentials", headers={"WWW-Authenticate": "Basic"})
    return credentials.username


@app.post("/api/admin/credentials")
def update_admin_credentials(payload: AdminCredentialsUpdate, current_admin: str = Depends(admin)):
    with db() as conn:
        conn.execute(
            "UPDATE admin_credentials SET username=?,password_hash=?,updated_at=? WHERE id=1",
            (payload.username.strip(), _password_hash(payload.new_password), datetime.now(timezone.utc).isoformat()),
        )
    return {"updated": True, "username": payload.username.strip()}


@app.get("/api/admin/preferences")
def get_admin_preferences(_: str = Depends(admin)):
    with db() as conn:
        row = conn.execute("SELECT toast_enabled FROM admin_preferences WHERE id=1").fetchone()
    return {"toast_enabled": bool(row["toast_enabled"]) if row else True}


@app.patch("/api/admin/preferences")
def update_admin_preferences(payload: AdminPreferencesUpdate, _: str = Depends(admin)):
    with db() as conn:
        conn.execute("INSERT INTO admin_preferences(id,toast_enabled,updated_at) VALUES(1,?,?) "
                     "ON CONFLICT(id) DO UPDATE SET toast_enabled=excluded.toast_enabled,updated_at=excluded.updated_at",
                     (int(payload.toast_enabled), datetime.now(timezone.utc).isoformat()))
    return {"updated": True, "toast_enabled": payload.toast_enabled}


@app.get("/api/admin/notifications")
def list_admin_notifications(_: str = Depends(admin), after_id: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)):
    with db() as conn:
        now = datetime.now(timezone.utc)
        for row in conn.execute("SELECT reference,showroom,created_at,status,assigned_to FROM feedback WHERE status!='resolved'").fetchall():
            try:
                age = now - datetime.fromisoformat(row["created_at"].replace("Z", "+00:00"))
            except (TypeError, ValueError):
                continue
            sr = conn.execute("SELECT name FROM showrooms WHERE slug=?", (row["showroom"],)).fetchone()
            sr_name = sr["name"] if sr else row["showroom"]
            if not (row["assigned_to"] or "").strip() and age >= timedelta(minutes=15):
                exists = conn.execute("SELECT 1 FROM admin_notifications WHERE notification_type='case_unassigned_15m' AND reference=? LIMIT 1", (row["reference"],)).fetchone()
                if not exists:
                    _notify(conn, "case_unassigned_15m", "Action required: case unassigned for 15 minutes", f"{sr_name} · {row['reference']} · no employee assigned", row["reference"], row["showroom"])
            if age >= timedelta(hours=24):
                exists = conn.execute("SELECT 1 FROM admin_notifications WHERE notification_type='case_open_24h' AND reference=? LIMIT 1", (row["reference"],)).fetchone()
                if not exists:
                    _notify(conn, "case_open_24h", "Overdue: case open for 24 hours", f"{sr_name} · {row['reference']} · current status: {row['status'].replace('_',' ')}", row["reference"], row["showroom"])
        rows = conn.execute("SELECT id,notification_type,title,message,reference,showroom,created_at,read_at "
                            "FROM admin_notifications WHERE id>? ORDER BY id DESC LIMIT ?", (after_id, limit)).fetchall()
        unread = conn.execute("SELECT COUNT(*) FROM admin_notifications WHERE read_at IS NULL").fetchone()[0]
        latest = conn.execute("SELECT COALESCE(MAX(id),0) FROM admin_notifications").fetchone()[0]
    return {"notifications": [dict(row) for row in rows], "unread": unread, "latest_id": latest}


@app.post("/api/admin/notifications/test")
def create_test_notification(_: str = Depends(admin)):
    now = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO admin_notifications(notification_type,title,message,reference,showroom,created_at) VALUES(?,?,?,?,?,?)",
            ("test", "Test notification", "Your admin toast notifications are working.", "", "", now),
        )
    return {"created": True, "id": cur.lastrowid}


@app.post("/api/admin/notifications/read")
def mark_admin_notifications_read(_: str = Depends(admin)):
    with db() as conn:
        conn.execute("UPDATE admin_notifications SET read_at=? WHERE read_at IS NULL",
                     (datetime.now(timezone.utc).isoformat(),))
    return {"updated": True}


@app.get("/api/showrooms")
def list_public_showrooms():
    with db() as conn:
        rows = conn.execute("SELECT id,name,code,slug,business_id,response_promise FROM showrooms WHERE active=1 ORDER BY name").fetchall()
        aliases = conn.execute(
            "SELECT a.old_slug AS slug,s.slug AS canonical_slug,s.name,s.business_id,s.response_promise "
            "FROM showroom_aliases a JOIN showrooms s ON s.id=a.showroom_id WHERE s.active=1"
        ).fetchall()
    return {"showrooms": [dict(row) for row in rows], "aliases": [dict(row) for row in aliases]}


@app.post("/api/admin/showrooms", status_code=201)
def create_showroom(payload: ShowroomCreate, _: str = Depends(admin)):
    name = payload.name.strip()
    code = payload.code.strip().upper()
    slug = code.lower()
    now = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO showrooms(name,code,slug,business_id,response_promise,created_at) VALUES(?,?,?,?,?,?)",
                (name, code, slug, payload.business_id.strip(), payload.response_promise.strip(), now),
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That showroom code or URL already exists. Choose another short code.")
    return {"created": True, "showroom": {"id": cur.lastrowid, "name": name, "code": code, "slug": slug,
            "business_id": payload.business_id.strip(), "url": f"{PUBLIC_BASE_URL}/{slug}"}}


@app.get("/api/admin/showrooms")
def list_admin_showrooms(_: str = Depends(admin)):
    with db() as conn:
        rows = conn.execute("SELECT id,name,code,slug,business_id,response_promise,active,created_at FROM showrooms ORDER BY name").fetchall()
    return {"showrooms": [dict(row) for row in rows]}


@app.patch("/api/admin/showrooms/{showroom_id}")
def update_showroom(showroom_id: int, payload: ShowroomUpdate, _: str = Depends(admin)):
    name = payload.name.strip()
    code = payload.code.strip().upper()
    new_slug = code.lower()
    with db() as conn:
        current = conn.execute("SELECT id,name,code,slug,business_id FROM showrooms WHERE id=?", (showroom_id,)).fetchone()
        if not current:
            raise HTTPException(404, "Showroom not found")
        old_slug = current["slug"]
        if new_slug != old_slug:
            alias_owner = conn.execute("SELECT showroom_id FROM showroom_aliases WHERE old_slug=?", (new_slug,)).fetchone()
            if alias_owner and alias_owner["showroom_id"] != showroom_id:
                raise HTTPException(409, "That short code is reserved by an existing showroom URL.")
            conn.execute(
                "INSERT OR IGNORE INTO showroom_aliases(old_slug,showroom_id,created_at) VALUES(?,?,?)",
                (old_slug, showroom_id, datetime.now(timezone.utc).isoformat()),
            )
            try:
                conn.execute("UPDATE showrooms SET name=?,code=?,slug=?,business_id=?,response_promise=?,active=? WHERE id=?",
                             (name, code, new_slug, payload.business_id.strip(), payload.response_promise.strip(), int(payload.active), showroom_id))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "That short code or URL is already in use.")
            conn.execute("UPDATE events SET showroom=? WHERE showroom=?", (new_slug, old_slug))
            conn.execute("UPDATE feedback SET showroom=? WHERE showroom=?", (new_slug, old_slug))
        else:
            try:
                conn.execute("UPDATE showrooms SET name=?,code=?,business_id=?,response_promise=?,active=? WHERE id=?",
                             (name, code, payload.business_id.strip(), payload.response_promise.strip(), int(payload.active), showroom_id))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "That short code is already in use.")
        updated = conn.execute("SELECT id,name,code,slug,business_id,response_promise,active FROM showrooms WHERE id=?", (showroom_id,)).fetchone()
    return {"updated": True, "showroom": {**dict(updated), "url": f"{PUBLIC_BASE_URL}/{updated['slug']}"}}


def _branding_payload():
    result = {"logo_url": None, "favicon_url": None}
    for asset in ("logo", "favicon"):
        matches = sorted(BRANDING_DIR.glob(asset + ".*")) if BRANDING_DIR.exists() else []
        if matches:
            result[asset + "_url"] = "/branding/" + matches[0].name
    return result


@app.get("/api/branding")
def get_branding():
    return _branding_payload()


@app.post("/api/admin/branding/{asset}")
async def upload_branding(asset: str, file: UploadFile = File(...), _: str = Depends(admin)):
    if asset not in {"logo", "favicon"}:
        raise HTTPException(404, "Unknown branding asset.")
    allowed = {
        "image/png": (".png", bytes.fromhex("89504e470d0a1a0a")),
        "image/jpeg": (".jpg", bytes.fromhex("ffd8ff")),
        "image/webp": (".webp", b"RIFF"),
        "image/x-icon": (".ico", bytes.fromhex("00000100")),
        "image/vnd.microsoft.icon": (".ico", bytes.fromhex("00000100")),
    }
    spec = allowed.get(file.content_type or "")
    if not spec or (asset == "favicon" and spec[0] not in {".png", ".ico"}) or (asset == "logo" and spec[0] == ".ico"):
        raise HTTPException(415, "Use PNG, JPG or WebP for the company logo; PNG or ICO for the favicon.")
    data = await file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(413, "Image must be 5 MB or smaller.")
    signature = spec[1]
    if not data.startswith(signature) or (spec[0] == ".webp" and data[8:12] != b"WEBP"):
        raise HTTPException(415, "The uploaded file does not match its image format.")
    BRANDING_DIR.mkdir(parents=True, exist_ok=True)
    for old in BRANDING_DIR.glob(asset + ".*"):
        old.unlink()
    target = BRANDING_DIR / (asset + spec[0])
    target.write_bytes(data)
    return {"uploaded": True, "asset": asset, **_branding_payload()}


@app.get("/api/health")
def health():
    with db() as conn:
        conn.execute("SELECT 1").fetchone()
    return {"status": "ok", "service": "customer-experience", "version": "1.0.0"}


@app.post("/api/events", status_code=202)
def record_event(payload: EventIn):
    allowed = {"page_view", "rating_selected", "google_review_click", "whatsapp_support_click", "feedback_submitted"}
    if payload.event not in allowed:
        raise HTTPException(422, "Unsupported event type")
    event_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        conn.execute(
            "INSERT INTO events(event_id,event_name,showroom,source,campaign,qr,rating,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (event_id, payload.event, payload.showroom, payload.source, payload.campaign, payload.qr, payload.rating, created_at),
        )
        sr = conn.execute("SELECT name FROM showrooms WHERE slug=?", (payload.showroom,)).fetchone()
        sr_name = sr["name"] if sr else payload.showroom
        event_labels = {
            "page_view": ("Customer opened feedback page", f"{sr_name} · Customer feedback page opened"),
            "rating_selected": ("Customer selected a rating", f"{sr_name} · {payload.rating or 'Unknown'}/5 rating selected"),
            "google_review_click": ("Google review link clicked", f"{sr_name} · Customer clicked the Google review link"),
            "whatsapp_support_click": ("WhatsApp support clicked", f"{sr_name} · Customer clicked WhatsApp Customer Care"),
            "feedback_submitted": ("Feedback activity recorded", f"{sr_name} · Feedback event recorded"),
        }
        title, detail = event_labels[payload.event]
        _notify(conn, payload.event, title, detail, "", payload.showroom, created_at)
    return {"accepted": True, "event_id": event_id}


@app.post("/api/feedback", status_code=201)
def submit_feedback(payload: FeedbackIn):
    reference = "JS-" + uuid.uuid4().hex[:10].upper()
    created_at = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        showroom_row = conn.execute(
            "SELECT id,name,slug FROM showrooms WHERE slug=? AND active=1 "
            "UNION ALL SELECT s.id,s.name,s.slug FROM showroom_aliases a "
            "JOIN showrooms s ON s.id=a.showroom_id WHERE a.old_slug=? AND s.active=1 LIMIT 1",
            (payload.showroom, payload.showroom),
        ).fetchone()
        if not showroom_row:
            raise HTTPException(422, "Please submit feedback from a valid showroom page.")
        canonical_showroom = showroom_row["slug"]
        showroom_name = showroom_row["name"]
        conn.execute(
            "INSERT INTO feedback(reference,showroom,rating,message,customer_name,phone,created_at) VALUES(?,?,?,?,?,?,?)",
            (reference, canonical_showroom, payload.rating, payload.message.strip(), payload.customer_name.strip(), payload.phone.strip(), created_at),
        )
        conn.execute(
            "INSERT INTO events(event_id,event_name,showroom,source,campaign,qr,rating,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), "feedback_submitted", canonical_showroom, "portal", "", "", payload.rating, created_at),
        )
        rating_label = f"{payload.rating}/5 rating" if payload.rating is not None else "No star rating"
        _notify(conn, "feedback_submitted", "New customer feedback", f"{showroom_name} · {rating_label}", reference, canonical_showroom, created_at)
        if payload.rating is not None and payload.rating <= 3:
            _notify(conn, "low_rating", "Critical: low customer rating", f"{showroom_name} · {payload.rating}/5 rating · {reference}", reference, canonical_showroom, created_at)
    return {"accepted": True, "reference": reference, "showroom": canonical_showroom, "showroom_name": showroom_name,
            "message": "Thank you. Your feedback has been recorded."}


@app.get("/api/admin/summary")
def admin_summary(_: str = Depends(admin), showroom: Optional[str] = None, days: int = Query(0, ge=0, le=365)):
    if days == 0:
        # "Today" follows the company's India business timezone (Asia/Kolkata),
        # with the boundary converted to UTC to match stored event timestamps.
        india_offset = timedelta(hours=5, minutes=30)
        india_now = datetime.now(timezone.utc) + india_offset
        india_midnight_utc = india_now.replace(hour=0, minute=0, second=0, microsecond=0) - india_offset
        since = india_midnight_utc.isoformat()
    else:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with db() as conn:
        where = "created_at >= ?"
        args: list = [since]
        if showroom:
            where += " AND showroom = ?"
            args.append(showroom)
        events = conn.execute(
            f"SELECT event_name, COUNT(*) AS total FROM events WHERE {where} GROUP BY event_name ORDER BY event_name", args
        ).fetchall()
        ratings = conn.execute(
            f"SELECT rating, COUNT(*) AS total FROM events WHERE {where} AND rating IS NOT NULL GROUP BY rating ORDER BY rating", args
        ).fetchall()
        cases = conn.execute(
            f"SELECT status, COUNT(*) AS total FROM feedback WHERE created_at >= ?" + (" AND showroom = ?" if showroom else "") + " GROUP BY status",
            [since] + ([showroom] if showroom else []),
        ).fetchall()
        feedback_filter = "created_at >= ?" + (" AND showroom = ?" if showroom else "")
        feedback_args = [since] + ([showroom] if showroom else [])
        total_feedback = conn.execute("SELECT COUNT(*) FROM feedback WHERE " + feedback_filter, feedback_args).fetchone()[0]
        sla = conn.execute(
            "SELECT AVG((julianday(first_response_at)-julianday(created_at))*1440) AS avg_first_response_minutes, "
            "AVG((julianday(resolved_at)-julianday(created_at))*1440) AS avg_resolution_minutes "
            "FROM feedback WHERE " + feedback_filter, feedback_args
        ).fetchone()

        # Daily activity is an event count, not a unique-customer count.
        daily = conn.execute(
            "SELECT date(created_at) AS day, "
            "SUM(CASE WHEN event_name='page_view' THEN 1 ELSE 0 END) AS visits, "
            "SUM(CASE WHEN event_name='rating_selected' THEN 1 ELSE 0 END) AS ratings, "
            "SUM(CASE WHEN event_name='feedback_submitted' THEN 1 ELSE 0 END) AS feedback "
            "FROM events WHERE " + where + " GROUP BY date(created_at) ORDER BY day",
            args
        ).fetchall()

        rating_points = conn.execute(
            "SELECT e.event_id, e.showroom, COALESCE(s.name,e.showroom) AS showroom_name, e.rating, e.created_at "
            "FROM events e LEFT JOIN showrooms s ON s.slug=e.showroom "
            "WHERE e.created_at >= ? AND e.event_name='rating_selected' AND e.rating BETWEEN 1 AND 5"
            + (" AND e.showroom = ?" if showroom else "")
            + " ORDER BY e.created_at ASC LIMIT 5000",
            [since] + ([showroom] if showroom else [])
        ).fetchall()

        # Use independent correlated aggregates so event and feedback rows never
        # multiply each other when a showroom has many of both.
        showroom_sql = (
            "SELECT s.slug, s.name, "
            "(SELECT COUNT(*) FROM events e WHERE e.showroom=s.slug AND e.created_at>=? AND e.event_name='page_view') AS visits, "
            "(SELECT COUNT(*) FROM events e WHERE e.showroom=s.slug AND e.created_at>=? AND e.event_name='rating_selected') AS ratings, "
            "(SELECT ROUND(AVG(e.rating),2) FROM events e WHERE e.showroom=s.slug AND e.created_at>=? AND e.event_name='rating_selected' AND e.rating IS NOT NULL) AS avg_rating, "
            "(SELECT COUNT(*) FROM events e WHERE e.showroom=s.slug AND e.created_at>=? AND e.event_name='rating_selected' AND e.rating<=3) AS low_ratings, "
            "(SELECT COUNT(*) FROM events e WHERE e.showroom=s.slug AND e.created_at>=? AND e.event_name='google_review_click') AS google_clicks, "
            "(SELECT COUNT(*) FROM events e WHERE e.showroom=s.slug AND e.created_at>=? AND e.event_name='whatsapp_support_click') AS whatsapp_clicks, "
            "(SELECT COUNT(*) FROM feedback f WHERE f.showroom=s.slug AND f.created_at>=?) AS feedback_cases "
            "FROM showrooms s "
        )
        showroom_args = [since] * 7
        if showroom:
            showroom_sql += "WHERE s.slug=? "
            showroom_args.append(showroom)
        showroom_sql += "ORDER BY feedback_cases DESC, ratings DESC, s.name"
        showroom_rows = conn.execute(showroom_sql, showroom_args).fetchall()

        live_filter = "status!='resolved'" + (" AND showroom=?" if showroom else "")
        live_args = [showroom] if showroom else []
        live_cases = conn.execute(
            "SELECT COUNT(*) AS open_cases, "
            "SUM(CASE WHEN TRIM(COALESCE(assigned_to,''))='' THEN 1 ELSE 0 END) AS unassigned, "
            "SUM(CASE WHEN rating<=3 THEN 1 ELSE 0 END) AS low_rating, "
            "SUM(CASE WHEN julianday('now')-julianday(created_at)>1 THEN 1 ELSE 0 END) AS over_24h, "
            "SUM(CASE WHEN julianday('now')-julianday(created_at)>2 THEN 1 ELSE 0 END) AS over_48h, "
            "MAX((julianday('now')-julianday(created_at))*24) AS oldest_open_hours "
            "FROM feedback WHERE " + live_filter, live_args
        ).fetchone()
        case_aging = conn.execute(
            "SELECT "
            "SUM(CASE WHEN julianday('now')-julianday(created_at)<=1 THEN 1 ELSE 0 END) AS under_24h, "
            "SUM(CASE WHEN julianday('now')-julianday(created_at)>1 AND julianday('now')-julianday(created_at)<=2 THEN 1 ELSE 0 END) AS between_24_48h, "
            "SUM(CASE WHEN julianday('now')-julianday(created_at)>2 THEN 1 ELSE 0 END) AS over_48h "
            "FROM feedback WHERE " + live_filter, live_args
        ).fetchone()
    return {"period_days": days, "showroom": showroom or "all", "events": [dict(x) for x in events],
            "ratings": [dict(x) for x in ratings], "cases_by_status": [dict(x) for x in cases],
            "submitted_feedback": total_feedback,
            "avg_first_response_minutes": round(sla["avg_first_response_minutes"], 1) if sla["avg_first_response_minutes"] is not None else None,
            "avg_resolution_minutes": round(sla["avg_resolution_minutes"], 1) if sla["avg_resolution_minutes"] is not None else None,
            "daily_activity": [dict(x) for x in daily], "rating_points": [dict(x) for x in rating_points],
            "showroom_performance": [dict(x) for x in showroom_rows],
            "live_operations": dict(live_cases),
            "case_aging": dict(case_aging)}


@app.get("/api/admin/cases")
def admin_cases(_: str = Depends(admin), case_status: Optional[str] = None, showroom: Optional[str] = None, limit: int = Query(100, ge=1, le=500)):
    sql = (
        "SELECT f.*, COALESCE(s.name,f.showroom) AS showroom_name "
        "FROM feedback f "
        "LEFT JOIN showrooms s ON s.slug=f.showroom "
        "WHERE 1=1"
    )
    args: list = []
    if case_status:
        sql += " AND status = ?"; args.append(case_status)
    if showroom:
        sql += " AND showroom = ?"; args.append(showroom)
    sql += " ORDER BY f.created_at DESC LIMIT ?"; args.append(limit)
    with db() as conn:
        rows = conn.execute(sql, args).fetchall()
    return {"cases": [dict(row) for row in rows]}


@app.patch("/api/admin/cases/{reference}")
def update_case(reference: str, payload: CaseUpdate, _: str = Depends(admin)):
    now = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        row = conn.execute("SELECT status, assigned_to, showroom, first_response_at, resolved_at FROM feedback WHERE reference = ?", (reference,)).fetchone()
        if not row:
            raise HTTPException(404, "Case not found")
        first_response = row["first_response_at"]
        if payload.status in {"assigned", "in_progress", "resolved"} and not first_response:
            first_response = now
        resolved_at = now if payload.status == "resolved" else row["resolved_at"]
        conn.execute(
            "UPDATE feedback SET status=?, assigned_to=?, internal_note=?, first_response_at=?, resolved_at=? WHERE reference=?",
            (payload.status, payload.assigned_to.strip(), payload.internal_note.strip(), first_response, resolved_at, reference),
        )
        if payload.status != row["status"] or payload.assigned_to.strip() != (row["assigned_to"] or ""):
            sr = conn.execute("SELECT name FROM showrooms WHERE slug=?", (row["showroom"],)).fetchone()
            sr_name = sr["name"] if sr else row["showroom"]
            detail = f"{sr_name} · {reference} · {payload.status.replace('_', ' ')}"
            if payload.assigned_to.strip():
                detail += f" · assigned to {payload.assigned_to.strip()}"
            _notify(conn, "case_updated", "Feedback case updated", detail, reference, row["showroom"], now)
            if payload.status == "resolved" and row["status"] != "resolved":
                _notify(conn, "case_resolved", "Feedback case resolved", f"{sr_name} · {reference}", reference, row["showroom"], now)
            if payload.assigned_to.strip() and payload.assigned_to.strip() != (row["assigned_to"] or ""):
                _notify(conn, "case_assigned", "Feedback case assigned", f"{sr_name} · {reference} · assigned to {payload.assigned_to.strip()}", reference, row["showroom"], now)
    return {"updated": True, "reference": reference, "status": payload.status}



class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)

class DepartmentUserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern="^[A-Za-z0-9._-]+$")
    display_name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=12, max_length=128)
    role: str = Field(pattern="^(department_admin|department_user)$")
    department_id: int = Field(gt=0)

class DepartmentUserUpdate(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern="^[A-Za-z0-9._-]+$")
    display_name: str = Field(min_length=2, max_length=100)
    role: str = Field(pattern="^(department_admin|department_user)$")
    department_id: int = Field(gt=0)
    active: bool = True

class DepartmentUserPasswordReset(BaseModel):
    new_password: str = Field(min_length=12, max_length=128)

class CasePortalLogin(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=1, max_length=128)

class CasePortalUpdate(BaseModel):
    status: str = Field(pattern="^(pending|assigned|in_progress|resolved)$")
    assigned_to: str = Field(default="", max_length=120)
    note: str = Field(default="", max_length=4000)

def _password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310000)
    return "pbkdf2_sha256$310000$" + salt.hex() + "$" + digest.hex()

def _password_verify(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(actual.hex(), digest_hex)
    except Exception:
        return False

def _token_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def case_actor(request: Request):
    token = request.cookies.get("jcx_session", "")
    if not token:
        raise HTTPException(401, "Please sign in.")
    with db() as conn:
        row = conn.execute(
            "SELECT u.id,u.username,u.display_name,u.role,u.department_id,d.name AS department "
            "FROM casemgmt_sessions s JOIN department_users u ON u.id=s.user_id "
            "JOIN departments d ON d.id=u.department_id "
            "WHERE s.token_hash=? AND s.expires_at>? AND u.active=1 AND d.active=1",
            (_token_hash(token), datetime.now(timezone.utc).isoformat())
        ).fetchone()
    if not row:
        raise HTTPException(401, "Session expired. Please sign in again.")
    return dict(row)

def require_csrf(request: Request, actor=Depends(case_actor)):
    cookie_token = request.cookies.get("jcx_csrf", "")
    header_token = request.headers.get("x-csrf-token", "")
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        raise HTTPException(403, "Security token invalid. Refresh and try again.")
    with db() as conn:
        row = conn.execute("SELECT csrf_hash FROM casemgmt_sessions WHERE user_id=? AND token_hash=?",
                           (actor["id"], _token_hash(request.cookies.get("jcx_session","")))).fetchone()
    if not row or not secrets.compare_digest(row["csrf_hash"], _token_hash(header_token)):
        raise HTTPException(403, "Security token invalid. Refresh and try again.")
    return actor

@app.post("/api/casemgmt/login")
def casemgmt_login(payload: CasePortalLogin, response: Response):
    with db() as conn:
        row = conn.execute("SELECT id,password_hash,active FROM department_users WHERE username=?",
                           (payload.username.strip(),)).fetchone()
        if not row or not row["active"] or not _password_verify(payload.password, row["password_hash"]):
            # Constant-cost verification for unknown usernames.
            _password_verify(payload.password, _password_hash("not-the-password"))
            raise HTTPException(401, "Invalid username or password.")
        session_token = secrets.token_urlsafe(40)
        csrf_token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=8)
        conn.execute("INSERT INTO casemgmt_sessions(token_hash,user_id,csrf_hash,expires_at,created_at) VALUES(?,?,?,?,?)",
                     (_token_hash(session_token), row["id"], _token_hash(csrf_token), expires.isoformat(), now.isoformat()))
    secure = os.getenv("CASEMGMT_COOKIE_SECURE", "true").lower() in {"1","true","yes"}
    response.set_cookie("jcx_session", session_token, httponly=True, secure=secure, samesite="strict", max_age=28800, path="/")
    response.set_cookie("jcx_csrf", csrf_token, httponly=False, secure=secure, samesite="strict", max_age=28800, path="/")
    return {"authenticated": True}

@app.post("/api/casemgmt/logout")
def casemgmt_logout(request: Request, response: Response, actor=Depends(require_csrf)):
    token = request.cookies.get("jcx_session", "")
    with db() as conn:
        conn.execute("DELETE FROM casemgmt_sessions WHERE token_hash=?", (_token_hash(token),))
    response.delete_cookie("jcx_session", path="/")
    response.delete_cookie("jcx_csrf", path="/")
    return {"logged_out": True}

@app.get("/api/casemgmt/me")
def casemgmt_me(actor=Depends(case_actor)):
    return {"user": actor}

@app.get("/api/casemgmt/cases")
def casemgmt_cases(request: Request, actor=Depends(case_actor),
                   case_status: Optional[str]=None, limit: int=Query(200, ge=1, le=500)):
    sql = ("SELECT f.reference,f.showroom,f.rating,f.message,f.customer_name,f.phone,f.status,"
           "f.assigned_to,f.created_at,f.first_response_at,f.resolved_at,f.internal_note,"
           "d.name AS department FROM feedback f LEFT JOIN departments d ON d.id=f.department_id "
           "WHERE f.department_id=?")
    args = [actor["department_id"]]
    if actor["role"] == "department_user":
        sql += " AND f.assigned_to=?"
        args.append(actor["username"])
    if case_status:
        sql += " AND f.status=?"
        args.append(case_status)
    sql += " ORDER BY f.created_at DESC LIMIT ?"
    args.append(limit)
    with db() as conn:
        rows = conn.execute(sql, args).fetchall()
    return {"cases":[dict(x) for x in rows]}

@app.patch("/api/casemgmt/cases/{reference}")
def casemgmt_update_case(reference: str, payload: CasePortalUpdate, actor=Depends(require_csrf)):
    now = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        row = conn.execute("SELECT * FROM feedback WHERE reference=? AND department_id=?",
                           (reference, actor["department_id"])).fetchone()
        if not row:
            raise HTTPException(404, "Case not found.")
        if actor["role"] == "department_user" and row["assigned_to"] != actor["username"]:
            raise HTTPException(403, "You can update only cases assigned to you.")
        assignee = payload.assigned_to.strip() if actor["role"] == "department_admin" else actor["username"]
        if actor["role"] == "department_admin" and assignee:
            valid = conn.execute("SELECT 1 FROM department_users WHERE username=? AND department_id=? AND active=1",
                                 (assignee, actor["department_id"])).fetchone()
            if not valid:
                raise HTTPException(422, "Select an active user in your department.")
        first_response = row["first_response_at"]
        if payload.status in {"assigned","in_progress","resolved"} and not first_response:
            first_response = now
        resolved_at = now if payload.status == "resolved" else None
        conn.execute("UPDATE feedback SET status=?,assigned_to=?,internal_note=?,first_response_at=?,resolved_at=? WHERE reference=?",
                     (payload.status, assignee, payload.note.strip() or row["internal_note"], first_response, resolved_at, reference))
        sr = conn.execute("SELECT name FROM showrooms WHERE slug=?", (row["showroom"],)).fetchone()
        sr_name = sr["name"] if sr else row["showroom"]
        if payload.note.strip() and payload.note.strip() != (row["internal_note"] or ""):
            _notify(conn, "case_response", "Employee added a case response", f"{sr_name} · {reference} · {actor['display_name']}", reference, row["showroom"], now)
        if payload.status != row["status"]:
            _notify(conn, "case_updated", "Feedback case updated", f"{sr_name} · {reference} · {payload.status.replace('_',' ')}", reference, row["showroom"], now)
        if payload.status == "resolved" and row["status"] != "resolved":
            _notify(conn, "case_resolved", "Feedback case resolved", f"{sr_name} · {reference}", reference, row["showroom"], now)
        if assignee and assignee != (row["assigned_to"] or ""):
            _notify(conn, "case_assigned", "Feedback case assigned", f"{sr_name} · {reference} · assigned to {assignee}", reference, row["showroom"], now)
    return {"updated":True,"reference":reference,"status":payload.status}

@app.get("/api/casemgmt/department-users")
def casemgmt_department_users(actor=Depends(case_actor)):
    with db() as conn:
        rows = conn.execute("SELECT username,display_name,role FROM department_users WHERE department_id=? AND active=1 ORDER BY display_name",
                            (actor["department_id"],)).fetchall()
    return {"users":[dict(x) for x in rows]}

@app.post("/api/admin/casemgmt/departments", status_code=201)
def admin_create_department(payload: DepartmentCreate, _: str=Depends(admin)):
    with db() as conn:
        try:
            cur=conn.execute("INSERT INTO departments(name,created_at) VALUES(?,?)",
                             (payload.name.strip(),datetime.now(timezone.utc).isoformat()))
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Department already exists.")
    return {"created":True,"department_id":cur.lastrowid,"name":payload.name.strip()}

@app.get("/api/admin/casemgmt/users")
def admin_list_department_users(_: str=Depends(admin)):
    with db() as conn:
        rows=conn.execute(
            "SELECT u.id,u.username,u.display_name,u.role,u.department_id,d.name AS department,u.active,u.created_at "
            "FROM department_users u JOIN departments d ON d.id=u.department_id ORDER BY d.name,u.display_name"
        ).fetchall()
    return {"users":[dict(x) for x in rows]}

@app.get("/api/admin/casemgmt/departments")
def admin_list_departments(_: str=Depends(admin)):
    with db() as conn:
        rows=conn.execute("SELECT id,name,active FROM departments ORDER BY name").fetchall()
    return {"departments":[dict(x) for x in rows]}

@app.post("/api/admin/casemgmt/users", status_code=201)
def admin_create_department_user(payload: DepartmentUserCreate, _: str=Depends(admin)):
    with db() as conn:
        dept=conn.execute("SELECT id FROM departments WHERE id=? AND active=1",(payload.department_id,)).fetchone()
        if not dept:
            raise HTTPException(404,"Active department not found.")
        try:
            cur=conn.execute("INSERT INTO department_users(username,display_name,password_hash,role,department_id,created_at) VALUES(?,?,?,?,?,?)",
                             (payload.username.strip(),payload.display_name.strip(),_password_hash(payload.password),payload.role,payload.department_id,datetime.now(timezone.utc).isoformat()))
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Username already exists.")
    return {"created":True,"user_id":cur.lastrowid,"username":payload.username.strip(),"role":payload.role}

@app.patch("/api/admin/casemgmt/users/{user_id}")
def admin_update_department_user(user_id: int, payload: DepartmentUserUpdate, _: str=Depends(admin)):
    username = payload.username.strip()
    display_name = payload.display_name.strip()
    with db() as conn:
        current = conn.execute("SELECT id FROM department_users WHERE id=?", (user_id,)).fetchone()
        if not current:
            raise HTTPException(404, "Department user not found.")
        dept = conn.execute("SELECT id FROM departments WHERE id=? AND active=1", (payload.department_id,)).fetchone()
        if not dept:
            raise HTTPException(404, "Active department not found.")
        try:
            conn.execute(
                "UPDATE department_users SET username=?,display_name=?,role=?,department_id=?,active=? WHERE id=?",
                (username, display_name, payload.role, payload.department_id, int(payload.active), user_id)
            )
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That username is already in use.")
        # Revoke existing sessions after account changes, and always when disabled.
        conn.execute("DELETE FROM casemgmt_sessions WHERE user_id=?", (user_id,))
    return {"updated": True, "user_id": user_id, "username": username, "active": payload.active}

@app.post("/api/admin/casemgmt/users/{user_id}/reset-password")
def admin_reset_department_user_password(user_id: int, payload: DepartmentUserPasswordReset, _: str=Depends(admin)):
    with db() as conn:
        current = conn.execute("SELECT id FROM department_users WHERE id=?", (user_id,)).fetchone()
        if not current:
            raise HTTPException(404, "Department user not found.")
        conn.execute("UPDATE department_users SET password_hash=? WHERE id=?", (_password_hash(payload.new_password), user_id))
        # Force sign-in again on every device after a password reset.
        conn.execute("DELETE FROM casemgmt_sessions WHERE user_id=?", (user_id,))
    return {"updated": True, "password_reset": True, "sessions_revoked": True}

@app.get("/userlogin")
@app.get("/userlogin/")
@app.get("/casemgmt")  # Backward-compatible legacy URL
@app.get("/casemgmt/")  # Backward-compatible legacy URL
def casemgmt_page():
    return FileResponse(FRONTEND_DIR / "casemgmt.html")


@app.get("/")
def dashboard():
    return FileResponse(FRONTEND_DIR / "admin.html")


@app.get("/{showroom_slug}")
def customer_page(showroom_slug: str):
    if showroom_slug.startswith("api"):
        raise HTTPException(404)
    with db() as conn:
        exists = conn.execute(
            "SELECT 1 FROM showrooms WHERE slug=? AND active=1 "
            "UNION ALL SELECT 1 FROM showroom_aliases a JOIN showrooms s ON s.id=a.showroom_id "
            "WHERE a.old_slug=? AND s.active=1 LIMIT 1",
            (showroom_slug, showroom_slug),
        ).fetchone()
    if not exists:
        raise HTTPException(404, "Showroom not found")
    return FileResponse(FRONTEND_DIR / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
BRANDING_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/branding", StaticFiles(directory=BRANDING_DIR), name="branding")
