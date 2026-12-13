# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.storage import SAMPLE_PHOTO_DIR, get_db_path, get_photo_dir, init_db

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("NAMMAVOICE_SEED", raising=False)
    monkeypatch.delenv("NAMMAVOICE_PHOTO_DIR", raising=False)


def samples():
    items = client.get("/api/complaints?limit=20").json()
    return {i["reference_id"].rsplit("-", 1)[-1]: i for i in items if i["is_sample"]}


def test_resolved_sample_shows_when_how_long_who_and_how_to_reach_them():
    pothole = samples()["SMP1"]
    res = pothole["resolution"]
    assert pothole["status"] == "RESOLVED" and res is not None
    # Registered 12 days ago, resolved 5 days ago: 7 days, against a 72-hour target for potholes.
    assert res["hours_taken"] == 168.0 and res["target_hours"] == 72
    assert res["fixed_by_name"] and res["fixed_by_phone"] and res["team"]
    assert res["verified_by"] and res["work_done"] and res["office_helpline"] == "1533"
    assert res["resolved_at"] == pothole["timeline"][-1]["at"]


def test_only_resolved_reports_have_resolution_details():
    s = samples()
    assert s["SMP2"]["resolution"] is None and s["SMP3"]["resolution"] is None


def test_after_repair_photo_is_served_and_is_a_jpeg():
    ref = samples()["SMP1"]["reference_id"]
    assert samples()["SMP1"]["resolution"]["has_photo"] is True
    got = client.get(f"/api/complaints/{ref}/resolution/photo")
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
    assert got.content == (SAMPLE_PHOTO_DIR / "pothole_fixed.jpg").read_bytes()
    assert got.content.startswith(b"\xff\xd8\xff") and got.content.endswith(b"\xff\xd9")
    # The report's own photo and the after-repair photo are different files.
    before = client.get(f"/api/complaints/{ref}/photo").content
    assert before != got.content


def test_no_after_photo_for_unresolved_or_unknown_reports():
    s = samples()
    assert client.get(f"/api/complaints/{s['SMP2']['reference_id']}/resolution/photo").status_code == 404
    assert client.get("/api/complaints/NV-NOPE/resolution/photo").status_code == 404


def test_an_older_database_gets_the_resolution_added_once():
    ref = samples()["SMP1"]["reference_id"]
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute("DELETE FROM resolutions WHERE reference_id = ?", (ref,))
    (get_photo_dir() / f"{ref}-resolved.jpg").unlink()
    init_db()
    again = client.get(f"/api/complaints/{ref}").json()["resolution"]
    assert again["has_photo"] is True and again["hours_taken"] == 168.0
    init_db()  # running it again changes nothing
    with sqlite3.connect(get_db_path()) as conn:
        assert conn.execute("SELECT COUNT(*) FROM resolutions").fetchone()[0] == 1


def test_a_report_that_is_not_resolved_never_shows_details(monkeypatch):
    ref = samples()["SMP1"]["reference_id"]
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute("UPDATE complaints SET status = 'IN_PROGRESS' WHERE reference_id = ?", (ref,))
    item = client.get(f"/api/complaints/{ref}").json()
    assert item["resolution"] is None
    assert client.get(f"/api/complaints/{ref}/resolution/photo").status_code == 404
