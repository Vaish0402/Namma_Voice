from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from nammavoice.extractor import extract_complaint_fields

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="NammaVoice", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


class UnderstandRequest(BaseModel):
    text: str = Field(default="", description="Spoken or simulated transcript")
    lang: Literal["kn-IN", "hi-IN", "en-IN"] = Field(default="en-IN")


class UnderstandResponse(BaseModel):
    category: str
    landmark: str | None = None
    duration: str | None = None
    urgency: Literal["normal", "high"] = "normal"
    missing: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)


@app.get("/", response_class=HTMLResponse)
def index(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "index.html", {})


@app.get("/api/config")
def get_config() -> dict[str, bool | str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("GEMINI_MODEL", "").strip()
    llm_enabled = bool(api_key and api_key != "your_key_here")
    return {
        "llm": llm_enabled,
        "model_configured": bool(model_name and model_name != "your_model_name_here"),
    }


@app.post("/api/understand", response_model=UnderstandResponse)
def understand(payload: UnderstandRequest) -> UnderstandResponse:
    result = extract_complaint_fields(payload.text, payload.lang)
    return UnderstandResponse(**result)