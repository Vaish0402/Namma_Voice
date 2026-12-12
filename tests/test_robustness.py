# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import pytest
from fastapi.testclient import TestClient

from app import MAX_LIST_LIMIT, MAX_TRANSCRIPT_CHARS, app
from nammavoice.extractor import extract_complaint_fields
from nammavoice.followup import SPOKEN_CATEGORY

client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    yield


def category(text, lang="en-IN"):
    return extract_complaint_fields(text, lang)["category"]


@pytest.mark.parametrize("text", [
    "final notice", "capital city", "spitting", "binding", "tapestry", "signal",
])
def test_words_that_merely_contain_a_keyword_are_not_classified(text):
    assert category(text) == "unknown"


@pytest.mark.parametrize("text,expected", [
    ("taps are dry", "water_leak"),
    ("drains overflowing", "sewage"),
    ("garbage bins full", "garbage"),
    ("leakage near school", "water_leak"),
    ("the road light is not working", "streetlight"),
    ("street light near the road", "streetlight"),
    ("pothole on the road", "pothole"),
])
def test_english_variants_and_generic_words(text, expected):
    assert category(text) == expected


@pytest.mark.parametrize("lang", ["kn", "hi"])
@pytest.mark.parametrize("key", ["water_leak", "pothole", "garbage", "streetlight"])
def test_the_apps_own_spoken_category_names_are_understood(key, lang):
    # If the assistant says it, the user can repeat it back.
    assert category(SPOKEN_CATEGORY[key][lang]) == key


@pytest.mark.parametrize("text", ["uh", "hmm okay", "yes", "no", "!!!???", "asdfghjkl"])
def test_noise_is_treated_as_noise_not_a_complaint(text):
    draft = client.post("/api/analyze", json={"transcript": text, "language": "en"}).json()
    assert draft["is_noisy"] and draft["category"] is None


def test_oversized_transcripts_are_truncated():
    draft = client.post("/api/analyze", json={"transcript": "x" * 100000, "language": "en"}).json()
    assert len(draft["transcript"]) <= MAX_TRANSCRIPT_CHARS


def test_oversized_status_input_does_not_error():
    r = client.post("/api/status/query", json={"transcript": "status " * 50000, "language": "en"})
    assert r.status_code == 200


@pytest.mark.parametrize("limit", [-5, 0, 99999999])
def test_list_limit_is_clamped(limit):
    r = client.get(f"/api/complaints?limit={limit}")
    assert r.status_code == 200 and len(r.json()) <= MAX_LIST_LIMIT


@pytest.mark.parametrize("text", [
    "<script>alert(1)</script> water leak near bus stop",
    "'; DROP TABLE complaints;-- water leak near bus stop",
])
def test_hostile_text_is_stored_safely(text):
    draft = client.post("/api/analyze", json={"transcript": text, "language": "en"}).json()
    saved = client.post("/api/complaints/confirm", json={"draft": draft})
    assert saved.status_code == 200
    assert len(client.get("/api/complaints").json()) >= 1


@pytest.mark.parametrize("path", ["/api/complaints/%27%20OR%201", "/api/complaints/x"])
def test_junk_reference_ids_404_cleanly(path):
    assert client.get(path).status_code == 404


def analyze(text, **extra):
    return client.post("/api/analyze", json={"transcript": text, "language": "en", **extra}).json()


@pytest.mark.parametrize("text", [
    "stray dogs are barking all night",
    "a tree fell on the road",
    "there is a power cut in my area",
    "the footpath is blocked by shops",
    "ನಮ್ಮ ಬೀದಿಯಲ್ಲಿ ನಾಯಿ ಕಾಟ",
    "मेरी गली में कुत्ते बहुत हैं",
    "please help me with something important today",
])
def test_clear_but_unsupported_requests_are_not_called_noise(text):
    draft = analyze(text)
    assert draft["unsupported"] is True
    assert draft["is_noisy"] is False and draft["category"] is None


@pytest.mark.parametrize("text", ["uh", "hmm okay", "yes", "asdfghjkl", "stray"])
def test_short_mumbles_stay_noise(text):
    draft = analyze(text)
    if text == "stray":  # a known unsupported topic, even as one word
        assert draft["unsupported"] is True
    else:
        assert draft["is_noisy"] is True and draft["unsupported"] is False


def test_supported_problems_are_never_unsupported():
    for text in ["water leak near the bus stop", "big pothole", "garbage dump", "street light off"]:
        assert analyze(text)["unsupported"] is False


def test_follow_up_answers_are_not_flagged_unsupported():
    first = analyze("water leak")
    reply = analyze("near the school gate", existing_draft=first, answer_for="location")
    assert reply["unsupported"] is False and reply["is_complete"]
