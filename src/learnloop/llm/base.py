"""Provider-agnostic LLM interface.

LearnLoop must stay swappable across model providers (Anthropic by default, with
local Ollama or OpenAI available as fallback / comparison conditions). Every
phase talks to this interface, never to a vendor SDK directly, so the
orchestration code never hard-codes a provider.

``LLMResponse`` deliberately captures the metadata the trace and the
reproducibility report need: the model string the provider actually resolved to,
the stop reason, token usage, and the untouched raw response.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

# A chat message, e.g. {"role": "user", "content": "..."}.
Message = dict[str, Any]


@dataclass
class LLMResponse:
    """Normalised result of a single completion across all providers."""

    text: str
    model: str                       # the model string the provider actually used
    stop_reason: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    raw: Any = None                  # untouched provider response, for the trace


class LLMProvider(ABC):
    """Minimal surface every provider implements."""

    name: str = "base"

    @abstractmethod
    def complete(
        self,
        *,
        messages: list[Message],
        system: str | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        """Run a single non-streaming completion and return an ``LLMResponse``."""
        raise NotImplementedError
