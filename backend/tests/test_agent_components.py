"""Credential-free checks for agent configuration and confirmation behavior."""

from __future__ import annotations

import pytest

from app.agent import graph, llm, tools
from app.agent.prompts import build_system_prompt
from app.config import settings


@pytest.mark.parametrize(
    ("text", "expected"),
    [("yes", "yes"), ("haan", "yes"), ("no", "no"), ("nahin", "no"), ("maybe", "unclear")],
)
def test_confirmation_classifier_handles_english_and_roman_urdu(text, expected):
    assert graph.classify_confirmation(text) == expected


def test_system_prompt_uses_company_timezone_and_safe_online_payment_guidance():
    prompt = build_system_prompt(company="Safar Express")
    assert "official booking assistant of Safar Express" in prompt
    assert "Asia/Karachi" in prompt
    assert "never claim a payment succeeded" in prompt
    assert "Payment is not handled online" not in prompt


def test_llm_factory_configures_ai_studio_without_network(monkeypatch):
    constructed = {}

    class FakeChatModel:
        def __init__(self, **kwargs):
            constructed.update(kwargs)

    monkeypatch.setattr(llm, "ChatGoogleGenerativeAI", FakeChatModel)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "ai_studio")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-test")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", "test-key")

    model = llm.get_llm()
    assert isinstance(model, FakeChatModel)
    assert constructed == {"model": "gemini-test", "google_api_key": "test-key", "temperature": 0.2}


def test_llm_factory_configures_vertex_with_adc_without_api_key(monkeypatch):
    constructed = {}

    class FakeChatModel:
        def __init__(self, **kwargs):
            constructed.update(kwargs)

    monkeypatch.setattr(llm, "ChatGoogleGenerativeAI", FakeChatModel)
    monkeypatch.setattr(settings, "LLM_PROVIDER", "vertex")
    monkeypatch.setattr(settings, "GOOGLE_CLOUD_PROJECT", "safarai-buildathon")
    monkeypatch.setattr(settings, "GOOGLE_CLOUD_LOCATION", "global")
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-4-hydrogen")

    model = llm.get_llm()
    assert isinstance(model, FakeChatModel)
    assert constructed == {
        "model": "gemini-4-hydrogen",
        "project": "safarai-buildathon",
        "location": "global",
        "vertexai": True,
    }


def test_vertex_provider_requires_project(monkeypatch):
    monkeypatch.setattr(settings, "LLM_PROVIDER", "vertex")
    monkeypatch.setattr(settings, "GOOGLE_CLOUD_PROJECT", "  ")
    with pytest.raises(ValueError, match="GOOGLE_CLOUD_PROJECT is required"):
        llm.get_llm()


def test_list_trips_tool_calls_catalog_and_limits_displayed_results(monkeypatch):
    calls = []
    monkeypatch.setattr(
        tools.catalog,
        "list_trips",
        lambda *args: calls.append(args) or [{"trip_id": trip_id} for trip_id in range(10)],
    )

    result = tools.list_trips.invoke({"from_city": "Islamabad", "to_city": "Lahore", "date": "2026-12-01"})
    assert calls == [("Islamabad", "Lahore", "2026-12-01", None)]
    assert result["count"] == 10
    assert len(result["trips"]) == 8


def test_close_agent_closes_and_resets_checkpoint_pool(monkeypatch):
    closed = []

    class FakePool:
        def close(self):
            closed.append(True)

    monkeypatch.setattr("app.agent.runner._checkpoint_pool", FakePool())
    monkeypatch.setattr("app.agent.runner._checkpointer", object())
    monkeypatch.setattr("app.agent.runner._graph", object())

    from app.agent import runner

    runner.close_agent()
    assert closed == [True]
    assert runner._checkpoint_pool is None
    assert runner._checkpointer is None
    assert runner._graph is None
