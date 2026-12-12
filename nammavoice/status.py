# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
"""Voice status lookup: detect "what happened to my complaint?" and build a spoken answer."""
import re
from datetime import datetime, timezone
from typing import Optional

from nammavoice.followup import SPOKEN_CATEGORY, LanguageCode
from nammavoice.storage import ConfirmedComplaint, get_complaint_by_id, list_complaints

# Phrases that signal a status question. Matched on lowercased text, any language.
STATUS_PHRASES: list[str] = [
    # English
    "status", "what happened", "any update", "update on", "has it been", "is it fixed",
    "resolved yet",
    # Hindi
    "स्थिति", "स्टेटस", "क्या हुआ", "अपडेट", "kya hua",
    # Kannada
    "ಸ್ಥಿತಿ", "ಸ್ಟೇಟಸ್", "ಏನಾಯಿತು", "ಅಪ್ಡೇಟ್", "enaytu", "enaaytu", "yenaytu",
]

REF_PATTERN = re.compile(r"NV-BLR-[A-Z]+-\d{8}-[A-Z0-9]{4}", re.IGNORECASE)

STATUS_WORDS: dict[str, dict[LanguageCode, str]] = {
    "REGISTERED": {"en": "registered", "kn": "ನೋಂದಾಯಿಸಲಾಗಿದೆ", "hi": "दर्ज हो गई है"},
    "ACKNOWLEDGED": {"en": "acknowledged by the department", "kn": "ಇಲಾಖೆ ಸ್ವೀಕರಿಸಿದೆ", "hi": "विभाग ने स्वीकार कर ली है"},
    "IN_PROGRESS": {"en": "in progress", "kn": "ಕೆಲಸ ನಡೆಯುತ್ತಿದೆ", "hi": "पर काम चल रहा है"},
    "RESOLVED": {"en": "resolved", "kn": "ಪರಿಹರಿಸಲಾಗಿದೆ", "hi": "का समाधान हो गया है"},
}

NOT_FOUND: dict[LanguageCode, str] = {
    "en": "I could not find any complaint. Tell me your problem and I will file one.",
    "kn": "ಯಾವುದೇ ದೂರು ಸಿಗಲಿಲ್ಲ. ನಿಮ್ಮ ಸಮಸ್ಯೆ ಹೇಳಿ, ನಾನು ದೂರು ದಾಖಲಿಸುತ್ತೇನೆ.",
    "hi": "मुझे कोई शिकायत नहीं मिली। अपनी समस्या बताइए, मैं शिकायत दर्ज कर दूंगा।",
}

# {category} {when} {status} {dept}
ANSWER: dict[LanguageCode, str] = {
    "en": "Your {category} complaint from {when} is {status}. It is with {dept}.",
    "kn": "{when} ನೀವು ಸಲ್ಲಿಸಿದ {category} ದೂರು: {status}. ಇದು {dept} ಬಳಿ ಇದೆ.",
    "hi": "{when} की आपकी {category} शिकायत {status}। यह {dept} के पास है।",
}

WHEN: dict[LanguageCode, dict[str, str]] = {
    "en": {"today": "today", "yesterday": "yesterday", "days": "{n} days ago"},
    "kn": {"today": "ಇಂದು", "yesterday": "ನಿನ್ನೆ", "days": "{n} ದಿನಗಳ ಹಿಂದೆ"},
    "hi": {"today": "आज", "yesterday": "कल", "days": "{n} दिन पहले"},
}

SPOKEN_DEPT: dict[str, dict[LanguageCode, str]] = {
    "BWSSB": {"en": "the water board", "kn": "ನೀರು ಸರಬರಾಜು ಮಂಡಳಿ", "hi": "जल बोर्ड"},
    "BESCOM": {"en": "the electricity company", "kn": "ವಿದ್ಯುತ್ ಕಂಪನಿ", "hi": "बिजली कंपनी"},
    "BTP": {"en": "the traffic police", "kn": "ಸಂಚಾರ ಪೊಲೀಸ್", "hi": "ट्रैफ़िक पुलिस"},
}
SPOKEN_DEPT_DEFAULT: dict[LanguageCode, str] = {
    "en": "the city corporation",
    "kn": "ನಗರ ಪಾಲಿಕೆ",
    "hi": "नगर निगम",
}


def is_status_query(transcript: str) -> bool:
    text = transcript.lower()
    return bool(REF_PATTERN.search(transcript)) or any(p in text for p in STATUS_PHRASES)


def find_complaint(
    transcript: str, reference_id: Optional[str] = None
) -> Optional[ConfirmedComplaint]:
    """A spoken reference ID wins, then the ID this browser just filed, then the latest real one."""
    spoken = REF_PATTERN.search(transcript)
    for ref in (spoken.group(0) if spoken else None, reference_id):
        if ref:
            found = get_complaint_by_id(ref)
            if found:
                return found
    for item in list_complaints(limit=50):
        if not item.is_sample:
            return item
    return None


def _when(created_at: str, lang: LanguageCode, now: datetime) -> str:
    words = WHEN[lang]
    try:
        days = (now - datetime.fromisoformat(created_at)).days
    except ValueError:
        days = 0
    if days <= 0:
        return words["today"]
    if days == 1:
        return words["yesterday"]
    return words["days"].format(n=days)


def spoken_status(
    item: ConfirmedComplaint, lang: LanguageCode, now: Optional[datetime] = None
) -> str:
    now = now or datetime.now(timezone.utc)
    cat = SPOKEN_CATEGORY.get(item.category)
    category = cat[lang] if cat else item.category.replace("_", " ")
    dept = SPOKEN_DEPT.get(item.department.agency_code, SPOKEN_DEPT_DEFAULT)[lang]
    status = STATUS_WORDS.get(item.status, STATUS_WORDS["REGISTERED"])[lang]
    return ANSWER[lang].format(
        category=category, when=_when(item.created_at, lang, now), status=status, dept=dept
    )


def not_found_message(lang: LanguageCode) -> str:
    return NOT_FOUND[lang]
