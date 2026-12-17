"""Provider-agnostic LLM interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

Message = dict[str, Any]


@dataclass
class LLMResponse:
    """Normalised result of a single completion across all providers."""

    text: str
    model: str
    stop_reason: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    raw: Any = None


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
