from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


def analyze(**kw):
    body = {"language": "en", **kw}
    res = client.post("/api/analyze", json=body)
    assert res.status_code == 200
    return res.json()


def test_severity_is_never_asked():
    d = analyze(transcript="Water pipe near the bus stop")
    assert d["is_complete"] is True
    assert "severity" not in d["missing_fields"]
    assert d["severity"] in ("low", "medium", "high")


def test_two_questions_at_most_for_demo_flow():
    d1 = analyze(transcript="Namma street alli neeru leak aagthide", language="kn")
    assert d1["missing_fields"] == ["location"]
    d2 = analyze(
        transcript="bus stop hattira",
        language="kn",
        existing_draft=d1,
        answer_for="location",
    )
    assert d2["is_complete"] is True
    assert d2["spoken_summary"]


def test_bare_spoken_location_answer_is_used_as_landmark():
    d1 = analyze(transcript="There is a pothole")
    assert d1["missing_fields"] == ["location"]
    d2 = analyze(transcript="Indiranagar metro", existing_draft=d1, answer_for="location")
    assert d2["is_complete"] is True
    assert d2["location"]["landmark"] == "Indiranagar metro"
    assert d2["location"]["source"] == "voice"


def test_spoken_summary_names_department():
    d = analyze(transcript="Sewage overflowing near the temple")
    assert "the water board" in d["spoken_summary"]
    d = analyze(transcript="Big pothole near the temple")
    assert "the city corporation" in d["spoken_summary"]


def test_noise_is_flagged():
    d = analyze(transcript="uhh... [static] ... hmm ...")
    assert d["is_noisy"] is True
    assert d["is_complete"] is False


def test_correcting_location_replaces_old_location():
    d1 = analyze(transcript="Water leak near the bus stop")
    assert d1["location"]["landmark"]
    d2 = analyze(
        transcript="Indiranagar metro",
        existing_draft=d1,
        answer_for="location",
        correcting="location",
    )
    assert d2["location"]["landmark"] == "Indiranagar metro"
    assert d2["category"] == "water_leak"


def test_location_answer_does_not_change_category():
    d1 = analyze(transcript="There is a sewage overflow")
    d2 = analyze(
        transcript="MG Road",
        existing_draft=d1,
        answer_for="location",
    )
    assert d2["category"] == "sewage"
    assert d2["location"]["landmark"] == "MG Road"


def test_correcting_category_by_voice_and_by_typed_choice():
    d1 = analyze(transcript="Water leak near the bus stop")
    d2 = analyze(
        transcript="actually it is a pothole",
        existing_draft=d1,
        answer_for="category",
        correcting="category",
    )
    assert d2["category"] == "pothole"
    assert d2["department"]["agency_code"] == "GBA_ROADS"

    d3 = analyze(existing_draft=d1, manual_category="garbage")
    assert d3["category"] == "garbage"
    d4 = analyze(existing_draft=d1, manual_category="not_a_category")
    assert d4["category"] == "water_leak"
