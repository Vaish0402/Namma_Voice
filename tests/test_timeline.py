import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.storage import STATUS_FLOW, init_db, list_complaints

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("NAMMAVOICE_SEED", raising=False)
    yield


def test_three_samples_in_different_states():
    items = client.get("/api/complaints").json()
    samples = [i for i in items if i["is_sample"]]
    assert len(samples) == 3
    assert {s["status"] for s in samples} == {"REGISTERED", "IN_PROGRESS", "RESOLVED"}


def test_seeding_is_idempotent():
    for _ in range(3):
        init_db()
    assert len([i for i in list_complaints(limit=50) if i.is_sample]) == 3


def test_seeding_can_be_disabled(monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_SEED", "0")
    assert client.get("/api/complaints").json() == []


def test_sample_timelines_follow_the_status_flow():
    items = client.get("/api/complaints").json()
    for sample in (i for i in items if i["is_sample"]):
        statuses = [e["status"] for e in sample["timeline"]]
        assert statuses == STATUS_FLOW[: len(statuses)]
        assert statuses[-1] == sample["status"]
        assert [e["at"] for e in sample["timeline"]] == sorted(e["at"] for e in sample["timeline"])


def test_new_complaint_starts_with_registered_event():
    draft = client.post(
        "/api/analyze",
        json={"transcript": "Namma street alli neeru leak aagthide, bus stop hattira", "language": "kn"},
    ).json()
    confirmed = client.post("/api/complaints/confirm", json={"draft": draft}).json()
    assert confirmed["is_sample"] is False
    assert [e["status"] for e in confirmed["timeline"]] == ["REGISTERED"]

    tracked = client.get(f"/api/complaints/{confirmed['reference_id']}").json()
    assert [e["status"] for e in tracked["timeline"]] == ["REGISTERED"]


def test_old_database_without_new_columns_is_migrated(tmp_path, monkeypatch):
    old = tmp_path / "old.db"
    conn = sqlite3.connect(old)
    conn.execute(
        """CREATE TABLE complaints (
            reference_id TEXT PRIMARY KEY, status TEXT NOT NULL, created_at TEXT NOT NULL,
            transcript TEXT NOT NULL, language TEXT NOT NULL, category TEXT NOT NULL,
            severity TEXT NOT NULL, landmark TEXT, area TEXT, latitude REAL, longitude REAL,
            location_source TEXT NOT NULL, agency_code TEXT NOT NULL, helpline TEXT NOT NULL)"""
    )
    conn.execute(
        "INSERT INTO complaints VALUES ('NV-OLD-1','REGISTERED','2026-11-01T00:00:00+00:00',"
        "'old one','en','pothole','medium','Old Road',NULL,NULL,NULL,'voice','GBA_ROADS','1533')"
    )
    conn.commit()
    conn.close()

    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(old))
    items = client.get("/api/complaints").json()
    legacy = next(i for i in items if i["reference_id"] == "NV-OLD-1")
    assert legacy["is_sample"] is False
    assert [e["status"] for e in legacy["timeline"]] == ["REGISTERED"]
    assert len([i for i in items if i["is_sample"]]) == 3
