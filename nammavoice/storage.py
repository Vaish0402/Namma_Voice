import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from nammavoice.departments import DepartmentInfo, lookup_department
from nammavoice.followup import ComplaintDraft, LanguageCode, LocationData
from nammavoice.priority import Priority, compute_priority
from nammavoice.zones import resolve_zone



STATUS_FLOW = ["REGISTERED", "ACKNOWLEDGED", "IN_PROGRESS", "RESOLVED"]


class StatusEvent(BaseModel):
    status: str
    at: str


class Escalation(BaseModel):
    reference_id: str
    message: str
    created_at: str


class Resolution(BaseModel):
    """What the department reports once it has fixed the problem (shown for resolved reports)."""
    resolved_at: str
    hours_taken: float
    target_hours: int
    fixed_by_name: str
    fixed_by_role: str
    fixed_by_phone: str
    team: str
    office_name: str
    office_helpline: str
    verified_by: str
    work_done: str
    # True when an after-repair photo is stored (served at .../resolution/photo).
    has_photo: bool = False


class ConfirmedComplaint(BaseModel):
    reference_id: str
    is_sample: bool = False
    timeline: list[StatusEvent] = Field(default_factory=list)
    status: str = "REGISTERED"
    created_at: str
    transcript: str
    language: LanguageCode
    category: str
    severity: str
    location: LocationData
    department: DepartmentInfo
    confirmation_message: str
    escalation: Optional[Escalation] = None
    resolution: Optional[Resolution] = None
    priority: Priority = Field(default_factory=Priority)
    # True when a photo was attached; it is served at /api/complaints/{reference_id}/photo.
    has_photo: bool = False


CONFIRMATION_TEMPLATES: dict[LanguageCode, str] = {
    "en": "Complaint {ref} registered with {agency}. Helpline: {helpline} (Target SLA: {sla}h).",
    "kn": "ದೂರು {ref} ಅನ್ನು {agency} ಗೆ ನೋಂದಾಯಿಸಲಾಗಿದೆ. ಸಹಾಯವಾಣಿ: {helpline} (ಗುರಿ ಸಮಯ: {sla} ಗಂಟೆ).",
    "hi": "शिकायत {ref} को {agency} में दर्ज कर लिया गया है। हेल्पलाइन: {helpline} (लक्ष्य समय: {sla} घंटे)।",
}


def get_db_path() -> Path:
    custom = os.getenv("NAMMAVOICE_DB_PATH")
    if custom:
        return Path(custom)
    return Path(__file__).resolve().parent.parent / "nammavoice.db"


def get_photo_dir(db_path: Optional[Path] = None) -> Path:
    """Photos are files on disk next to the database (or NAMMAVOICE_PHOTO_DIR)."""
    custom = os.getenv("NAMMAVOICE_PHOTO_DIR")
    if custom:
        return Path(custom)
    return (db_path or get_db_path()).parent / "photos"


