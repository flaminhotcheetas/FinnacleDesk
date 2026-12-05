"""Module 1: the Gemini call. LOCKED: don't change this file; add your own tests in a new file.

No API key is needed: a fake Gemini client stands in for the real one. Only the test marked "live"
calls the real Gemini API, and it runs only when you set RUN_LIVE=1.
"""

from types import SimpleNamespace

import pytest
from google import genai

import gemini_client
from gemini_client import GeminiAPIError, call_gemini


class FakeClient:
    """Stands in for genai.Client. `plan` lists what each call does: "ok", or an exception to raise."""

    plan: list = []
    calls: list = []

    def __init__(self, api_key=None, **kwargs):
        self.models = self

    def generate_content(self, model=None, contents=None, config=None, **kwargs):
        FakeClient.calls.append({"model": model, "contents": contents, "config": config})
        step = FakeClient.plan.pop(0) if FakeClient.plan else "ok"
        if step != "ok":
            raise step
        usage = SimpleNamespace(prompt_token_count=12, candidates_token_count=5, total_token_count=17)
        return SimpleNamespace(text="Hello from Gemini.", usage_metadata=usage)


@pytest.fixture
def fake_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setattr(genai, "Client", FakeClient)
    FakeClient.calls = []

    def install(*plan):
        FakeClient.plan = list(plan)
        return FakeClient
    return install


def test_it_returns_the_answer(fake_gemini):
    fake_gemini("ok")
    assert call_gemini("What is my meal limit?", "Be brief.")["reply"] == "Hello from Gemini."


def test_it_returns_the_real_token_counts(fake_gemini):
    fake_gemini("ok")
    usage = call_gemini("Hi", "Be brief.")["usage_metadata"]
    assert usage == {"input_tokens": 12, "output_tokens": 5, "total_tokens": 17}, (
        "Read the counts from the response's usage_metadata; never make them up.")


def test_it_sends_the_question_and_the_instruction(fake_gemini):
    client = fake_gemini("ok")
    call_gemini("What is my meal limit?", "You are FinnacleDesk.")
    sent = client.calls[0]
    assert sent["model"] == gemini_client.MODEL_NAME
    assert "What is my meal limit?" in str(sent["contents"])
    assert getattr(sent["config"], "system_instruction", None) == "You are FinnacleDesk.", (
        "Pass the instruction as GenerateContentConfig(system_instruction=...).")


def test_it_reports_how_long_the_call_took(fake_gemini):
    fake_gemini("ok")
    duration = call_gemini("Hi", "Be brief.")["duration"]
    assert isinstance(duration, (int, float)) and duration >= 0


def test_a_failure_is_retried(fake_gemini):
    client = fake_gemini(RuntimeError("503 The model is overloaded"), "ok")
    assert call_gemini("Hi", "Be brief.")["reply"] == "Hello from Gemini."
    assert len(client.calls) == 2, "One failure, then a second attempt that works."


def test_it_gives_up_after_three_attempts(fake_gemini):
    client = fake_gemini(*[RuntimeError("503 The model is overloaded")] * 5)
    with pytest.raises(GeminiAPIError):
        call_gemini("Hi", "Be brief.")
    assert len(client.calls) == 3, f"Expected 3 attempts in all, got {len(client.calls)}."


@pytest.mark.live
def test_live_gemini_answers():
    result = call_gemini("Reply with the single word: ready", "Be brief.")
    assert result["reply"] and result["usage_metadata"]["total_tokens"] > 0
