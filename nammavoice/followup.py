from typing import Literal, Optional
from pydantic import BaseModel, Field
from nammavoice.departments import DepartmentInfo, lookup_department
from nammavoice.priority import Priority, compute_priority
from nammavoice.zones import resolve_zone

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
    # Heard clearly, but it is not one of the problems the app handles.
    unsupported: bool = False
    spoken_summary: Optional[str] = None
    # How the last utterance was understood, and whether to double-check it with the user.
    extraction_source: Literal["llm", "rules"] = "rules"
    confidence: Optional[float] = None
    needs_confirmation: bool = False
    # Other open complaints of the same kind at the same place (set by the server).
    similar_count: int = 0
    # Set when the words fit two categories equally; the next question tells them apart.
    clarify: Optional[Literal["water_or_sewage"]] = None
    department: DepartmentInfo = Field(default_factory=lambda: lookup_department(None))
    priority: Priority = Field(default_factory=Priority)

FOLLOWUP_PROMPTS: dict[str, dict[LanguageCode, str]] = {
    "category": {
        "en": "Sorry, what is the problem? Say water leak, pothole, garbage, sewage or streetlight.",
        "kn": "ಕ್ಷಮಿಸಿ, ಏನು ಸಮಸ್ಯೆ? ನೀರು, ಗುಂಡಿ, ಕಸ, ಚರಂಡಿ ಅಥವಾ ದೀಪ ಎಂದು ಹೇಳಿ.",
        "hi": "माफ़ कीजिए, क्या समस्या है? पानी, गड्ढा, कचरा, सीवर या स्ट्रीट लाइट बोलिए।",
    },
    "location": {
        "en": "Where is it? Say a nearby landmark, or tap Use My Location.",
        "kn": "ಎಲ್ಲಿದೆ? ಹತ್ತಿರದ ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್ ಹೇಳಿ, ಅಥವಾ 'ನನ್ನ ಸ್ಥಳ' ಒತ್ತಿ.",
        "hi": "यह कहाँ है? पास का कोई लैंडमार्क बोलिए, या 'मेरी लोकेशन' दबाइए।",
    },
}

CLARIFY_PROMPTS: dict[str, dict[LanguageCode, str]] = {
    "water_or_sewage": {
        "en": "Is it a leaking water pipe, or a drain or sewage problem? Say pipe or drain.",
        "kn": "ಇದು ನೀರಿನ ಪೈಪ್ ಸೋರಿಕೆಯೇ, ಅಥವಾ ಚರಂಡಿ ಸಮಸ್ಯೆಯೇ? ಪೈಪ್ ಅಥವಾ ಚರಂಡಿ ಎಂದು ಹೇಳಿ.",
        "hi": "क्या यह पानी की पाइप का रिसाव है, या नाली और सीवर की समस्या? पाइप या नाली बोलिए।",
    },
}

SPOKEN_CATEGORY: dict[str, dict[LanguageCode, str]] = {
    "water_leak": {"en": "Water leak", "kn": "ನೀರಿನ ಸೋರಿಕೆ", "hi": "पानी का रिसाव"},
    "pothole": {"en": "Pothole", "kn": "ರಸ್ತೆ ಗುಂಡಿ", "hi": "सड़क का गड्ढा"},
    "garbage": {"en": "Garbage problem", "kn": "ಕಸದ ಸಮಸ್ಯೆ", "hi": "कचरे की समस्या"},
    "sewage": {"en": "Sewage problem", "kn": "ಚರಂಡಿ ಸಮಸ್ಯೆ", "hi": "सीवर की समस्या"},
    "streetlight": {"en": "Streetlight problem", "kn": "ಬೀದಿ ದೀಪದ ಸಮಸ್ಯೆ", "hi": "स्ट्रीट लाइट की समस्या"},
    "power_outage": {"en": "Power cut", "kn": "ವಿದ್ಯುತ್ ಕಡಿತ", "hi": "बिजली कटौती"},
    "drainage": {"en": "Drain problem", "kn": "ಚರಂಡಿ ಸಮಸ್ಯೆ", "hi": "नाली की समस्या"},
    "traffic_signal": {"en": "Traffic signal problem", "kn": "ಸಿಗ್ನಲ್ ಸಮಸ್ಯೆ", "hi": "सिग्नल की समस्या"},
}

