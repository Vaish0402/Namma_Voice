import os
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from nammavoice.departments import BENGALURU_DEPARTMENTS
from nammavoice.extractor import extract_complaint_fields
from nammavoice.followup import ComplaintDraft, LanguageCode, evaluate_draft

app = FastAPI(title="NammaVoice — Bengaluru Civic Voice Assistant")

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


class AnalyzeRequest(BaseModel):
    transcript: str = ""
    language: LanguageCode = "en"
    existing_draft: Optional[ComplaintDraft] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    manual_landmark: Optional[str] = None
    manual_area: Optional[str] = None

class UnderstandRequest(BaseModel):
    text: str
    lang: str = "en-IN"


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

    draft.is_noisy = bool(extracted.get("is_noisy", False))

    if extracted.get("category") and extracted["category"] != "unknown":
        draft.category = extracted["category"]

    if extracted.get("landmark") and not draft.location.landmark:
        draft.location.landmark = extracted["landmark"]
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

@app.post("/api/understand")
async def understand_endpoint(payload: UnderstandRequest):
    return extract_complaint_fields(payload.text, lang=payload.lang)


@app.get("/api/departments")
async def get_departments():
    return {k: v.model_dump() for k, v in BENGALURU_DEPARTMENTS.items()}