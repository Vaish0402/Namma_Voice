import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from nammavoice.departments import BENGALURU_DEPARTMENTS
from nammavoice.duplicates import count_similar
from nammavoice.extractor import looks_unsupported
from nammavoice.places import classify_privacy_answer, is_inside_private, place_kind
from nammavoice.llm import LOW_CONFIDENCE, extract_best, llm_enabled
from nammavoice.followup import (
    SPOKEN_CATEGORY,
    ComplaintDraft,
    LanguageCode,
    LocationData,
    evaluate_draft,
)
from nammavoice.photos import PhotoError, decode_photo
from nammavoice.storage import (
    ConfirmedComplaint,
    get_complaint_by_id,
    get_photo_path,
    get_resolution_photo_path,
    get_escalation,
    init_db,
    list_complaints,
    save_complaint,
)
from nammavoice.status import (
    declined_message,
    device_complaints,
    escalate,
    find_complaint,
    is_list_query,
    is_overdue,
    is_status_query,
    not_found_message,
    spoken_already_sent,
    spoken_list,
    spoken_offer,
    spoken_status,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="NammaVoice — Bengaluru Civic Voice Assistant",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Speech turns are a sentence or two; anything longer is noise or abuse.
MAX_TRANSCRIPT_CHARS = 1000
MAX_LIST_LIMIT = 100

LOCALE_MAP: dict[str, str] = {
    "en": "en-IN",
    "kn": "kn-IN",
    "hi": "hi-IN",
}


class AnalyzeRequest(BaseModel):
    transcript: str = ""
    language: LanguageCode = "en"
    existing_draft: Optional[ComplaintDraft] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    manual_landmark: Optional[str] = None
    manual_area: Optional[str] = None
    # Which follow-up the user is answering by voice: "category" or "location"
    answer_for: Optional[str] = None
    # Review step: replace this field ("category" or "location") instead of only filling gaps
    correcting: Optional[str] = None
    # Typed correction fallback: a category key such as "water_leak"
    manual_category: Optional[str] = None


class StatusQueryRequest(BaseModel):
    transcript: str
    language: LanguageCode = "en"
    # Reference IDs this browser filed, newest first, used when none is spoken
    reference_ids: list[str] = []


class ConfirmRequest(BaseModel):
    draft: ComplaintDraft
    # Optional JPEG, base64 (a data: URL is fine). Rejected if invalid, never silently dropped.
    photo: Optional[str] = None


def asset_version() -> str:
    """Changes whenever app.js changes, so browsers never run a stale cached copy."""
    try:
        return str(int(os.path.getmtime("static/app.js")))
    except OSError:
        return "0"


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"ai_enabled": llm_enabled(), "asset_version": asset_version()},
    )


@app.get("/api/config")
async def get_config():
    ai_enabled = llm_enabled()
    return {
        "ai_enabled": ai_enabled,
        "mode": "ai" if ai_enabled else "basic",
        "banner": "AI extraction enabled" if ai_enabled else "AI key not set, using basic mode",
        "supported_languages": ["kn", "hi", "en"],
    }


