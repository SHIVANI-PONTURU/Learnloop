"""Phase 0 tests: config defaults + the Bedrock fallback chain wiring."""
import pytest

from learnloop.config import Settings
from learnloop.llm import get_llm


def test_declared_defaults():
    f = Settings.model_fields
    assert f["domain"].default == "intro_python"
    assert f["mode"].default == "individual"
    assert f["provider"].default == "bedrock"
    assert f["model"].default == "global.anthropic.claude-opus-4-6-v1"
    assert f["primary_backend"].default == "bedrock"
    assert f["fallback_model"].default == "global.anthropic.claude-sonnet-4-6"
    assert f["fallback_backend"].default == "bedrock"


def test_unknown_provider_raises():
    with pytest.raises(ValueError):
        get_llm(Settings(provider="does-not-exist"))


def test_fallback_chain_is_primary_then_fallback():
    from learnloop.llm.bedrock_provider import BedrockProvider

    s = Settings(
        model="m-primary",
        primary_backend="bedrock",
        fallback_model="m-fallback",
        fallback_backend="mantle",
    )
    provider = BedrockProvider(s)
    assert [b.model for b in provider._chain] == ["m-primary", "m-fallback"]
    assert [b.backend for b in provider._chain] == ["bedrock", "mantle"]
