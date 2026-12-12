# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice.status import is_status_query

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.delenv("NAMMAVOICE_SEED", raising=False)
    yield


def file_complaint(language="en"):
    draft = client.post(
        "/api/analyze",
        json={"transcript": "water leak", "language": language, "manual_landmark": "bus stop"},
    ).json()
    return client.post("/api/complaints/confirm", json={"draft": draft}).json()


def query(text, language="en", reference_ids=None):
    return client.post(
        "/api/status/query",
        json={"transcript": text, "language": language, "reference_ids": reference_ids or []},
    ).json()


@pytest.mark.parametrize("text", [
    "What happened to my complaint?",
    "any update on the water leak",
    "मेरी शिकायत का क्या हुआ",
    "nanna dooru enaytu",
    "ನನ್ನ ದೂರಿನ ಸ್ಥಿತಿ ಏನು",
])
def test_detects_status_questions(text):
    assert is_status_query(text)


@pytest.mark.parametrize("text", [
    "Water is leaking on my street",
    "my complaint is about a pothole",
    "near the bus stop",
])
def test_filing_phrases_are_not_status_questions(text):
    assert not is_status_query(text)
    assert query(text) == {"is_status_query": False}


def test_answers_for_the_devices_own_complaint():
    filed = file_complaint()
    out = query("what happened to my complaint", reference_ids=[filed["reference_id"]])
    assert out["found"] and out["reference_id"] == filed["reference_id"]
    assert out["status"] == "REGISTERED"
    assert "Water leak" in out["spoken"] and "registered" in out["spoken"]
    assert "today" in out["spoken"]


def test_never_falls_back_to_someone_elses_complaint():
    file_complaint()  # filed by another device
    out = query("what happened to my complaint")
    assert out["is_status_query"] and out["found"] is False
    assert "could not find" in out["spoken"]


def test_device_list_is_newest_first_and_skips_unknown_ids():
    first = file_complaint()
    second = file_complaint()
    refs = ["NV-BLR-BWSSB-20200101-DEAD", second["reference_id"], first["reference_id"]]
    assert query("status", reference_ids=refs)["reference_id"] == second["reference_id"]


def test_spoken_reference_id_beats_device_list():
    first = file_complaint()
    second = file_complaint()
    out = query(f"status of {first['reference_id'].lower()}", reference_ids=[second["reference_id"]])
    assert out["reference_id"] == first["reference_id"]


def test_sample_complaints_are_never_reported_as_the_users():
    out = query("what happened to my complaint")
    assert out["is_status_query"] and out["found"] is False
    assert "could not find" in out["spoken"]


@pytest.mark.parametrize("lang,word", [("kn", "ನೋಂದಾಯಿಸಲಾಗಿದೆ"), ("hi", "दर्ज")])
def test_answers_in_selected_language(lang, word):
    filed = file_complaint(lang)
    out = query("status", language=lang, reference_ids=[filed["reference_id"]])
    assert word in out["spoken"]
