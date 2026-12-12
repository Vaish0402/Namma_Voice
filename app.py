import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from nammavoice.departments import BENGALURU_DEPARTMENTS
from nammavoice.duplicates import count_similar
from nammavoice.extractor import looks_unsupported
from nammavoice.llm import LOW_CONFIDENCE, extract_best, llm_enabled
from nammavoice.followup import (
    SPOKEN_CATEGORY,
    ComplaintDraft,
    LanguageCode,
    LocationData,
    evaluate_draft,
)
from nammavoice.storage import (
    ConfirmedComplaint,
    get_complaint_by_id,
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


class ExtractRequest(BaseModel):
    transcript: str
    language: LanguageCode = "en"


class UnderstandRequest(BaseModel):
    text: str
    lang: str = "en-IN"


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


def has_ai_key() -> bool:
    return llm_enabled()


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
        context={"ai_enabled": has_ai_key(), "asset_version": asset_version()},
    )


@app.get("/api/config")
async def get_config():
    ai_enabled = has_ai_key()
    return {
        "llm": ai_enabled,
        "ai_enabled": ai_enabled,
        "mode": "ai" if ai_enabled else "basic",
        "banner": "AI extraction enabled" if ai_enabled else "AI key not set, using basic mode",
        "supported_languages": ["kn", "hi", "en"],
    }


@app.post("/api/extract")
async def extract_endpoint(payload: ExtractRequest):
    locale = LOCALE_MAP.get(payload.language, "en-IN")
    return await extract_best(payload.transcript, lang=locale)


@app.post("/api/understand")
async def understand_endpoint(payload: UnderstandRequest):
    return await extract_best(payload.text, lang=payload.lang)


@app.post("/api/analyze", response_model=ComplaintDraft)
async def analyze_complaint(payload: AnalyzeRequest):
    cleaned = payload.transcript.strip()[:MAX_TRANSCRIPT_CHARS]
    locale = LOCALE_MAP.get(payload.language, "en-IN")
    extracted = (
        await extract_best(cleaned, lang=locale, focus=payload.answer_for) if cleaned else {}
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

    draft.needs_confirmation = False  # set again below only if this turn is uncertain
    draft.clarify = None  # likewise: only set when this turn fits two categories equally
    if payload.correcting == "location":
        draft.location = LocationData()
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

    if extracted.get("landmark") and not draft.location.landmark:
        draft.location.landmark = extracted["landmark"]
        draft.location.source = "voice"

    # A short spoken answer to "Where is it?" is taken as the landmark itself.
    if (
        payload.answer_for == "location"
        and cleaned
        and not draft.location.landmark
        and not draft.location.has_valid_location()
    ):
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
    evaluated = evaluate_draft(payload.draft.model_copy(deep=True))
    if not evaluated.is_complete:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Complaint draft is incomplete.",
                "missing_fields": evaluated.missing_fields,
                "followup_question": evaluated.followup_question,
            },
        )
    return save_complaint(evaluated)


@app.get("/api/complaints", response_model=list[ConfirmedComplaint])
async def get_recent_complaints(limit: int = 10):
    return list_complaints(limit=max(1, min(limit, MAX_LIST_LIMIT)))


@app.get("/api/complaints/{reference_id}", response_model=ConfirmedComplaint)
async def track_complaint(reference_id: str):
    record = get_complaint_by_id(reference_id)
    if not record:
        raise HTTPException(status_code=404, detail="Complaint reference ID not found.")
    return record


@app.get("/api/departments")
async def get_departments():
    return {k: v.model_dump() for k, v in BENGALURU_DEPARTMENTS.items()}