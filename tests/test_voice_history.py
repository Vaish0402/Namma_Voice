# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.status import is_list_query, is_status_query
from nammavoice.storage import get_db_path

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("NAMMAVOICE_SEED", raising=False)
    yield


def file_complaint(text="water leak", language="en"):
    draft = client.post(
        "/api/analyze",
        json={"transcript": text, "language": language, "manual_landmark": "bus stop"},
    ).json()
    return client.post("/api/complaints/confirm", json={"draft": draft}).json()["reference_id"]


def ask(text="read my complaints", refs=None, language="en"):
    return client.post(
        "/api/status/query",
        json={"transcript": text, "language": language, "reference_ids": refs or []},
    ).json()


@pytest.mark.parametrize("text", [
    "read my complaints", "show my complaints", "my complaints",
    "मेरी शिकायतें", "ನನ್ನ ದೂರುಗಳು", "meri shikayatein",
])
def test_detects_list_requests(text):
    assert is_list_query(text)


@pytest.mark.parametrize("text", [
    "my complaint is about a pothole",
    "water is leaking on my street",
    "what happened to my complaint",
    "there are many complaints about garbage near the old market road here",
])
def test_filing_and_single_status_phrases_are_not_list_requests(text):
    assert not is_list_query(text)


def test_single_status_question_still_works():
    assert is_status_query("what happened to my complaint")


def test_lists_only_this_devices_complaints_newest_first():
    first = file_complaint("water leak")
    second = file_complaint("big pothole")
    file_complaint("garbage dump")  # another device
    out = ask(refs=[second, first])
    assert out["is_list"] and out["found"] and out["count"] == 2
    spoken = out["spoken"]
    assert spoken.startswith("You have 2 complaints.")
    assert spoken.index("Pothole") < spoken.index("Water leak")
    assert "Garbage" not in spoken


def test_single_complaint_uses_singular():
    ref = file_complaint()
    assert ask(refs=[ref])["spoken"].startswith("You have 1 complaint.")


def test_reads_at_most_three_and_points_to_history_tab():
    refs = [file_complaint(f"water leak {i}") for i in range(5)]
    out = ask(refs=refs)
    assert out["count"] == 5
    assert out["spoken"].count("Water leak") == 3
    assert "History tab" in out["spoken"]


def test_no_complaints_on_device():
    file_complaint()  # exists, but not on this device
    out = ask(refs=[])
    assert out["is_list"] and out["found"] is False and out["count"] == 0
    assert "not filed any complaints" in out["spoken"]


def test_unknown_and_duplicate_ids_are_skipped():
    ref = file_complaint()
    out = ask(refs=["NV-BLR-BWSSB-20200101-DEAD", ref, ref])
    assert out["count"] == 1


def test_status_words_reflect_current_status():
    ref = file_complaint()
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute("UPDATE complaints SET status = 'IN_PROGRESS' WHERE reference_id = ?", (ref,))
    assert "in progress" in ask(refs=[ref])["spoken"]


def test_age_is_spoken():
    ref = file_complaint()
    when = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    with sqlite3.connect(get_db_path()) as conn:
        conn.execute("UPDATE complaints SET created_at = ? WHERE reference_id = ?", (when, ref))
    assert "3 days ago" in ask(refs=[ref])["spoken"]


@pytest.mark.parametrize("lang,word", [("kn", "ದೂರು"), ("hi", "शिकायत")])
def test_list_is_translated(lang, word):
    ref = file_complaint(language=lang)
    assert word in ask(refs=[ref], language=lang)["spoken"]
    assert word in ask(refs=[], language=lang)["spoken"]
