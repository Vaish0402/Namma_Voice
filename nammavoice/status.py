# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
"""Voice status lookup: detect "what happened to my complaint?" and build a spoken answer."""
import re
from datetime import datetime, timezone
from typing import Optional

from nammavoice.followup import SPOKEN_CATEGORY, LanguageCode
from nammavoice.storage import (
    ConfirmedComplaint,
    Escalation,
    get_complaint_by_id,
    get_escalation,
    save_escalation,
)

ESCALATION_AFTER_DAYS = 7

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


MAX_DEVICE_REFS = 20


def find_complaint(
    transcript: str, reference_ids: Optional[list[str]] = None
) -> Optional[ConfirmedComplaint]:
    """A spoken reference ID wins, then this device's own complaints, newest first.

    The server has no accounts, so "mine" means the IDs the browser filed and sent along.
    There is deliberately no global "latest complaint" fallback: it could report
    someone else's complaint.
    """
    spoken = REF_PATTERN.search(transcript)
    candidates = ([spoken.group(0)] if spoken else []) + list(reference_ids or [])[:MAX_DEVICE_REFS]
    for ref in candidates:
        found = get_complaint_by_id(ref)
        if found:
            return found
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


# ---------- 7-day escalation ----------

OFFER: dict[LanguageCode, str] = {
    "en": "There has been no update for {days} days. Shall I send a reminder to {dept}? Say yes or no.",
    "kn": "{days} ದಿನಗಳಿಂದ ಯಾವುದೇ ಅಪ್ಡೇಟ್ ಇಲ್ಲ. {dept} ಗೆ ಜ್ಞಾಪನೆ ಕಳುಹಿಸಲೇ? ಹೌದು ಅಥವಾ ಇಲ್ಲ ಎಂದು ಹೇಳಿ.",
    "hi": "{days} दिन से कोई अपडेट नहीं है। क्या मैं {dept} को रिमाइंडर भेजूं? हाँ या नहीं बोलिए।",
}

SENT: dict[LanguageCode, str] = {
    "en": "Done. I sent a reminder to {dept}.",
    "kn": "ಆಯಿತು. {dept} ಗೆ ಜ್ಞಾಪನೆ ಕಳುಹಿಸಿದ್ದೇನೆ.",
    "hi": "हो गया। मैंने {dept} को रिमाइंडर भेज दिया है।",
}

ALREADY_SENT: dict[LanguageCode, str] = {
    "en": "A reminder was already sent to {dept} {when}.",
    "kn": "{dept} ಗೆ {when} ಜ್ಞಾಪನೆ ಈಗಾಗಲೇ ಕಳುಹಿಸಲಾಗಿದೆ.",
    "hi": "{dept} को {when} रिमाइंडर पहले ही भेजा जा चुका है।",
}

DECLINED: dict[LanguageCode, str] = {
    "en": "Okay, I will not send it.",
    "kn": "ಸರಿ, ಕಳುಹಿಸುವುದಿಲ್ಲ.",
    "hi": "ठीक है, मैं नहीं भेजूंगा।",
}

# The reminder text that is saved (and shown to the user) is always English: it is
# addressed to the department, not spoken to the resident.
ESCALATION_MESSAGE = (
    "Reminder: complaint {ref} ({category}, {place}) was registered {days} days ago "
    "and has had no update for {idle} days. Please review. Helpline: {helpline}."
)


def _parse(iso: str) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(iso)
    except ValueError:
        return None


def days_without_update(item: ConfirmedComplaint, now: Optional[datetime] = None) -> int:
    now = now or datetime.now(timezone.utc)
    stamps = [d for d in (_parse(e.at) for e in item.timeline) if d]
    last = max(stamps) if stamps else _parse(item.created_at)
    return max((now - last).days, 0) if last else 0


def is_overdue(item: ConfirmedComplaint, now: Optional[datetime] = None) -> bool:
    """Open, silent for 7+ days, and not escalated before."""
    return (
        item.status != "RESOLVED"
        and days_without_update(item, now) >= ESCALATION_AFTER_DAYS
        and get_escalation(item.reference_id) is None
    )


def spoken_offer(item: ConfirmedComplaint, lang: LanguageCode, now: Optional[datetime] = None) -> str:
    dept = SPOKEN_DEPT.get(item.department.agency_code, SPOKEN_DEPT_DEFAULT)[lang]
    return OFFER[lang].format(days=days_without_update(item, now), dept=dept)


def escalate(
    item: ConfirmedComplaint, lang: LanguageCode, now: Optional[datetime] = None
) -> tuple[Escalation, str]:
    """Record the approved reminder. Returns it and the spoken confirmation."""
    now = now or datetime.now(timezone.utc)
    created = _parse(item.created_at)
    cat = SPOKEN_CATEGORY.get(item.category, {}).get("en", item.category.replace("_", " "))
    message = ESCALATION_MESSAGE.format(
        ref=item.reference_id,
        category=cat,
        place=item.location.display_text(),
        days=max((now - created).days, 0) if created else 0,
        idle=days_without_update(item, now),
        helpline=item.department.helpline,
    )
    saved = save_escalation(item.reference_id, message)
    dept = SPOKEN_DEPT.get(item.department.agency_code, SPOKEN_DEPT_DEFAULT)[lang]
    return saved, SENT[lang].format(dept=dept)


def declined_message(lang: LanguageCode) -> str:
    return DECLINED[lang]


