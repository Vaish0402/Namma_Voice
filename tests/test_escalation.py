# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.storage import get_complaint_by_id, get_db_path, get_escalation, list_complaints
from nammavoice.status import days_without_update, is_overdue

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("NAMMAVOICE_SEED", raising=False)
    yield


def sample(category):
    return next(i for i in list_complaints(limit=50) if i.is_sample and i.category == category)


def file_complaint():
    draft = client.post(
        "/api/analyze",
        json={"transcript": "water leak", "language": "en", "manual_landmark": "bus stop"},
    ).json()
    return client.post("/api/complaints/confirm", json={"draft": draft}).json()


def status(ref, **extra):
    return client.post(
        "/api/status/query", json={"transcript": "status", "reference_ids": [ref], **extra}
    ).json()


def age_complaint(ref, days):
    """Backdate a complaint and its timeline."""
    when = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute("UPDATE complaints SET created_at = ? WHERE reference_id = ?", (when, ref))
        conn.execute("UPDATE status_history SET changed_at = ? WHERE reference_id = ?", (when, ref))


def test_silent_garbage_sample_is_overdue():
    item = sample("garbage")
    assert days_without_update(item) >= 8
    assert is_overdue(item)


def test_recent_and_resolved_complaints_are_not_overdue():
    assert not is_overdue(sample("water_leak"))  # updated 2 days ago
    assert not is_overdue(sample("pothole"))  # resolved


def test_status_answer_offers_reminder_only_when_overdue():
    ref = file_complaint()["reference_id"]
    assert status(ref)["escalation_offer"] is False
    age_complaint(ref, 9)
    out = status(ref)
    assert out["escalation_offer"] is True
    assert "reminder" in out["spoken"] and "9 days" in out["spoken"]


def test_approved_escalation_is_recorded_once():
    ref = file_complaint()["reference_id"]
    age_complaint(ref, 9)
    out = client.post(f"/api/complaints/{ref}/escalate", json={"language": "en"}).json()
    assert out["escalated"] is True
    assert ref in out["message"] and "no update for 9 days" in out["message"]
    assert get_escalation(ref) is not None

    again = client.post(f"/api/complaints/{ref}/escalate", json={"language": "en"})
    assert again.status_code == 409
    follow_up = status(ref)
    assert follow_up["escalation_offer"] is False


def test_declined_escalation_records_nothing():
    ref = file_complaint()["reference_id"]
    age_complaint(ref, 9)
    out = client.post(f"/api/complaints/{ref}/escalate", json={"approved": False}).json()
    assert out["escalated"] is False
    assert get_escalation(ref) is None


def test_cannot_escalate_fresh_or_unknown_complaints():
    ref = file_complaint()["reference_id"]
    assert client.post(f"/api/complaints/{ref}/escalate", json={}).status_code == 400
    assert client.post("/api/complaints/NV-NOPE/escalate", json={}).status_code == 404
    assert get_escalation(ref) is None


@pytest.mark.parametrize("lang,word", [("kn", "ಜ್ಞಾಪನೆ"), ("hi", "रिमाइंडर")])
def test_offer_and_confirmation_in_selected_language(lang, word):
    ref = file_complaint()["reference_id"]
    age_complaint(ref, 9)
    offer = status(ref, language=lang)
    assert word in offer["spoken"]
    sent = client.post(f"/api/complaints/{ref}/escalate", json={"language": lang}).json()
    assert word in sent["spoken"]


def test_escalation_appears_on_complaint_endpoints():
    ref = file_complaint()["reference_id"]
    assert client.get(f"/api/complaints/{ref}").json()["escalation"] is None
    age_complaint(ref, 9)
    client.post(f"/api/complaints/{ref}/escalate", json={})

    one = client.get(f"/api/complaints/{ref}").json()
    assert ref in one["escalation"]["message"]
    listed = next(i for i in client.get("/api/complaints").json() if i["reference_id"] == ref)
    assert listed["escalation"] == one["escalation"]
    others = [i for i in client.get("/api/complaints").json() if i["reference_id"] != ref]
    assert all(i["escalation"] is None for i in others)


@pytest.mark.parametrize("lang,word", [
    ("en", "already sent"), ("kn", "ಈಗಾಗಲೇ"), ("hi", "पहले ही"),
])
def test_status_says_reminder_already_sent(lang, word):
    ref = file_complaint()["reference_id"]
    age_complaint(ref, 9)
    client.post(f"/api/complaints/{ref}/escalate", json={"language": lang})
    out = status(ref, language=lang)
    assert out["escalation_offer"] is False
    assert word in out["spoken"]
    assert "today" in out["spoken"] or lang != "en"


def test_status_without_reminder_does_not_mention_one():
    ref = file_complaint()["reference_id"]
    assert "already sent" not in status(ref)["spoken"]
