"""Tests for explicit planner backend selection."""

import io
import json
import sys

import pytest

from src.agents import react_agent
from src.agents.react_agent import OfflineBackend


def test_offline_backend_requires_explicit_offline_provider(monkeypatch) -> None:
    monkeypatch.setattr(react_agent, "MODEL_PROVIDER", "offline")
    assert isinstance(react_agent.configured_backend(), OfflineBackend)


def test_openai_provider_without_key_fails_instead_of_using_offline(
    monkeypatch,
) -> None:
    monkeypatch.setattr(react_agent, "MODEL_PROVIDER", "openai")
    monkeypatch.setattr(react_agent, "OPENAI_API_KEY", None)

    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        react_agent.configured_backend()


def test_unknown_provider_fails_instead_of_using_offline(monkeypatch) -> None:
    monkeypatch.setattr(react_agent, "MODEL_PROVIDER", "not-a-provider")

    with pytest.raises(ValueError, match="P2P_MODEL_PROVIDER"):
        react_agent.configured_backend()


def test_ollama_keep_alive_is_sent_with_local_request(monkeypatch) -> None:
    monkeypatch.setattr(react_agent, "MODEL_PROVIDER", "ollama")
    monkeypatch.setattr(react_agent, "OLLAMA_KEEP_ALIVE", "30s")
    observed = {}

    def fake_urlopen(request, timeout):
        observed.update(json.loads(request.data))
        return io.BytesIO(
            b'{"message":{"content":"{\\"action\\":\\"hold\\",\\"reason\\":\\"test\\"}"}}'
        )

    monkeypatch.setattr(react_agent.urllib.request, "urlopen", fake_urlopen)
    decision, _, _ = react_agent.OpenAICompatibleBackend().decide({})
    assert decision.action == "hold"
    assert observed["keep_alive"] == "30s"
    assert observed["format"] == react_agent.ollama_decision_schema({})


def test_ollama_schema_constrains_open_two_way_actions() -> None:
    two_way = {
        "purchase_order": {"matching_type": "two_way"},
        "invoice": {"status": "open"},
    }
    schema = react_agent.ollama_decision_schema(two_way)
    assert list(schema["properties"]) == ["reason", "action"]
    assert schema["properties"]["action"]["enum"] == ["clear", "hold"]
    two_way["invoice"]["status"] = "held"
    assert "enum" not in react_agent.ollama_decision_schema(two_way)["properties"]["action"]


def test_invoice_llm_evaluation_rejects_nonlocal_endpoints() -> None:
    from experiments.independent_invoice_llm import local_model_info

    with pytest.raises(ValueError, match="loopback"):
        local_model_info("https://example.com/v1", "model")
    with pytest.raises(ValueError, match="Credentials"):
        local_model_info("http://user:pass@localhost:11434/v1", "model")


def test_invoice_llm_evaluation_records_installed_model_digest(monkeypatch) -> None:
    from experiments import independent_invoice_llm

    def fake_urlopen(url, timeout):
        assert url == "http://127.0.0.1:11434/api/tags"
        return io.BytesIO(b'{"models":[{"name":"example","digest":"abc123"}]}')

    monkeypatch.setattr(independent_invoice_llm.urllib.request, "urlopen", fake_urlopen)
    assert independent_invoice_llm.local_model_info(
        "http://127.0.0.1:11434/v1", "example"
    ) == {"name": "example", "digest": "abc123"}
    with pytest.raises(ValueError, match="unavailable"):
        independent_invoice_llm.local_model_info("http://127.0.0.1:11434/v1", "other")


@pytest.mark.parametrize(
    "extra",
    [[], ["--output", "results/independent_invoice_llm_development.json"]],
)
def test_policy_run_does_not_overwrite_original_result(monkeypatch, extra) -> None:
    from experiments import independent_invoice_llm

    original = independent_invoice_llm.ROOT / "results/independent_invoice_llm_development.json"
    if extra:
        extra = ["--output", str(original)]
    monkeypatch.setattr(
        sys, "argv", ["runner", "--split", "development", "--enforce-policy", *extra]
    )
    with pytest.raises(SystemExit) as exc:
        independent_invoice_llm.main()
    assert exc.value.code == 2
