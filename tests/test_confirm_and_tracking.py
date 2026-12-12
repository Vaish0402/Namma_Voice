import pytest
from fastapi.testclient import TestClient

from app import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_sqlite_db(tmp_path, monkeypatch):
    db_file = tmp_path / "test_nammavoice.db"
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(db_file))
    yield


def test_confirm_rejects_incomplete_draft():
    draft = client.post(
        "/api/analyze",
        json={"transcript": "Neeru leak aagthide", "language": "kn"},
    ).json()
    assert draft["is_complete"] is False

    res = client.post("/api/complaints/confirm", json={"draft": draft})
    assert res.status_code == 400
    assert "location" in res.json()["detail"]["missing_fields"]


def test_confirm_persists_and_tracks_complaint():
    draft = client.post(
        "/api/analyze",
        json={
            "transcript": "Namma street alli neeru leak aagthide, bus stop hattira",
            "language": "kn",
        },
    ).json()
    assert draft["is_complete"] is True

    confirmed_res = client.post("/api/complaints/confirm", json={"draft": draft})
    assert confirmed_res.status_code == 200
    confirmed = confirmed_res.json()

    ref_id = confirmed["reference_id"]
    assert ref_id.startswith("NV-BLR-BWSSB-")
    assert confirmed["status"] == "REGISTERED"
    assert confirmed["department"]["helpline"] == "1916"
    assert ref_id in confirmed["confirmation_message"]

    # Track by Reference ID
    track_res = client.get(f"/api/complaints/{ref_id}")
    assert track_res.status_code == 200
    assert track_res.json()["reference_id"] == ref_id

    # Verify it appears in recent list
    list_res = client.get("/api/complaints")
    assert list_res.status_code == 200
    assert any(item["reference_id"] == ref_id for item in list_res.json())


def test_track_unknown_reference_returns_404():
    res = client.get("/api/complaints/NV-BLR-NONE-99999999-0000")
    assert res.status_code == 404