def spoken_already_sent(
    item: ConfirmedComplaint, lang: LanguageCode, now: Optional[datetime] = None
) -> str:
    """Said when the complaint already has a reminder, so the user is not left guessing."""
    dept = SPOKEN_DEPT.get(item.department.agency_code, SPOKEN_DEPT_DEFAULT)[lang]
    sent_at = item.escalation.created_at if item.escalation else item.created_at
    when = _when(sent_at, lang, now or datetime.now(timezone.utc))
    return ALREADY_SENT[lang].format(dept=dept, when=when)


# ---------- "Read my complaints" ----------

LIST_PHRASES: list[str] = [
    # English
    "my complaints", "my reports", "all complaints", "list complaints", "read complaints",
    "complaint history", "show history", "open history",
    # Hindi
    "मेरी शिकायतें", "मेरी शिकायतों", "सभी शिकायतें", "शिकायतें पढ़", "meri shikayatein",
    "meri shikayaten", "shikayatein",
    # Kannada
    "ನನ್ನ ದೂರುಗಳು", "ಎಲ್ಲಾ ದೂರುಗಳು", "ದೂರುಗಳನ್ನು ಓದಿ", "nanna doorugalu", "doorugalu",
]
MAX_LIST_WORDS = 8
MAX_READ_ALOUD = 3

# Short status words that read naturally in a list ("Water leak, today, in progress").
LIST_STATUS: dict[str, dict[LanguageCode, str]] = {
    "REGISTERED": {"en": "registered", "kn": "ನೋಂದಾಯಿತ", "hi": "दर्ज"},
    "ACKNOWLEDGED": {"en": "acknowledged", "kn": "ಸ್ವೀಕೃತ", "hi": "स्वीकृत"},
    "IN_PROGRESS": {"en": "in progress", "kn": "ಕೆಲಸ ನಡೆಯುತ್ತಿದೆ", "hi": "काम जारी"},
    "RESOLVED": {"en": "resolved", "kn": "ಪರಿಹಾರ", "hi": "समाधान हो गया"},
}
LIST_INTRO_ONE: dict[LanguageCode, str] = {
    "en": "You have 1 complaint.",
    "kn": "ನಿಮ್ಮ ಬಳಿ 1 ದೂರು ಇದೆ.",
    "hi": "आपकी 1 शिकायत है।",
}
LIST_INTRO_MANY: dict[LanguageCode, str] = {
    "en": "You have {n} complaints.",
    "kn": "ನಿಮ್ಮ ಬಳಿ {n} ದೂರುಗಳಿವೆ.",
    "hi": "आपकी {n} शिकायतें हैं।",
}
LIST_MORE: dict[LanguageCode, str] = {
    "en": "The rest are in the History tab.",
    "kn": "ಉಳಿದವು ಹಿಸ್ಟರಿ ಟ್ಯಾಬ್‌ನಲ್ಲಿವೆ.",
    "hi": "बाकी हिस्ट्री टैब में हैं।",
}
LIST_EMPTY: dict[LanguageCode, str] = {
    "en": "You have not filed any complaints from this device yet. Tell me your problem and I will file one.",
    "kn": "ಈ ಸಾಧನದಿಂದ ನೀವು ಇನ್ನೂ ಯಾವುದೇ ದೂರು ನೀಡಿಲ್ಲ. ನಿಮ್ಮ ಸಮಸ್ಯೆ ಹೇಳಿ, ನಾನು ದೂರು ದಾಖಲಿಸುತ್ತೇನೆ.",
    "hi": "आपने इस डिवाइस से अभी तक कोई शिकायत दर्ज नहीं की है। अपनी समस्या बताइए, मैं शिकायत दर्ज कर दूंगा।",
}


def is_list_query(transcript: str) -> bool:
    text = transcript.lower()
    if len(text.split()) > MAX_LIST_WORDS:
        return False
    return any(p in text for p in LIST_PHRASES)


def device_complaints(reference_ids: Optional[list[str]]) -> list[ConfirmedComplaint]:
    """This device's complaints, newest first. Unknown IDs and duplicates are skipped."""
    seen: set[str] = set()
    items: list[ConfirmedComplaint] = []
    for ref in list(reference_ids or [])[:MAX_DEVICE_REFS]:
        item = get_complaint_by_id(ref)
        if item and item.reference_id not in seen:
            seen.add(item.reference_id)
            items.append(item)
    items.sort(key=lambda i: i.created_at, reverse=True)
    return items


def spoken_list(
    items: list[ConfirmedComplaint], lang: LanguageCode, now: Optional[datetime] = None
) -> str:
    if not items:
        return LIST_EMPTY[lang]
    now = now or datetime.now(timezone.utc)
    intro = (
        LIST_INTRO_ONE[lang] if len(items) == 1 else LIST_INTRO_MANY[lang].format(n=len(items))
    )
    lines = []
    for item in items[:MAX_READ_ALOUD]:
        cat = SPOKEN_CATEGORY.get(item.category)
        category = cat[lang] if cat else item.category.replace("_", " ")
        status = LIST_STATUS.get(item.status, LIST_STATUS["REGISTERED"])[lang]
        lines.append(f"{category}, {_when(item.created_at, lang, now)}, {status}.")
    more = f" {LIST_MORE[lang]}" if len(items) > MAX_READ_ALOUD else ""
    return f"{intro} {' '.join(lines)}{more}"
