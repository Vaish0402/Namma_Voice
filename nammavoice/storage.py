import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from nammavoice.departments import DepartmentInfo, lookup_department
from nammavoice.followup import ComplaintDraft, LanguageCode, LocationData


class ConfirmedComplaint(BaseModel):
    reference_id: str
    status: str = "REGISTERED"
    created_at: str
    transcript: str
    language: LanguageCode
    category: str
    severity: str
    location: LocationData
    department: DepartmentInfo
    confirmation_message: str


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


def _connect(db_path: Optional[Path] = None) -> sqlite3.Connection:
    target = db_path or get_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    return conn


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
                helpline TEXT NOT NULL
            )
            """
        )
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
    draft: ComplaintDraft, db_path: Optional[Path] = None
) -> ConfirmedComplaint:
    if not draft.is_complete or not draft.category or not draft.severity:
        raise ValueError("Cannot confirm an incomplete complaint draft.")

    init_db(db_path)
    dept = lookup_department(draft.category)
    ref_id = generate_reference_id(dept.agency_code)
    created_at = datetime.now(timezone.utc).isoformat()
    lang: LanguageCode = draft.language if draft.language in ("en", "kn", "hi") else "en"

    with _connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO complaints (
                reference_id, status, created_at, transcript, language,
                category, severity, landmark, area, latitude, longitude,
                location_source, agency_code, helpline
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            ),
        )
        conn.commit()

    return ConfirmedComplaint(
        reference_id=ref_id,
        status="REGISTERED",
        created_at=created_at,
        transcript=draft.transcript,
        language=lang,
        category=draft.category,
        severity=draft.severity,
        location=draft.location,
        department=dept,
        confirmation_message=_build_confirmation_message(ref_id, lang, dept),
    )


def _row_to_complaint(row: sqlite3.Row) -> ConfirmedComplaint:
    dept = lookup_department(row["category"])
    lang: LanguageCode = row["language"] if row["language"] in ("en", "kn", "hi") else "en"
    loc = LocationData(
        landmark=row["landmark"],
        area=row["area"],
        latitude=row["latitude"],
        longitude=row["longitude"],
        source=row["location_source"],
    )
    return ConfirmedComplaint(
        reference_id=row["reference_id"],
        status=row["status"],
        created_at=row["created_at"],
        transcript=row["transcript"],
        language=lang,
        category=row["category"],
        severity=row["severity"],
        location=loc,
        department=dept,
        confirmation_message=_build_confirmation_message(row["reference_id"], lang, dept),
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
    return _row_to_complaint(row) if row else None


def list_complaints(
    limit: int = 10, db_path: Optional[Path] = None
) -> list[ConfirmedComplaint]:
    init_db(db_path)
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM complaints ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_row_to_complaint(r) for r in rows]