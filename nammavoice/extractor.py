from __future__ import annotations

import re
from typing import Literal

Category = Literal["water_leak", "pothole", "garbage", "sewage", "streetlight", "unknown"]

CATEGORY_KEYWORDS: dict[Category, list[str]] = {
    "water_leak": [
        "water", "leak", "leaking", "pipe", "burst", "tap", "supply",
        "neeru", "paani", "pani", "nal", "nala",
        "ನೀರು", "ಲೀಕ್", "ಪೈಪ್", "पानी", "लीक", "पाइप",
    ],
    "pothole": [
        "pothole", "pit", "road", "crater", "asphalt", "bump",
        "gundi", "raste", "sadak", "gaddha", "khadda",
        "ಗುಂಡಿ", "ರಸ್ತೆ", "गड्ढा", "सड़क",
    ],
    "garbage": [
        "garbage", "trash", "rubbish", "dump", "waste", "bin", "smell", "stink",
        "kasa", "kachra", "kachara", "kooda", "kuda",
        "ಕಸ", "ಕೊಳೆ", "कचरा", "कूड़ा",
    ],
    "sewage": [
        "sewage", "drain", "drainage", "overflow", "manhole", "gutter",
        "chokdi", "naali", "nala", "malina", "gatar",
        "ಚರಂಡಿ", "ಒಳಚರಂಡಿ", "नाली", "सीवर", "गटर",
    ],
    "streetlight": [
        "streetlight", "street light", "light", "lamp", "pole", "dark", "bulb",
        "dipa", "deepa", "laite", "batti", "andhera",
        "ದೀಪ", "ಲೈಟ್", "ಕತ್ತಲು", "बत्ती", "लाइट", "अंधेरा",
    ],
}

LANDMARK_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b([a-zA-Z\u0900-\u097F\u0C80-\u0CFF\s]{2,35}?)\s+(?:hattira|hatra|pakka|ke paas|ke pas|samip|samipa)\b", re.IGNORECASE),
    re.compile(r"\b(?:near|beside|opposite|next to|around|at)\s+(?:the\s+)?([a-zA-Z0-9\u0900-\u097F\u0C80-\u0CFF\s-]{2,35})", re.IGNORECASE),
    re.compile(r"([a-zA-Z\u0900-\u097F\u0C80-\u0CFF\s]{2,30}?)\s+(?:ಬಳಿ|ಹತ್ತಿರ|ಪಕ್ಕದಲ್ಲಿ|के पास|के करीब)", re.IGNORECASE),
]

DURATION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(\d+\s*(?:day|days|week|weeks|month|months|hour|hours|dina|din|vaara|hafta|mahine))\b", re.IGNORECASE),
    re.compile(r"\b(since\s+(?:yesterday|morning|monday|tuesday|wednesday|thursday|friday|saturday|sunday|last week))\b", re.IGNORECASE),
    re.compile(r"(\d+\s*(?:ದಿನ|ದಿನಗಳಿಂದ|ವಾರ|दिन|दिनों|हफ्ते))", re.IGNORECASE),
]

URGENCY_HIGH_TOKENS: list[str] = [
    "urgent", "emergency", "dangerous", "accident", "flood", "flooding", "overflowing",
    "tumba", "bahut", "bohot", "very", "jasti", "zyada", "khatarnak",
    "ತುಂಬಾ", "ಜಾಸ್ತಿ", "ಅಪಾಯ", "बहुत", "ज्यादा", "खतरनाक",
]


def extract_complaint_fields(text: str, lang: str = "en-IN") -> dict:
    cleaned = " ".join((text or "").strip().split())
    if not cleaned:
        return {
            "category": "unknown",
            "landmark": None,
            "duration": None,
            "urgency": "normal",
            "missing": ["category", "landmark"],
            "confidence": 0.0,
        }

    lowered = cleaned.lower()

    scores: dict[Category, int] = {
        "water_leak": 0,
        "pothole": 0,
        "garbage": 0,
        "sewage": 0,
        "streetlight": 0,
    }
    matched_hits = 0

    for cat, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if re.search(rf"(?<!\w){re.escape(kw.lower())}(?!\w)", lowered) or kw.lower() in lowered:
                scores[cat] += 1
                matched_hits += 1

    best_cat: Category = "unknown"
    best_score = max(scores.values())
    # Equal evidence for a water pipe and a drain ("water overflow", "nala"): ask, don't guess.
    tied = {cat for cat, sc in scores.items() if sc == best_score} if best_score > 0 else set()
    ambiguous = {"water_leak", "sewage"} <= tied
    if best_score > 0:
        for cat, sc in scores.items():
            if sc == best_score:
                best_cat = cat
                break

    landmark: str | None = None
    for pat in LANDMARK_PATTERNS:
        m = pat.search(cleaned)
        if m:
            candidate = m.group(1).strip(" ,.-")
            # Avoid grabbing leading filler words like "Namma street alli" whole if possible
            candidate = re.sub(r"^(?:namma|hamara|our|this|that)\s+", "", candidate, flags=re.IGNORECASE).strip()
            if len(candidate) >= 2:
                landmark = candidate
                break

    duration: str | None = None
    for pat in DURATION_PATTERNS:
        m = pat.search(cleaned)
        if m:
            duration = m.group(1).strip()
            break

    urgency = "normal"
    for tok in URGENCY_HIGH_TOKENS:
        if re.search(rf"(?<!\w){re.escape(tok.lower())}(?!\w)", lowered) or tok.lower() in lowered:
            urgency = "high"
            break

    missing: list[str] = []
    if best_cat == "unknown":
        missing.append("category")
    if not landmark:
        missing.append("landmark")

    if best_cat == "unknown":
        confidence = 0.15
    else:
        confidence = min(0.95, round(0.45 + 0.15 * min(best_score, 2) + (0.15 if landmark else 0.0) + (0.05 if duration else 0.0), 2))

    return {
        "category": best_cat,
        "landmark": landmark,
        "duration": duration,
        "urgency": urgency,
        "missing": missing,
        "confidence": confidence,
        "ambiguous": ambiguous,
    }