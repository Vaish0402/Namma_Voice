from typing import Literal, Optional
from pydantic import BaseModel, Field
from nammavoice.departments import DepartmentInfo, lookup_department

LanguageCode = Literal["en", "kn", "hi"]


class LocationData(BaseModel):
    landmark: Optional[str] = None
    area: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    source: Literal["voice", "gps", "manual", "none"] = "none"

    def has_valid_location(self) -> bool:
        has_text = bool((self.landmark and self.landmark.strip()) or (self.area and self.area.strip()))
        has_coords = self.latitude is not None and self.longitude is not None
        return has_text or has_coords

    def display_text(self) -> str:
        parts = []
        if self.landmark:
            parts.append(self.landmark.strip())
        if self.area:
            parts.append(self.area.strip())
        if self.latitude is not None and self.longitude is not None:
            parts.append(f"GPS ({self.latitude:.5f}, {self.longitude:.5f})")
        return " • ".join(parts) if parts else "Not provided"


class ComplaintDraft(BaseModel):
    transcript: str = ""
    language: LanguageCode = "en"
    category: Optional[str] = None
    severity: Optional[Literal["low", "medium", "high"]] = None
    location: LocationData = Field(default_factory=LocationData)
    missing_fields: list[str] = Field(default_factory=list)
    followup_question: Optional[str] = None
    is_complete: bool = False
    is_noisy: bool = False
    department: DepartmentInfo = Field(default_factory=lambda: lookup_department(None))

FOLLOWUP_PROMPTS: dict[str, dict[LanguageCode, str]] = {
    "category": {
        "en": "What exact civic issue is this—water leak, pothole, garbage, streetlight, or power cut?",
        "kn": "ಇದು ಯಾವ ಸಮಸ್ಯೆ ಎಂದು ಸ್ಪಷ್ಟವಾಗಿ ಹೇಳಿ—ನೀರಿನ ಸೋರಿಕೆ, ರಸ್ತೆ ಗುಂಡಿ, ಕಸ, ಬೀದಿ ದೀಪ, ಅಥವಾ ವಿದ್ಯುತ್ ಕಡಿತ?",
        "hi": "यह कौन-सी समस्या है—पानी का रिसाव, गड्ढा, कचरा, स्ट्रीट लाइट, या बिजली कटौती?",
    },
    "location": {
        "en": "Where is this located? Share a nearby landmark, road name, or tap Use Current Location.",
        "kn": "ಈ ಸಮಸ್ಯೆ ಎಲ್ಲಿದೆ? ಹತ್ತಿರದ ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್, ರಸ್ತೆಯ ಹೆಸರು ಹೇಳಿ ಅಥವಾ 'ಪ್ರಸ್ತುತ ಸ್ಥಳ ಬಳಸಿ' ಒತ್ತಿ.",
        "hi": "यह समस्या कहाँ है? पास का कोई लैंडमार्क, सड़क का नाम बताएं या 'वर्तमान लोकेशन' चुनें।",
    },
    "severity": {
        "en": "How urgent is it—minor, moderate, or blocking traffic / dangerous?",
        "kn": "ಇದು ಎಷ್ಟು ತುರ್ತು—ಸಾಧಾರಣವೇ ಅಥವಾ ಸಂಚಾರಕ್ಕೆ ಅಡ್ಡಿ / ಅಪಾಯಕಾರಿಯಾಗಿದೆಯೇ?",
        "hi": "यह कितना गंभीर है—सामान्य है या ट्रैफ़िक रोक रहा है / खतरनाक है?",
    },
}

SEVERITY_KEYWORDS: dict[str, list[str]] = {
    "high": ["urgent", "danger", "dangerous", "accident", "flood", "blocking", "burst", "spark", "wire", "ಅಪಾಯ", "ತುರ್ತು", "खतरनाक", "तुरंत"],
    "low": ["minor", "small", "slight", "ಸಣ್ಣ", "छोटा", "कम"],
}


def infer_severity(text: str) -> Optional[Literal["low", "medium", "high"]]:
    lowered = text.lower()
    for kw in SEVERITY_KEYWORDS["high"]:
        if kw in lowered:
            return "high"
    for kw in SEVERITY_KEYWORDS["low"]:
        if kw in lowered:
            return "low"
    if any(w in lowered for w in ["leak", "pothole", "garbage", "overflow", "outage", "broken", "ಸೋರಿಕೆ", "ಗುಂಡಿ", "ಕಸ", "गड्ढा", "कचरा"]):
        return "medium"
    return None


def evaluate_draft(draft: ComplaintDraft) -> ComplaintDraft:
    missing: list[str] = []
    if not draft.category or draft.category == "unknown":
        missing.append("category")
    if not draft.location.has_valid_location():
        missing.append("location")
    if not draft.severity:
        inferred = infer_severity(draft.transcript)
        if inferred:
            draft.severity = inferred
        else:
            missing.append("severity")

    draft.missing_fields = missing
    draft.is_complete = len(missing) == 0
    draft.department = lookup_department(draft.category)

    if missing:
        first_missing = missing[0]
        lang = draft.language if draft.language in ("en", "kn", "hi") else "en"
        draft.followup_question = FOLLOWUP_PROMPTS[first_missing][lang]
    else:
        draft.followup_question = None

    return draft