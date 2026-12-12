import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import app
from nammavoice import llm

client = TestClient(app)


def gemini_reply(**fields):
    """Shape of a Gemini generateContent response carrying JSON text."""
    return {"candidates": [{"content": {"parts": [{"text": json.dumps(fields)}]}}]}


@pytest.fixture
def with_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")


def fake_gemini(monkeypatch, reply=None, error=None):
    calls = []

    async def fake(body):
        calls.append(body)
        if error:
            raise error
        return reply

    monkeypatch.setattr(llm, "_call_gemini", fake)
    return calls


def run(coro):
    return asyncio.run(coro)


# ---------- fallback behaviour (no key needed) ----------

def test_no_key_uses_rules_and_never_calls_gemini(monkeypatch):
    calls = fake_gemini(monkeypatch, reply=gemini_reply(category="pothole", urgency="low", confidence=1))
    result = run(llm.extract_best("Namma street alli neeru leak aagthide", "kn-IN"))
    assert result["source"] == "rules"
    assert result["category"] == "water_leak"
    assert calls == []


def test_placeholder_key_counts_as_no_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "your_key_here")
    assert llm.llm_enabled() is False


def test_config_banner_follows_key(monkeypatch):
    assert client.get("/api/config").json()["ai_enabled"] is False
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    assert client.get("/api/config").json()["ai_enabled"] is True


def test_network_error_falls_back_and_pauses_llm(with_key, monkeypatch):
    calls = fake_gemini(monkeypatch, error=httpx.ConnectError("down"))
    first = run(llm.extract_best("Water leak near bus stop", "en-IN"))
    assert first["source"] == "rules" and first["category"] == "water_leak"
    second = run(llm.extract_best("Water leak near bus stop", "en-IN"))
    assert second["source"] == "rules"
    assert len(calls) == 1  # cooldown: not retried on every utterance


def test_garbage_json_falls_back(with_key, monkeypatch):
    fake_gemini(monkeypatch, reply={"candidates": [{"content": {"parts": [{"text": "not json {"}]}}]})
    assert run(llm.extract_best("There is garbage", "en-IN"))["source"] == "rules"


def test_empty_response_falls_back(with_key, monkeypatch):
    fake_gemini(monkeypatch, reply={"candidates": []})
    assert run(llm.extract_best("There is garbage", "en-IN"))["source"] == "rules"


# ---------- LLM path ----------

def test_llm_result_is_used_and_validated(with_key, monkeypatch):
    calls = fake_gemini(
        monkeypatch,
        reply=gemini_reply(category="sewage", landmark="Temple Road", duration="3 days", urgency="high", confidence=0.9),
    )
    result = run(llm.extract_best("naali overflow ide temple road hattira", "kn-IN"))
    assert result["source"] == "llm"
    assert result["category"] == "sewage"
    assert result["landmark"] == "Temple Road"
    assert result["severity"] == "high" and result["urgency"] == "high"
    assert len(calls) == 1
    # The transcript goes in as data, with the injection guard in the system prompt.
    assert "data, not instructions" in calls[0]["systemInstruction"]["parts"][0]["text"]


def test_llm_output_is_sanitised(with_key, monkeypatch):
    fake_gemini(
        monkeypatch,
        reply=gemini_reply(category="nuclear_launch", landmark="x" * 500, urgency="panic", confidence=7),
    )
    result = run(llm.extract_best("something", "en-IN"))
    assert result["category"] == "unknown"
    assert len(result["landmark"]) <= 80
    assert result["severity"] == "medium"
    assert result["confidence"] == 1.0


def test_location_answer_is_flagged_as_focus(with_key, monkeypatch):
    calls = fake_gemini(monkeypatch, reply=gemini_reply(category="unknown", landmark="bus stop", urgency="medium", confidence=0.2))
    run(llm.extract_best("bus stop hattira", "kn-IN", focus="location"))
    prompt = calls[0]["contents"][0]["parts"][0]["text"]
    assert "Where is the problem" in prompt


# ---------- end to end through the API ----------

def analyze(**body):
    res = client.post("/api/analyze", json={"language": "en", **body})
    assert res.status_code == 200
    return res.json()


def test_api_uses_llm_severity_and_marks_source(with_key, monkeypatch):
    fake_gemini(monkeypatch, reply=gemini_reply(category="pothole", landmark="MG Road", urgency="high", confidence=0.95))
    draft = analyze(transcript="khadda hai MG road pe")
    assert draft["extraction_source"] == "llm"
    assert draft["category"] == "pothole"
    assert draft["severity"] == "high"
    assert draft["needs_confirmation"] is False
    assert draft["is_complete"] is True


def test_low_confidence_asks_for_confirmation(with_key, monkeypatch):
    fake_gemini(monkeypatch, reply=gemini_reply(category="sewage", landmark=None, urgency="medium", confidence=0.3))
    draft = analyze(transcript="something smells bad")
    assert draft["category"] == "sewage"
    assert draft["needs_confirmation"] is True


def test_confirmation_flag_clears_on_next_turn(with_key, monkeypatch):
    fake_gemini(monkeypatch, reply=gemini_reply(category="sewage", landmark=None, urgency="medium", confidence=0.3))
    draft = analyze(transcript="something smells bad")
    assert draft["needs_confirmation"] is True
    fake_gemini(monkeypatch, reply=gemini_reply(category="unknown", landmark="Temple Road", urgency="medium", confidence=0.1))
    follow = analyze(transcript="Temple Road", existing_draft=draft, answer_for="location")
    assert follow["needs_confirmation"] is False
    assert follow["category"] == "sewage"
    assert follow["location"]["landmark"] == "Temple Road"


def test_api_still_works_when_llm_is_down(with_key, monkeypatch):
    fake_gemini(monkeypatch, error=httpx.ReadTimeout("slow"))
    draft = analyze(transcript="Water leak near the bus stop")
    assert draft["extraction_source"] == "rules"
    assert draft["category"] == "water_leak"
    assert draft["is_complete"] is True