def _connect(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    return conn


# Mock data so the History screen and status timeline work in a demo.
# Three samples in different states; the garbage one has had no reply for 8 days
# (a candidate for the 7-day follow-up flow).
SAMPLE_COMPLAINTS = [
    {
        "n": 1, "category": "pothole", "severity": "high", "language": "en", "photo": "pothole.jpg",
        # Demo data: the people and numbers below are fictional.
        "resolution": {
            "photo": "pothole_fixed.jpg",
            "fixed_by_name": "Manjunath R.",
            "fixed_by_role": "Road repair technician, Roads & Infrastructure",
            "fixed_by_phone": "+91 90000 00000",
            "team": "Pothole repair crew 4, Indiranagar sub-division",
            "office_name": "Bengaluru Central City Corporation (GBA), Roads & Infrastructure, Ward 15 Indiranagar",
            "office_helpline": "1533",
            "verified_by": "Kavitha N., Assistant Engineer",
            "work_done": "The pothole was cleaned out, filled with hot-mix asphalt, then compacted and levelled with the road.",
        },
        "transcript": "Big pothole near Indiranagar metro station, it is dangerous",
        "landmark": "Indiranagar metro station", "created_days": 12,
        "events": [("REGISTERED", 12), ("ACKNOWLEDGED", 11), ("IN_PROGRESS", 8), ("RESOLVED", 5)],
    },
    {
        "n": 2, "category": "water_leak", "severity": "medium", "language": "hi",
        "transcript": "Jayanagar bus stop ke paas pani leak ho raha hai",
        "landmark": "Jayanagar 4th Block bus stop", "created_days": 5,
        "events": [("REGISTERED", 5), ("ACKNOWLEDGED", 4), ("IN_PROGRESS", 2)],
    },
    {
        "n": 3, "category": "garbage", "severity": "medium", "language": "kn",
        "transcript": "Namma street alli kasa tumbide, Koramangala park hattira",
        "landmark": "Koramangala park", "created_days": 8,
        "events": [("REGISTERED", 8)],
    },
]


SAMPLE_PHOTO_DIR = Path(__file__).resolve().parent / "data" / "sample_photos"


def _attach_sample_photos(conn: sqlite3.Connection, db_path: Optional[Path] = None) -> None:
    """Give the sample complaints their demo photo (also for databases created before photos).

    The file is copied next to the database like any other photo, and only if the sample has none
    yet, so a photo removed or replaced later is left alone.
    """
    if os.getenv("NAMMAVOICE_SEED", "1") == "0":
        return
    for sample in SAMPLE_COMPLAINTS:
        source = SAMPLE_PHOTO_DIR / sample["photo"] if sample.get("photo") else None
        if source is None or not source.is_file():
            continue
        row = conn.execute(
            "SELECT reference_id FROM complaints WHERE is_sample = 1 AND photo_file IS NULL "
            "AND reference_id LIKE ?",
            (f"%-SMP{sample['n']}",),
        ).fetchone()
        if not row:
            continue
        photo_dir = get_photo_dir(db_path)
        photo_dir.mkdir(parents=True, exist_ok=True)
        name = f"{row['reference_id']}.jpg"
        (photo_dir / name).write_bytes(source.read_bytes())
        conn.execute(
            "UPDATE complaints SET photo_file = ? WHERE reference_id = ?", (name, row["reference_id"])
        )


def _attach_sample_resolutions(conn: sqlite3.Connection, db_path: Optional[Path] = None) -> None:
    """Give the resolved sample report its department details and after-repair photo.

    Also fills in databases made earlier. Only samples that are resolved and have no details yet.
    """
    if os.getenv("NAMMAVOICE_SEED", "1") == "0":
        return
    for sample in SAMPLE_COMPLAINTS:
        info = sample.get("resolution")
        if not info:
            continue
        row = conn.execute(
            "SELECT c.reference_id FROM complaints c WHERE c.is_sample = 1 AND c.status = 'RESOLVED' "
            "AND c.reference_id LIKE ? AND NOT EXISTS "
            "(SELECT 1 FROM resolutions r WHERE r.reference_id = c.reference_id)",
            (f"%-SMP{sample['n']}",),
        ).fetchone()
        if not row:
            continue
        ref = row["reference_id"]
        done = conn.execute(
            "SELECT changed_at FROM status_history WHERE reference_id = ? AND status = 'RESOLVED' "
            "ORDER BY id DESC LIMIT 1",
            (ref,),
        ).fetchone()
        if not done:
            continue
        photo_file = None
        source = SAMPLE_PHOTO_DIR / info["photo"] if info.get("photo") else None
        if source is not None and source.is_file():
            photo_dir = get_photo_dir(db_path)
            photo_dir.mkdir(parents=True, exist_ok=True)
            photo_file = f"{ref}-resolved.jpg"
            (photo_dir / photo_file).write_bytes(source.read_bytes())
        conn.execute(
            """
            INSERT INTO resolutions (
                reference_id, resolved_at, fixed_by_name, fixed_by_role, fixed_by_phone, team,
                office_name, office_helpline, verified_by, work_done, photo_file
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ref, done["changed_at"], info["fixed_by_name"], info["fixed_by_role"],
                info["fixed_by_phone"], info["team"], info["office_name"], info["office_helpline"],
                info["verified_by"], info["work_done"], photo_file,
            ),
        )


def _seed_samples(conn: sqlite3.Connection) -> None:
    if os.getenv("NAMMAVOICE_SEED", "1") == "0":
        return
    already = conn.execute("SELECT COUNT(*) FROM complaints WHERE is_sample = 1").fetchone()[0]
    if already:
        return
    now = datetime.now(timezone.utc)
    for sample in SAMPLE_COMPLAINTS:
        dept = lookup_department(sample["category"])
        created = now - timedelta(days=sample["created_days"])
        ref_id = (
            f"NV-BLR-{dept.agency_code.split('_')[0].upper()}-"
            f"{created.strftime('%Y%m%d')}-SMP{sample['n']}"
        )
        final_status = sample["events"][-1][0]
        conn.execute(
            """
            INSERT OR IGNORE INTO complaints (
                reference_id, status, created_at, transcript, language,
                category, severity, landmark, area, latitude, longitude,
                location_source, agency_code, helpline, is_sample
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, NULL, 'voice', ?, ?, 1)
            """,
            (
                ref_id, final_status, created.isoformat(), sample["transcript"],
                sample["language"], sample["category"], sample["severity"],
                sample["landmark"], dept.agency_code, dept.helpline,
            ),
        )
        for status, days_ago in sample["events"]:
            conn.execute(
                "INSERT INTO status_history (reference_id, status, changed_at) VALUES (?, ?, ?)",
                (ref_id, status, (now - timedelta(days=days_ago)).isoformat()),
            )


def init_db(db_path: Optional[Path] = None) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                reference_id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                transcript TEXT NOT NULL,
                language TEXT NOT NULL,
                category TEXT NOT NULL,
                severity TEXT NOT NULL,
                landmark TEXT,
                area TEXT,
                latitude REAL,
                longitude REAL,
                location_source TEXT NOT NULL,
                agency_code TEXT NOT NULL,
                helpline TEXT NOT NULL,
                is_sample INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        # Databases created before the timeline feature lack the is_sample column.
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(complaints)")}
        if "is_sample" not in columns:
            conn.execute("ALTER TABLE complaints ADD COLUMN is_sample INTEGER NOT NULL DEFAULT 0")
        if "photo_file" not in columns:
            conn.execute("ALTER TABLE complaints ADD COLUMN photo_file TEXT")
        if "similar_count" not in columns:
            conn.execute("ALTER TABLE complaints ADD COLUMN similar_count INTEGER NOT NULL DEFAULT 0")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reference_id TEXT NOT NULL,
                status TEXT NOT NULL,
                changed_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS escalations (
                reference_id TEXT PRIMARY KEY,
                message TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS resolutions (
                reference_id TEXT PRIMARY KEY,
                resolved_at TEXT NOT NULL,
                fixed_by_name TEXT NOT NULL,
                fixed_by_role TEXT NOT NULL,
                fixed_by_phone TEXT NOT NULL,
                team TEXT NOT NULL,
                office_name TEXT NOT NULL,
                office_helpline TEXT NOT NULL,
                verified_by TEXT NOT NULL,
                work_done TEXT NOT NULL,
                photo_file TEXT
            )
            """
        )
        # Older complaints get a "registered" event so every timeline has a start.
        conn.execute(
            """
            INSERT INTO status_history (reference_id, status, changed_at)
            SELECT c.reference_id, 'REGISTERED', c.created_at FROM complaints c
            WHERE NOT EXISTS (SELECT 1 FROM status_history h WHERE h.reference_id = c.reference_id)
            """
        )
        _seed_samples(conn)
        _attach_sample_photos(conn, db_path)
        _attach_sample_resolutions(conn, db_path)
        conn.commit()


def generate_reference_id(agency_code: str) -> str:
    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")
    token = secrets.token_hex(2).upper()
    clean_code = agency_code.split("_")[0].upper()
    return f"NV-BLR-{clean_code}-{date_part}-{token}"


def _build_confirmation_message(
    ref_id: str, lang: LanguageCode, dept: DepartmentInfo
) -> str:
    template = CONFIRMATION_TEMPLATES.get(lang, CONFIRMATION_TEMPLATES["en"])
    return template.format(
        ref=ref_id,
        agency=dept.agency_name,
        helpline=dept.helpline,
        sla=dept.sla_hours,
    )


def save_complaint(
    draft: ComplaintDraft, db_path: Optional[Path] = None, photo: Optional[bytes] = None
) -> ConfirmedComplaint:
    if not draft.is_complete or not draft.category or not draft.severity:
        raise ValueError("Cannot confirm an incomplete complaint draft.")

    init_db(db_path)
    loc = draft.location
    dept = lookup_department(
        draft.category, resolve_zone(loc.landmark, loc.area, loc.latitude, loc.longitude)
    )
    ref_id = generate_reference_id(dept.agency_code)
    created_at = datetime.now(timezone.utc).isoformat()
    lang: LanguageCode = draft.language if draft.language in ("en", "kn", "hi") else "en"

    photo_file: Optional[str] = None
    photo_path: Optional[Path] = None
    if photo:
        # The name comes from our own reference ID, never from the client.
        photo_file = f"{ref_id}.jpg"
        photo_dir = get_photo_dir(db_path)
        photo_dir.mkdir(parents=True, exist_ok=True)
        photo_path = photo_dir / photo_file
        tmp = photo_path.with_suffix(".tmp")
        tmp.write_bytes(photo)
        tmp.replace(photo_path)

    try:
        _insert_complaint(db_path, ref_id, created_at, draft, dept, lang, photo_file)
    except Exception:
        if photo_path is not None:
            photo_path.unlink(missing_ok=True)  # no row, so no orphan file
        raise

    return ConfirmedComplaint(
        reference_id=ref_id,
        timeline=[StatusEvent(status="REGISTERED", at=created_at)],
        status="REGISTERED",
        created_at=created_at,
        transcript=draft.transcript,
        language=lang,
        category=draft.category,
        severity=draft.severity,
        location=draft.location,
        department=dept,
        confirmation_message=_build_confirmation_message(ref_id, lang, dept),
        priority=draft.priority,
        has_photo=photo_file is not None,
    )


def _insert_complaint(
    db_path: Optional[Path],
    ref_id: str,
    created_at: str,
    draft: ComplaintDraft,
    dept: DepartmentInfo,
    lang: LanguageCode,
    photo_file: Optional[str],
) -> None:
    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO complaints (
                reference_id, status, created_at, transcript, language,
                category, severity, landmark, area, latitude, longitude,
                location_source, agency_code, helpline, similar_count, photo_file
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ref_id,
                "REGISTERED",
                created_at,
                draft.transcript,
                lang,
                draft.category,
                draft.severity,
                draft.location.landmark,
                draft.location.area,
                draft.location.latitude,
                draft.location.longitude,
                draft.location.source,
                dept.agency_code,
                dept.helpline,
                max(0, draft.similar_count),
                photo_file,
            ),
        )
        conn.execute(
            "INSERT INTO status_history (reference_id, status, changed_at) VALUES (?, 'REGISTERED', ?)",
            (ref_id, created_at),
        )
        conn.commit()


