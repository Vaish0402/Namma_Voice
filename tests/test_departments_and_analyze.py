from fastapi.testclient import TestClient
from app import app
from nammavoice.departments import lookup_department

client = TestClient(app)


def test_department_lookup_mapping():
    bwssb = lookup_department("water_leak")
    assert bwssb.agency_code == "BWSSB"
    assert bwssb.helpline == "1916"

    bescom = lookup_department("power_outage")
    assert bescom.agency_code == "BESCOM"
    assert bescom.helpline == "1912"

    fallback = lookup_department("unlisted_issue")
    assert fallback.agency_code == "GBA_HELPDESK"
    assert fallback.helpline == "1533"


def test_missing_location_triggers_localized_followup():
    res = client.post(
        "/api/analyze",
        json={"transcript": "Neeru leak aagthide", "language": "kn"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["category"] == "water_leak"
    assert "location" in data["missing_fields"]
    assert data["is_complete"] is False
    assert "ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್" in data["followup_question"]


def test_gps_completes_draft_and_routes_department():
    first = client.post(
        "/api/analyze",
        json={"transcript": "Big pothole blocking road", "language": "en"},
    ).json()
    assert first["is_complete"] is False

    second = client.post(
        "/api/analyze",
        json={
            "transcript": "",
            "language": "en",
            "existing_draft": first,
            "latitude": 12.9716,
            "longitude": 77.5946,
        },
    ).json()
    assert second["is_complete"] is True
    assert second["missing_fields"] == []
    assert second["location"]["source"] == "gps"
    assert second["department"]["helpline"] == "1533"


def test_departments_endpoint():
    res = client.get("/api/departments")
    assert res.status_code == 200
    body = res.json()
    assert "water_leak" in body
    assert "power_outage" in body