SPOKEN_DEPARTMENT: dict[str, dict[LanguageCode, str]] = {
    "BWSSB": {"en": "the water board", "kn": "ನೀರು ಸರಬರಾಜು ಮಂಡಳಿ", "hi": "जल बोर्ड"},
    "BESCOM": {"en": "the electricity company", "kn": "ವಿದ್ಯುತ್ ಕಂಪನಿ", "hi": "बिजली कंपनी"},
    "BTP": {"en": "the traffic police", "kn": "ಸಂಚಾರ ಪೊಲೀಸ್", "hi": "ट्रैफ़िक पुलिस"},
}
SPOKEN_ZONE_CORPORATION: dict[LanguageCode, str] = {
    "en": "the {zone} city corporation",
    "kn": "{zone} ನಗರ ಪಾಲಿಕೆ",
    "hi": "{zone} नगर निगम",
}
URGENT_NOTE: dict[LanguageCode, str] = {
    "en": " This is marked urgent.",
    "kn": " ಇದನ್ನು ತುರ್ತು ಎಂದು ಗುರುತಿಸಲಾಗಿದೆ.",
    "hi": " इसे अत्यावश्यक चिह्नित किया गया है।",
}
SPOKEN_DEPARTMENT_DEFAULT: dict[LanguageCode, str] = {
    "en": "the city corporation",
    "kn": "ನಗರ ಪಾಲಿಕೆ",
    "hi": "नगर निगम",
}

SUMMARY_TEMPLATES: dict[LanguageCode, str] = {
    "en": "{category} {place}. This goes to {dept}.{similar} Shall I submit it?",
    "kn": "{place} {category}. ಇದು {dept} ಗೆ ಹೋಗುತ್ತದೆ.{similar} ಸಲ್ಲಿಸಲೇ?",
    "hi": "{place} {category}। यह {dept} को जाएगा।{similar} जमा करूँ?",
}
SIMILAR_ONE: dict[LanguageCode, str] = {
    "en": " 1 other person has reported this nearby.",
    "kn": " ಹತ್ತಿರದಲ್ಲಿ ಇನ್ನೊಬ್ಬರು ಇದನ್ನು ವರದಿ ಮಾಡಿದ್ದಾರೆ.",
    "hi": " पास में 1 और व्यक्ति ने इसकी शिकायत की है।",
}
SIMILAR_MANY: dict[LanguageCode, str] = {
    "en": " {n} others have reported this nearby.",
    "kn": " ಹತ್ತಿರದಲ್ಲಿ ಇನ್ನೂ {n} ಜನ ಇದನ್ನು ವರದಿ ಮಾಡಿದ್ದಾರೆ.",
    "hi": " पास में {n} और लोगों ने इसकी शिकायत की है।",
}
PLACE_TEMPLATES: dict[LanguageCode, str] = {
    "en": "near {x}",
    "kn": "{x} ಹತ್ತಿರ",
    "hi": "{x} के पास",
}
PLACE_GPS: dict[LanguageCode, str] = {
    "en": "at your location",
    "kn": "ನಿಮ್ಮ ಸ್ಥಳದಲ್ಲಿ",
    "hi": "आपकी लोकेशन पर",
}


def build_spoken_summary(draft: "ComplaintDraft") -> str:
    lang: LanguageCode = draft.language if draft.language in ("en", "kn", "hi") else "en"
    cat_names = SPOKEN_CATEGORY.get(draft.category or "")
    category = cat_names[lang] if cat_names else (draft.category or "").replace("_", " ")
    dept_names = SPOKEN_DEPARTMENT.get(draft.department.agency_code, SPOKEN_DEPARTMENT_DEFAULT)
    dept_text = dept_names[lang]
    if draft.department.zone and draft.department.agency_code not in SPOKEN_DEPARTMENT:
        dept_text = SPOKEN_ZONE_CORPORATION[lang].format(zone=draft.department.zone)
    place_text = (draft.location.landmark or draft.location.area or "").strip()
    if place_text:
        place = PLACE_TEMPLATES[lang].format(x=place_text)
    else:
        place = PLACE_GPS[lang]
    n = draft.similar_count
    similar = "" if n <= 0 else SIMILAR_ONE[lang] if n == 1 else SIMILAR_MANY[lang].format(n=n)
    if draft.priority.level == "critical":
        similar += URGENT_NOTE[lang]
    return SUMMARY_TEMPLATES[lang].format(
        category=category, place=place, dept=dept_text, similar=similar
    )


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
        draft.severity = inferred or "medium"

    draft.missing_fields = missing
    draft.is_complete = len(missing) == 0
    loc = draft.location
    draft.department = lookup_department(
        draft.category, resolve_zone(loc.landmark, loc.area, loc.latitude, loc.longitude)
    )
    draft.priority = compute_priority(
        draft.category,
        draft.severity,
        draft.transcript,
        similar_count=draft.similar_count,
        sla_hours=draft.department.sla_hours,
    )

    if missing:
        first_missing = missing[0]
        lang = draft.language if draft.language in ("en", "kn", "hi") else "en"
        if first_missing == "category" and draft.clarify in CLARIFY_PROMPTS:
            draft.followup_question = CLARIFY_PROMPTS[draft.clarify][lang]
        else:
            draft.followup_question = FOLLOWUP_PROMPTS[first_missing][lang]
        draft.spoken_summary = None
    else:
        draft.followup_question = None
        draft.spoken_summary = build_spoken_summary(draft)

    return draft