from __future__ import annotations

import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
from contextlib import contextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
DB_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "customer-experience.db"))
ADMIN_USER = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")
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


def init_db() -> None:
    with db() as conn:
        conn.executescript("""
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
        CREATE TABLE IF NOT EXISTS feedback (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          reference TEXT NOT NULL UNIQUE,
          showroom TEXT NOT NULL,
          rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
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
        CREATE INDEX IF NOT EXISTS idx_events_created ON events(created_at);
        CREATE INDEX IF NOT EXISTS idx_events_showroom ON events(showroom);
        CREATE INDEX IF NOT EXISTS idx_feedback_created ON feedback(created_at);
        CREATE INDEX IF NOT EXISTS idx_feedback_status ON feedback(status);
        """)
        # Backward-compatible migration for existing SQLite databases.
        showroom_columns = {row["name"] for row in conn.execute("PRAGMA table_info(showrooms)").fetchall()}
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
        # Retire the duplicate/obsolete MG Road Ernakulam entry without deleting historical feedback.
        conn.execute("UPDATE showrooms SET active=0 WHERE code='MG-ROAD' OR slug='mg-road'")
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
    rating: int = Field(ge=1, le=5)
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


def admin(credentials: HTTPBasicCredentials = Depends(security)) -> str:
    valid_user = secrets.compare_digest(credentials.username.encode(), ADMIN_USER.encode())
    valid_pass = bool(ADMIN_PASSWORD) and secrets.compare_digest(credentials.password.encode(), ADMIN_PASSWORD.encode())
    if not (valid_user and valid_pass):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid admin credentials", headers={"WWW-Authenticate": "Basic"})
    return credentials.username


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
            "business_id": payload.business_id.strip(), "url": f"http://cloud.jayalakshmi.in/{slug}"}}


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
    return {"updated": True, "showroom": {**dict(updated), "url": f"http://cloud.jayalakshmi.in/{updated['slug']}"}}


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
    return {"accepted": True, "event_id": event_id}


@app.post("/api/feedback", status_code=201)
def submit_feedback(payload: FeedbackIn):
    reference = "JS-" + uuid.uuid4().hex[:10].upper()
    created_at = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        conn.execute(
            "INSERT INTO feedback(reference,showroom,rating,message,customer_name,phone,created_at) VALUES(?,?,?,?,?,?,?)",
            (reference, payload.showroom, payload.rating, payload.message.strip(), payload.customer_name.strip(), payload.phone.strip(), created_at),
        )
        conn.execute(
            "INSERT INTO events(event_id,event_name,showroom,source,campaign,qr,rating,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), "feedback_submitted", payload.showroom, "portal", "", "", payload.rating, created_at),
        )
    return {"accepted": True, "reference": reference, "message": "Thank you. Your feedback has been recorded."}


@app.get("/api/admin/summary")
def admin_summary(_: str = Depends(admin), showroom: Optional[str] = None, days: int = Query(30, ge=1, le=365)):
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
    return {"period_days": days, "showroom": showroom or "all", "events": [dict(x) for x in events],
            "ratings": [dict(x) for x in ratings], "cases_by_status": [dict(x) for x in cases],
            "submitted_feedback": total_feedback,
            "avg_first_response_minutes": round(sla["avg_first_response_minutes"], 1) if sla["avg_first_response_minutes"] is not None else None,
            "avg_resolution_minutes": round(sla["avg_resolution_minutes"], 1) if sla["avg_resolution_minutes"] is not None else None}


@app.get("/api/admin/cases")
def admin_cases(_: str = Depends(admin), case_status: Optional[str] = None, showroom: Optional[str] = None, limit: int = Query(100, ge=1, le=500)):
    sql = "SELECT * FROM feedback WHERE 1=1"
    args: list = []
    if case_status:
        sql += " AND status = ?"; args.append(case_status)
    if showroom:
        sql += " AND showroom = ?"; args.append(showroom)
    sql += " ORDER BY created_at DESC LIMIT ?"; args.append(limit)
    with db() as conn:
        rows = conn.execute(sql, args).fetchall()
    return {"cases": [dict(row) for row in rows]}


@app.patch("/api/admin/cases/{reference}")
def update_case(reference: str, payload: CaseUpdate, _: str = Depends(admin)):
    now = datetime.now(timezone.utc).isoformat()
    with db() as conn:
        row = conn.execute("SELECT status, first_response_at, resolved_at FROM feedback WHERE reference = ?", (reference,)).fetchone()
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
    return {"updated": True, "reference": reference, "status": payload.status}


@app.get("/")
def dashboard():
    return FileResponse(FRONTEND_DIR / "admin.html")


@app.get("/{showroom_slug}")
def customer_page(showroom_slug: str):
    if showroom_slug.startswith("api"):
        raise HTTPException(404)
    return FileResponse(FRONTEND_DIR / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