def _timelines(conn: sqlite3.Connection, ref_ids: list[str]) -> dict[str, list[StatusEvent]]:
    if not ref_ids:
        return {}
    marks = ",".join("?" for _ in ref_ids)
    rows = conn.execute(
        f"SELECT reference_id, status, changed_at FROM status_history "
        f"WHERE reference_id IN ({marks}) ORDER BY changed_at, id",
        ref_ids,
    ).fetchall()
    out: dict[str, list[StatusEvent]] = {}
    for r in rows:
        out.setdefault(r["reference_id"], []).append(StatusEvent(status=r["status"], at=r["changed_at"]))
    return out


def _escalations(conn: sqlite3.Connection, ref_ids: list[str]) -> dict[str, Escalation]:
    if not ref_ids:
        return {}
    marks = ",".join("?" for _ in ref_ids)
    rows = conn.execute(
        f"SELECT reference_id, message, created_at FROM escalations WHERE reference_id IN ({marks})",
        ref_ids,
    ).fetchall()
    return {r["reference_id"]: Escalation(**dict(r)) for r in rows}


def _resolutions(conn: sqlite3.Connection, ref_ids: list[str]) -> dict[str, sqlite3.Row]:
    if not ref_ids:
        return {}
    marks = ",".join("?" for _ in ref_ids)
    rows = conn.execute(
        f"SELECT * FROM resolutions WHERE reference_id IN ({marks})", ref_ids
    ).fetchall()
    return {r["reference_id"]: r for r in rows}


