# Copyright (c) 2026 ReLU Technologies Private Limited. All rights reserved.
import pytest
from fastapi.testclient import TestClient

from app import app, asset_version
from nammavoice.extractor import extract_complaint_fields

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    monkeypatch.setenv("NAMMAVOICE_DB_PATH", str(tmp_path / "t.db"))
    yield


def analyze(transcript, draft=None, **extra):
    body = {"transcript": transcript, "language": "en", "existing_draft": draft, **extra}
    return client.post("/api/analyze", json=body).json()


@pytest.mark.parametrize("text", ["water overflow near the bus stop", "pipe and drain problem"])
def test_water_vs_drain_ties_are_flagged(text):
    assert extract_complaint_fields(text, "en-IN")["ambiguous"] is True


@pytest.mark.parametrize("text", ["water is leaking", "drain is blocked", "big pothole"])
def test_clear_cases_are_not_flagged(text):
    assert extract_complaint_fields(text, "en-IN")["ambiguous"] is False


def test_ambiguous_report_asks_pipe_or_drain_then_resolves():
    first = analyze("water overflow near the bus stop")
    assert first["category"] is None and first["clarify"] == "water_or_sewage"
    assert "pipe" in first["followup_question"].lower()
    assert not first["is_complete"] and not first["is_noisy"]

    pipe = analyze("pipe", first, answer_for="category")
    assert pipe["category"] == "water_leak" and pipe["is_complete"]

    drain = analyze("the drain", first, answer_for="category")
    assert drain["category"] == "sewage" and drain["is_complete"]


def test_unclear_clarifier_answer_does_not_loop_forever():
    first = analyze("water overflow near the bus stop")
    again = analyze("pipe drain", first, answer_for="category")
    assert again["category"] in ("water_leak", "sewage")


def test_clear_water_report_is_not_questioned():
    draft = analyze("water is leaking near the bus stop")
    assert draft["category"] == "water_leak" and draft["clarify"] is None and draft["is_complete"]


@pytest.mark.parametrize("lang,word", [("kn", "ಪೈಪ್"), ("hi", "पाइप")])
def test_clarifier_question_is_translated(lang, word):
    draft = client.post(
        "/api/analyze", json={"transcript": "water overflow near the bus stop", "language": lang}
    ).json()
    assert word in draft["followup_question"]


def test_script_url_carries_a_version_so_it_is_never_stale():
    html = client.get("/").text
    assert f"/static/app.js?v={asset_version()}" in html
