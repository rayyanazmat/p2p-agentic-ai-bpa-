"""Tests for explicit planner backend selection."""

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