def _row_to_complaint(
    row: sqlite3.Row,
    timeline: Optional[list[StatusEvent]] = None,
    escalation: Optional[Escalation] = None,
    resolution: Optional[sqlite3.Row] = None,
) -> ConfirmedComplaint:
    lang: LanguageCode = row["language"] if row["language"] in ("en", "kn", "hi") else "en"
    loc = LocationData(
        landmark=row["landmark"],
        area=row["area"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        source=row["location_source"],
    )
    dept = lookup_department(
        row["category"], resolve_zone(loc.landmark, loc.area, loc.latitude, loc.longitude)
    )
    try:
        age_hours = (
            datetime.now(timezone.utc) - datetime.fromisoformat(row["created_at"])
        ).total_seconds() / 3600
    except ValueError:
        age_hours = 0.0
    priority = compute_priority(
        row["category"],
        row["severity"],
        row["transcript"],
        similar_count=row["similar_count"],
        age_hours=age_hours,
        sla_hours=dept.sla_hours,
        resolved=row["status"] == "RESOLVED",
    )
    resolved: Optional[Resolution] = None
    if resolution is not None and row["status"] == "RESOLVED":
        try:
            hours = (
                datetime.fromisoformat(resolution["resolved_at"]) - datetime.fromisoformat(row["created_at"])
            ).total_seconds() / 3600
        except ValueError:
            hours = 0.0
        resolved = Resolution(
            resolved_at=resolution["resolved_at"],
            hours_taken=max(0.0, round(hours, 1)),
            target_hours=dept.sla_hours,
            fixed_by_name=resolution["fixed_by_name"],
            fixed_by_role=resolution["fixed_by_role"],
            fixed_by_phone=resolution["fixed_by_phone"],
            team=resolution["team"],
            office_name=resolution["office_name"],
            office_helpline=resolution["office_helpline"],
            verified_by=resolution["verified_by"],
            work_done=resolution["work_done"],
            has_photo=bool(resolution["photo_file"]),
        )
    return ConfirmedComplaint(
        reference_id=row["reference_id"],
        is_sample=bool(row["is_sample"]),
        timeline=timeline or [],
        status=row["status"],
        created_at=row["created_at"],
        transcript=row["transcript"],
        language=lang,
        category=row["category"],
        severity=row["severity"],
        location=loc,
        department=dept,
        confirmation_message=_build_confirmation_message(row["reference_id"], lang, dept),
        escalation=escalation,
        resolution=resolved,
        priority=priority,
        has_photo=bool(row["photo_file"]),
    )


def get_complaint_by_id(
    reference_id: str, db_path: Optional[Path] = None
) -> Optional[ConfirmedComplaint]:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM complaints WHERE UPPER(reference_id) = UPPER(?)",
            (reference_id.strip(),),
        ).fetchone()
        if not row:
            return None
        ref = row["reference_id"]
        timeline = _timelines(conn, [ref]).get(ref, [])
        escalation = _escalations(conn, [ref]).get(ref)
        resolution = _resolutions(conn, [ref]).get(ref)
    return _row_to_complaint(row, timeline, escalation, resolution)


