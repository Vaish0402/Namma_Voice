import os
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from nammavoice.departments import BENGALURU_DEPARTMENTS
from nammavoice.extractor import extract_complaint_fields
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
    init_db,
    list_complaints,
    save_complaint,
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


class ConfirmRequest(BaseModel):
    draft: ComplaintDraft


def has_ai_key() -> bool:
    return bool(
        os.getenv("OPENAI_API_KEY")
        or os.getenv("GEMINI_API_KEY")
        or os.getenv("GROQ_API_KEY")
    )


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"ai_enabled": has_ai_key()},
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
    return extract_complaint_fields(payload.transcript, lang=locale)


@app.post("/api/understand")
async def understand_endpoint(payload: UnderstandRequest):
    return extract_complaint_fields(payload.text, lang=payload.lang)


@app.post("/api/analyze", response_model=ComplaintDraft)
async def analyze_complaint(payload: AnalyzeRequest):
    cleaned = payload.transcript.strip()
    locale = LOCALE_MAP.get(payload.language, "en-IN")
    extracted = extract_complaint_fields(cleaned, lang=locale) if cleaned else {}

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

    # A location answer ("MG Road") must not change an already known category.
    keep_category = payload.answer_for == "location" and bool(draft.category)
    if (
        extracted.get("category")
        and extracted["category"] != "unknown"
        and not keep_category
    ):
        draft.category = extracted["category"]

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

    return evaluate_draft(draft)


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
    return list_complaints(limit=limit)


@app.get("/api/complaints/{reference_id}", response_model=ConfirmedComplaint)
async def track_complaint(reference_id: str):
    record = get_complaint_by_id(reference_id)
    if not record:
        raise HTTPException(status_code=404, detail="Complaint reference ID not found.")
    return record


@app.get("/api/departments")
async def get_departments():
    return {k: v.model_dump() for k, v in BENGALURU_DEPARTMENTS.items()}