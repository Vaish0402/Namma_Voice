"""Is a spoken "place" something an authority can act on?

A city complaint needs a public spot: a street, a landmark, a junction. Two kinds of answer are
not that, and the app asks again instead of filing them:

* **private**: inside a home, office or shop ("garbage in my office"). That is the occupier's or
  the building's job, not the city's, so the user is steered to the public spot outside.
* **vague**: "here", "nearby", "my place", "I don't know", or just "my house". Nothing to route on.

"Near my house" or "outside my office" describe a public spot next to a private one, so they are
not private. They are vague only when the house or office is all the user gives.
"""
import re
from typing import Literal, Optional

PlaceKind = Literal["private", "vague"]

_PRIVATE_WORDS = (
    r"office|house|home|flat|apartment|room|shop|building|workplace|factory|hostel|campus|"
    r"kitchen|bathroom|toilet"
)

# "in my office", "inside the house", "at my workplace": the problem is inside the premises.
_INSIDE_EN = re.compile(
    rf"\b(?:(?:in|inside|within)\s+(?:my|our|the|this|his|her|their)\s+(?:own\s+)?(?:{_PRIVATE_WORDS})"
    rf"|at\s+(?:my|our)\s+(?:office|workplace|home|house|flat|apartment|shop))\b",
    re.IGNORECASE,
)
# Hindi "ऑफिस में", "घर के अंदर"; Kannada "ಆಫೀಸ್‌ನಲ್ಲಿ", "ಮನೆಯಲ್ಲಿ", "ಮನೆ ಒಳಗೆ".
_INSIDE_HI = re.compile(r"(?:ऑफिस|ऑफ़िस|दफ्तर|दफ़्तर|घर|फ्लैट|दुकान|कमरा|बिल्डिंग)\s*(?:के\s*अंदर|में)")
_INSIDE_KN = re.compile(r"(?:ಆಫೀಸ್|ಆಫೀಸು|ಮನೆ|ಫ್ಲಾಟ್|ಅಂಗಡಿ|ಕೊಠಡಿ|ಕಟ್ಟಡ)[\u200c\u200d]?(?:ಯಲ್ಲಿ|ನಲ್ಲಿ|ಒಳಗೆ|ಯ ಒಳಗೆ| ಒಳಗೆ)")

_PRIVATE_TOKENS = {
    "office", "house", "home", "flat", "apartment", "room", "shop", "building", "workplace",
    "factory", "hostel", "campus", "kitchen", "bathroom", "toilet",
    "घर", "ऑफिस", "ऑफ़िस", "दफ्तर", "दफ़्तर", "फ्लैट", "दुकान", "कमरा", "बिल्डिंग",
    "ಮನೆ", "ಆಫೀಸ್", "ಆಫೀಸು", "ಫ್ಲಾಟ್", "ಅಂಗಡಿ", "ಕೊಠಡಿ", "ಕಟ್ಟಡ",
}
_VAGUE_TOKENS = {
    "here", "there", "nearby", "near", "me", "place", "area", "around", "somewhere", "anywhere",
    "location", "locality", "i", "dont", "don", "t", "know", "no", "idea", "not", "sure",
    "unknown", "this", "that",
    "यहाँ", "यहां", "वहाँ", "पता", "नहीं", "मालूम", "जगह", "इलाका", "यहीं",
    "ಇಲ್ಲಿ", "ಇಲ್ಲೇ", "ಗೊತ್ತಿಲ್ಲ", "ಇಲ್ಲ", "ಜಾಗ", "ಏರಿಯಾ",
}
_FILLER = {
    "it", "its", "is", "it's", "the", "a", "an", "in", "at", "on", "my", "our", "of", "inside",
    "within", "to", "very", "just", "only", "okay", "ok", "so", "um", "uh", "yes",
    "मेरा", "मेरे", "मेरी", "हमारा", "हमारे", "है", "में", "के", "की", "का", "पास",
    "ನನ್ನ", "ನಮ್ಮ", "ಇದೆ", "ಹತ್ತಿರ", "ಬಳಿ", "ನಲ್ಲಿ",
}


def _words(text: str) -> list[str]:
    # \w alone splits Hindi and Kannada words at their vowel signs, so those ranges are listed.
    return re.findall(r"[\w\u0900-\u097f\u0c80-\u0cff\u200c\u200d]+", (text or "").lower())


def is_inside_private(text: str) -> bool:
    """The sentence puts the problem inside a home, office or shop."""
    t = text or ""
    return bool(_INSIDE_EN.search(t) or _INSIDE_HI.search(t) or _INSIDE_KN.search(t))


def place_kind(text: str, from_answer: bool = True) -> Optional[PlaceKind]:
    """Classify a place given as a landmark or as the answer to "Where is it?".

    ``from_answer`` is False for a landmark picked out of a longer sentence ("near my house"):
    that is a public spot described by a private one, so it is only ever "vague".
    Returns None when it looks like a real, usable place.
    """
    words = [w for w in _words(text) if w not in _FILLER]
    if not words:
        return "vague" if _words(text) else None
    if all(w in _PRIVATE_TOKENS for w in words):
        return "private" if from_answer else "vague"
    if all(w in _PRIVATE_TOKENS or w in _VAGUE_TOKENS for w in words):
        return "vague"
    return None


# ---- the "is it public or private?" question ----

_PRIVATE_ANSWER = {
    "private", "privately", "inside", "indoor", "indoors", "personal", "own",
    "office", "house", "home", "flat", "apartment", "room", "shop", "building", "workplace",
    "factory", "hostel", "campus", "kitchen", "bathroom", "toilet",
    "निजी", "प्राइवेट", "अंदर", "घर", "ऑफिस", "ऑफ़िस", "दफ्तर", "दफ़्तर", "फ्लैट", "दुकान", "कमरा", "बिल्डिंग",
    "ಖಾಸಗಿ", "ಒಳಗೆ", "ಒಳಗಡೆ", "ಮನೆ", "ಆಫೀಸ್", "ಆಫೀಸು", "ಫ್ಲಾಟ್", "ಅಂಗಡಿ", "ಕೊಠಡಿ", "ಕಟ್ಟಡ",
}
_PUBLIC_ANSWER = {
    "public", "outside", "outdoor", "outdoors", "street", "road", "footpath", "pavement",
    "junction", "lane", "highway", "market", "park", "roadside",
    "सार्वजनिक", "पब्लिक", "बाहर", "सड़क", "गली", "फुटपाथ", "चौराहा", "बाज़ार", "पार्क",
    "ಸಾರ್ವಜನಿಕ", "ಹೊರಗೆ", "ಹೊರಗಡೆ", "ರಸ್ತೆ", "ಬೀದಿ", "ಗಲ್ಲಿ", "ಫುಟ್‌ಪಾತ್", "ಮಾರುಕಟ್ಟೆ", "ಪಾರ್ಕ್",
}
_NEGATIONS = {"not", "no", "isnt", "isn", "nahi", "नहीं", "नही", "ಅಲ್ಲ", "ಇಲ್ಲ"}


def classify_privacy_answer(text: str) -> Optional[Literal["private", "public"]]:
    """The user's answer to "public place or private property?": "private", "public" or None.

    None when it is unclear or mixes both, so the question is asked again. A negation flips the
    meaning ("not private" is public).
    """
    words = _words(text)
    private = any(w in _PRIVATE_ANSWER for w in words)
    public = any(w in _PUBLIC_ANSWER for w in words)
    negated = any(w in _NEGATIONS for w in words)
    if private and public:
        return None
    if private:
        return "public" if negated else "private"
    if public:
        return "private" if negated else "public"
    return None
