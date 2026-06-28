import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.ai import AIConfigurationError
from app.main import app

client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_breakdown_requires_a_source():
    # Neither url nor transcript -> request validation error (422).
    res = client.post("/api/breakdown", json={})
    assert res.status_code == 422


def test_breakdown_rejects_unsafe_url():
    res = client.post("/api/breakdown", json={"url": "http://localhost/secret"})
    assert res.status_code == 400
    assert "local" in res.json()["detail"].lower()


def test_breakdown_rejects_unsupported_scheme():
    res = client.post("/api/breakdown", json={"url": "ftp://example.com/clip"})
    assert res.status_code == 400


TRANSCRIPT = (
    "Today I will show you how to make cold brew coffee. First grab a large jar. "
    "Add one cup of coarse ground coffee. Pour in four cups of cold water. "
    "Stir gently. Leave it in the fridge for twelve hours then strain it."
)

FAKE_BREAKDOWN = {
    "summary": "A short guide to making cold brew coffee at home.",
    "baby_steps": ["Grab a jar", "Add coffee", "Add water", "Wait, then strain"],
    "key_takeaways": ["Cold brew needs time, not heat"],
    "tools_or_materials": ["Jar", "Coarse coffee", "Water"],
    "safety_notes": [],
}


def test_breakdown_with_pasted_transcript_mocked_ai(monkeypatch):
    # Mock the AI so transcript-to-steps shaping is tested without OpenAI.
    monkeypatch.setattr(main, "create_breakdown", lambda transcript, words, key=None: FAKE_BREAKDOWN)

    res = client.post(
        "/api/breakdown",
        json={"transcript": TRANSCRIPT, "max_summary_words": 100},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["source_type"] == "pasted_transcript"
    assert data["summary"] == FAKE_BREAKDOWN["summary"]
    assert data["baby_steps"] == FAKE_BREAKDOWN["baby_steps"]
    assert data["summary_word_count"] == 10
    assert data["transcript_chars_used"] > 0


def test_breakdown_missing_api_key_returns_clean_error(monkeypatch):
    def _raise(_transcript, _words, _key=None):
        raise AIConfigurationError("Add your free Groq API key in Settings to create a breakdown.")

    monkeypatch.setattr(main, "create_breakdown", _raise)
    res = client.post("/api/breakdown", json={"transcript": TRANSCRIPT})
    assert res.status_code == 500
    assert "Groq API key" in res.json()["detail"]


def test_breakdown_hides_unexpected_errors(monkeypatch):
    def _boom(_transcript, _words, _key=None):
        raise ValueError("internal detail that must not leak")

    monkeypatch.setattr(main, "create_breakdown", _boom)
    res = client.post("/api/breakdown", json={"transcript": TRANSCRIPT})
    assert res.status_code == 500
    # The raw internal message must not be exposed to the client.
    assert "internal detail" not in res.json()["detail"]
