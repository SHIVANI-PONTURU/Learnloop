"""LLM provider factory."""
from __future__ import annotations

from ..config import Settings, get_settings
from .base import LLMProvider, LLMResponse, Message

__all__ = ["LLMProvider", "LLMResponse", "Message", "get_llm"]


def get_llm(settings: Settings | None = None) -> LLMProvider:
    settings = settings or get_settings()
    provider = settings.provider.lower()
    if provider == "bedrock":
        from .bedrock_provider import BedrockProvider

        return BedrockProvider(settings)
    raise ValueError(
        f"Unknown provider '{settings.provider}'. Phase 0 ships the 'bedrock' provider."
    )