def list_complaints(
    limit: int = 10, db_path: Optional[Path] = None
) -> list[ConfirmedComplaint]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM complaints ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        timelines = _timelines(conn, [r["reference_id"] for r in rows])
        escalations = _escalations(conn, [r["reference_id"] for r in rows])
        resolutions = _resolutions(conn, [r["reference_id"] for r in rows])
    return [
        _row_to_complaint(
            r,
            timelines.get(r["reference_id"], []),
            escalations.get(r["reference_id"]),
            resolutions.get(r["reference_id"]),
        )
        for r in rows
    ]


def list_open_complaints(
    category: str, since: datetime, db_path: Optional[Path] = None
) -> list[ConfirmedComplaint]:
    """Unresolved, non-sample complaints of one category filed since the given time."""
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM complaints WHERE category = ? AND status != 'RESOLVED' "
            "AND is_sample = 0 AND created_at >= ?",
            (category, since.isoformat()),
        ).fetchall()
    return [_row_to_complaint(r) for r in rows]


def get_escalation(reference_id: str, db_path: Optional[Path] = None) -> Optional[Escalation]:
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM escalations WHERE UPPER(reference_id) = UPPER(?)",
            (reference_id.strip(),),
        ).fetchone()
    return Escalation(**dict(row)) if row else None


def save_escalation(
    reference_id: str, message: str, db_path: Optional[Path] = None
) -> Escalation:
    """Record an approved escalation. Nothing is sent to a real system (prototype)."""
    init_db(db_path)
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as conn:
        conn.execute(
            "INSERT INTO escalations (reference_id, message, created_at) VALUES (?, ?, ?)",
            (reference_id, message, created_at),
        )
        conn.commit()
    return Escalation(reference_id=reference_id, message=message, created_at=created_at)


def get_photo_path(reference_id: str, db_path: Optional[Path] = None) -> Optional[Path]:
    """The stored photo file for a complaint, or None. The name comes from the database."""
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT photo_file FROM complaints WHERE UPPER(reference_id) = UPPER(?)",
            (reference_id.strip(),),
        ).fetchone()
    if not row or not row["photo_file"]:
        return None
    base = get_photo_dir(db_path).resolve()
    path = (base / row["photo_file"]).resolve()
    if path.parent != base or not path.is_file():  # never leave the photo folder
        return None
    return path


def get_resolution_photo_path(reference_id: str, db_path: Optional[Path] = None) -> Optional[Path]:
    """The after-repair photo for a resolved complaint, or None."""
    init_db(db_path)
    with _connect(db_path) as conn:
        row = conn.execute(
            "SELECT r.photo_file FROM resolutions r JOIN complaints c ON c.reference_id = r.reference_id "
            "WHERE UPPER(r.reference_id) = UPPER(?) AND c.status = 'RESOLVED'",
            (reference_id.strip(),),
        ).fetchone()
    if not row or not row["photo_file"]:
        return None
    base = get_photo_dir(db_path).resolve()
    path = (base / row["photo_file"]).resolve()
    if path.parent != base or not path.is_file():
        return None
    return path
