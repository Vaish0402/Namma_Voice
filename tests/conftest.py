import pytest

from nammavoice import llm


@pytest.fixture(autouse=True)
def no_real_llm(monkeypatch):
    """Tests must never call the real Gemini API, even if a key is in the environment/.env."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(llm, "_disabled_until", 0.0)
    yield