@app.post("/api/analyze", response_model=ComplaintDraft)
async def analyze_complaint(payload: AnalyzeRequest):
    cleaned = payload.transcript.strip()[:MAX_TRANSCRIPT_CHARS]
    locale = LOCALE_MAP.get(payload.language, "en-IN")
    # An answer to the ward question is only a place name: it must not change the problem type
    # or location, so it skips extraction (and the AI call) entirely.
    answering_ward = payload.answer_for == "ward"
    answering_privacy = payload.answer_for == "privacy"
    extracted = (
        await extract_best(cleaned, lang=locale, focus=payload.answer_for)
        if cleaned and not answering_ward and not answering_privacy
        else {}
    )

    if payload.existing_draft:
        draft = payload.existing_draft.model_copy(deep=True)
        if cleaned:
            draft.transcript = f"{draft.transcript} {cleaned}".strip()
        draft.language = payload.language
    else:
        draft = ComplaintDraft(
            transcript=cleaned,
            language=payload.language,
        )

    if answering_privacy and draft.privacy_check == "pending":
        # "Public or private?": a clear answer settles it, anything else is asked again.
        draft.privacy_check = classify_privacy_answer(cleaned) or "pending"
    if answering_ward:
        # Asked once, whatever the answer: if it names a ward the route is exact, otherwise the
        # complaint goes to the corporation and the ward stays unknown.
        draft.ward_asked = True
        if cleaned:
            draft.location.area = cleaned.strip(" ,.-")
    draft.needs_confirmation = False  # set again below only if this turn is uncertain
    draft.clarify = None  # likewise: only set when this turn fits two categories equally
    draft.location_hint = None  # likewise: only set when this turn's place was not usable
    if payload.correcting == "location":
        draft.location = LocationData()
        draft.ward_asked = False  # a new place may need the ward question again
        draft.privacy_check = None  # and the public-or-private question
    elif payload.correcting == "category":
        draft.category = None

    # Noise: nothing usable was understood from a first utterance.
    draft.is_noisy = bool(
        cleaned
        and not payload.answer_for
        and not payload.existing_draft
        and extracted.get("category") in (None, "unknown")
        and not extracted.get("landmark")
    )

    # Noise that is really a clear request for something we do not handle (stray dogs, a fallen
    # tree): say so instead of asking the user to repeat it.
    draft.unsupported = draft.is_noisy and looks_unsupported(cleaned)
    if draft.unsupported:
        draft.is_noisy = False

    # A location answer ("MG Road") must not change an already known category.
    keep_category = payload.answer_for == "location" and bool(draft.category)
    if (
        extracted.get("category")
        and extracted["category"] != "unknown"
        and not keep_category
    ):
        draft.category = extracted["category"]
        draft.extraction_source = extracted.get("source", "rules")
        if extracted.get("source") == "llm":
            draft.confidence = extracted.get("confidence")
            # Unsure about the problem type: ask "is that right?" instead of guessing.
            draft.needs_confirmation = (draft.confidence or 0.0) < LOW_CONFIDENCE
        if not draft.severity and extracted.get("severity"):
            draft.severity = extracted["severity"]
        # Water pipe vs drain is a coin flip: ask once. If the answer is still a tie, keep it.
        if extracted.get("ambiguous") and payload.answer_for != "category":
            draft.category = None
            draft.clarify = "water_or_sewage"

    if payload.manual_category in SPOKEN_CATEGORY:
        draft.category = payload.manual_category

    # A place that is not something an authority can act on is not saved: the user is asked again.
    if (
        cleaned
        and not answering_ward
        and not answering_privacy
        and draft.privacy_check is None
        and is_inside_private(cleaned)
    ):
        draft.privacy_check = "pending"  # "garbage in my office": ask whether it is public
    if extracted.get("landmark") and not draft.location.landmark and not draft.location_hint:
        kind = place_kind(extracted["landmark"], from_answer=False)  # "near my house"
        if kind:
            draft.location_hint = kind
        else:
            draft.location.landmark = extracted["landmark"]
            draft.location.source = "voice"

    # A short spoken answer to "Where is it?" is taken as the landmark itself.
    if (
        payload.answer_for == "location"
        and cleaned
        and not draft.location.landmark
        and not draft.location.has_valid_location()
    ):
        kind = place_kind(cleaned) or ("private" if is_inside_private(cleaned) else None)
        if kind == "private" and draft.privacy_check is None:
            draft.privacy_check = "pending"  # the answer was "my office": ask whether it is public
        elif kind:
            # "here", "I don't know", or "my office" after they said it is a public place
            draft.location_hint = "vague"
        else:
            draft.location.landmark = cleaned.strip(" ,.-")
            draft.location.source = "voice"

    if payload.manual_landmark and payload.manual_landmark.strip():
        draft.location.landmark = payload.manual_landmark.strip()
        draft.location.source = "manual"

    if payload.manual_area and payload.manual_area.strip():
        draft.location.area = payload.manual_area.strip()
        if draft.location.source == "none":
            draft.location.source = "manual"

    if payload.latitude is not None and payload.longitude is not None:
        draft.location.latitude = payload.latitude
        draft.location.longitude = payload.longitude
        draft.location.source = "gps"

    if draft.location.has_valid_location():
        draft.location_hint = None  # a usable place (or GPS) arrived: nothing left to explain
    # Counted before evaluate_draft so the spoken summary can mention it.
    draft.similar_count = count_similar(draft)
    return evaluate_draft(draft)


