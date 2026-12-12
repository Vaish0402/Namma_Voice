"""Priority score (0-100) used to order a department's work queue.

Explainable by design: the score is a sum of named parts and every part that applied is returned
as a reason code, so the interface can say *why* a complaint ranks where it does. Weights are
prototype defaults, not tuned against real data.

Parts: how hazardous the category is, the urgency level, danger words in what the user said
(school, hospital, accident...), how many other people reported the same thing, and how far past
its service target the complaint is. A resolved complaint scores 0.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field

# Safety risk of leaving each problem alone.
CATEGORY_HAZARD: dict[str, int] = {
    "power_outage": 35,
    "traffic_signal": 35,
    "pothole": 30,
    "sewage": 30,
    "water_leak": 25,
    "drainage": 25,
    "streetlight": 15,
    "garbage": 15,
}
DEFAULT_HAZARD = 15

URGENCY_POINTS = {"high": 30, "medium": 15, "low": 0}

# Words that mean people may get hurt or many are affected, in English, Kannada and Hindi.
# English words that already raise urgency in followup.SEVERITY_KEYWORDS (accident, flood, burst,
# spark, wire, blocking) are left out here so they are not counted twice.
DANGER_WORDS = [
    "manhole", "school", "hospital", "child", "elderly", "fire", "ambulance",
    "ಶಾಲೆ", "ಆಸ್ಪತ್ರೆ", "ಅಪಘಾತ", "ಮಕ್ಕಳು", "ಬೆಂಕಿ", "ಪ್ರವಾಹ",
    "स्कूल", "अस्पताल", "दुर्घटना", "बच्चे", "आग", "बाढ़",
]
DANGER_POINTS = 15

DUPLICATE_POINTS_EACH = 5
DUPLICATE_POINTS_CAP = 20

LEVELS: list[tuple[int, str]] = [(75, "critical"), (55, "high"), (35, "medium"), (0, "low")]

PriorityLevel = Literal["critical", "high", "medium", "low", "closed"]


class Priority(BaseModel):
    score: int = 0
    level: PriorityLevel = "low"
    reasons: list[str] = Field(default_factory=list)


def level_for(score: int) -> PriorityLevel:
    for floor, name in LEVELS:
        if score >= floor:
            return name  # type: ignore[return-value]
    return "low"


def has_danger_words(text: str) -> bool:
    lowered = (text or "").lower()
    return any(word in lowered for word in DANGER_WORDS)


def compute_priority(
    category: Optional[str],
    severity: Optional[str],
    transcript: str = "",
    similar_count: int = 0,
    age_hours: float = 0.0,
    sla_hours: Optional[int] = None,
    resolved: bool = False,
) -> Priority:
    if resolved:
        return Priority(score=0, level="closed", reasons=[])

    reasons: list[str] = []
    hazard = CATEGORY_HAZARD.get(category or "", DEFAULT_HAZARD)
    score = hazard
    if hazard >= 30:
        reasons.append("hazard")

    urgency = URGENCY_POINTS.get(severity or "", 0)
    score += urgency
    if severity == "high":
        reasons.append("high_urgency")

    if has_danger_words(transcript):
        score += DANGER_POINTS
        reasons.append("danger")

    others = max(0, similar_count)
    if others:
        score += min(DUPLICATE_POINTS_CAP, DUPLICATE_POINTS_EACH * others)
        reasons.append("duplicates")

    if sla_hours and sla_hours > 0 and age_hours > 0:
        ratio = age_hours / sla_hours
        if ratio >= 2:
            score += 20
            reasons.append("overdue")
        elif ratio >= 1:
            score += 10
            reasons.append("overdue")

    score = max(0, min(100, score))
    return Priority(score=score, level=level_for(score), reasons=reasons)
