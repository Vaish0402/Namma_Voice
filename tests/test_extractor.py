from fastapi.testclient import TestClient

from app import app
from nammavoice.extractor import extract_complaint_fields

client = TestClient(app)


def test_mixed_kannada_english_water_leak():
    res = extract_complaint_fields(
        "Namma street alli neeru leak aagthide, bus stop hattira",
        lang="kn-IN",
    )
    assert res["category"] == "water_leak"
    assert res["landmark"] is not None
    assert "bus stop" in res["landmark"].lower()


def test_hindi_pothole_urgent():
    res = extract_complaint_fields(
        "Sadak par bahut bada gaddha hai temple ke paas 3 din se",
        lang="hi-IN",
    )
    assert res["category"] == "pothole"
    assert res["urgency"] == "high"
    assert res["duration"] is not None


def test_kannada_script_garbage():
    res = extract_complaint_fields("ಇಲ್ಲಿ ತುಂಬಾ ಕಸ ಇದೆ 2 ದಿನದಿಂದ", lang="kn-IN")
    assert res["category"] == "garbage"
    assert res["urgency"] == "high"


def test_english_streetlight():
    res = extract_complaint_fields("There is a broken streetlight near the park", lang="en-IN")
    assert res["category"] == "streetlight"
    assert res["landmark"] is not None


def test_empty_or_noisy_input():
    res = extract_complaint_fields("   ", lang="en-IN")
    assert res["category"] == "unknown"
    assert "category" in res["missing"]


def test_api_endpoints_without_env():
    cfg = client.get("/api/config")
    assert cfg.status_code == 200
    assert cfg.json()["ai_enabled"] is False

    out = client.post(
        "/api/analyze",
        json={"transcript": "Namma street alli neeru leak aagthide, bus stop hattira", "language": "kn"},
    )
    assert out.status_code == 200
    assert out.json()["category"] == "water_leak"