@app.post("/api/status/query")
async def status_query(payload: StatusQueryRequest):
    payload.transcript = payload.transcript[:MAX_TRANSCRIPT_CHARS]
    if is_list_query(payload.transcript):
        items = device_complaints(payload.reference_ids)
        return {
            "is_status_query": True,
            "is_list": True,
            "found": bool(items),
            "count": len(items),
            "spoken": spoken_list(items, payload.language),
        }
    if not is_status_query(payload.transcript):
        return {"is_status_query": False}
    item = find_complaint(payload.transcript, payload.reference_ids)
    if not item:
        return {
            "is_status_query": True,
            "found": False,
            "spoken": not_found_message(payload.language),
        }
    spoken = spoken_status(item, payload.language)
    offer = is_overdue(item)
    if offer:
        spoken = f"{spoken} {spoken_offer(item, payload.language)}"
    elif item.escalation:
        spoken = f"{spoken} {spoken_already_sent(item, payload.language)}"
    return {
        "is_status_query": True,
        "found": True,
        "reference_id": item.reference_id,
        "status": item.status,
        "escalation_offer": offer,
        "spoken": spoken,
    }


class EscalateRequest(BaseModel):
    language: LanguageCode = "en"
    # False when the user said no to the offer; nothing is recorded.
    approved: bool = True


@app.post("/api/complaints/{reference_id}/escalate")
async def escalate_complaint(reference_id: str, payload: EscalateRequest):
    item = get_complaint_by_id(reference_id)
    if not item:
        raise HTTPException(status_code=404, detail="Complaint reference ID not found.")
    if not payload.approved:
        return {"escalated": False, "spoken": declined_message(payload.language)}
    if get_escalation(item.reference_id):
        raise HTTPException(status_code=409, detail="Complaint was already escalated.")
    if not is_overdue(item):
        raise HTTPException(status_code=400, detail="Complaint is not eligible for escalation.")
    saved, spoken = escalate(item, payload.language)
    return {"escalated": True, "message": saved.message, "spoken": spoken}


@app.post("/api/complaints/confirm", response_model=ConfirmedComplaint)
async def confirm_complaint(payload: ConfirmRequest):
    draft = payload.draft.model_copy(deep=True)
    draft.ward_asked = True  # the ward question is optional, never a reason to refuse filing
    # Recounted here: the client's number is never trusted for ranking.
    draft.similar_count = count_similar(draft)
    evaluated = evaluate_draft(draft)
    if not evaluated.is_complete:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Complaint draft is incomplete.",
                "missing_fields": evaluated.missing_fields,
                "followup_question": evaluated.followup_question,
            },
        )
    photo_bytes = None
    if payload.photo:
        try:
            photo_bytes = decode_photo(payload.photo)
        except PhotoError as exc:
            raise HTTPException(status_code=400, detail={"message": str(exc), "field": "photo"})
    return save_complaint(evaluated, photo=photo_bytes)


@app.get("/api/complaints", response_model=list[ConfirmedComplaint])
async def get_recent_complaints(limit: int = 10, sort: str = "recent"):
    """Newest first by default. sort=priority gives a department work queue: most urgent first."""
    n = max(1, min(limit, MAX_LIST_LIMIT))
    if sort == "priority":
        # Rank everything open, then cut to the limit, so an urgent old complaint is not missed.
        items = [c for c in list_complaints(limit=MAX_LIST_LIMIT) if c.status != "RESOLVED"]
        items.sort(key=lambda c: (-c.priority.score, c.created_at))
        return items[:n]
    return list_complaints(limit=n)


@app.get("/api/complaints/{reference_id}/photo")
async def complaint_photo(reference_id: str):
    path = get_photo_path(reference_id)
    if not path:
        raise HTTPException(status_code=404, detail="No photo for this complaint.")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"},
    )


@app.get("/api/complaints/{reference_id}/resolution/photo")
async def resolution_photo(reference_id: str):
    path = get_resolution_photo_path(reference_id)
    if not path:
        raise HTTPException(status_code=404, detail="No after-repair photo for this complaint.")
    return FileResponse(
        path,
        media_type="image/jpeg",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=3600"},
    )


@app.get("/api/complaints/{reference_id}", response_model=ConfirmedComplaint)
async def track_complaint(reference_id: str):
    record = get_complaint_by_id(reference_id)
    if not record:
        raise HTTPException(status_code=404, detail="Complaint reference ID not found.")
    return record


@app.get("/api/departments")
async def get_departments():
    return {k: v.model_dump() for k, v in BENGALURU_DEPARTMENTS.items()}