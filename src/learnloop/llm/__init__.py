"""LLM provider factory.

``get_llm()`` returns the provider selected in settings. Keeping construction
behind a factory means the rest of LearnLoop never imports a vendor SDK directly,
and the Opus-4.8 → Sonnet-4.6 fallback chain lives in one place.
"""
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
