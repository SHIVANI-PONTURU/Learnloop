"""Amazon Bedrock implementation of ``LLMProvider`` with client-side fallback.

Opus 4.6 and Sonnet 4.6 live on two different Bedrock surfaces, so each is wrapped
in a ``_Backend`` (one SDK client + one model id):

  * Opus 4.6  -> the "Claude in Amazon Bedrock" (Mantle) endpoint, via
                 ``AnthropicBedrockMantle``, model id ``anthropic.claude-opus-4-8``.
  * Sonnet 4.6 -> the legacy InvokeModel endpoint, via ``AnthropicBedrock``,
                  model id ``global.anthropic.claude-sonnet-4-6``.

Both expose the same Messages API (``client.messages.create``). The backends are
chained: the primary is tried first, and on any API error we fall back to the
next one. Bedrock has no server-side fallback, so this client-side chain is the
supported pattern.

Credentials and region come from the standard AWS chain (env vars
``AWS_ACCESS_KEY_ID`` / ``AWS_SECRET_ACCESS_KEY`` / ``AWS_SESSION_TOKEN`` or
``~/.aws/credentials``). ``aws_region`` is passed explicitly because the Bedrock
SDK does not read the region from ``~/.aws/config``.
"""
from __future__ import annotations

import logging
from typing import Any

from ..config import Settings
from .base import LLMProvider, LLMResponse, Message

logger = logging.getLogger(__name__)


def _make_client(backend: str, region: str):
    """Construct the right Bedrock SDK client for a backend kind."""
    try:
        import anthropic
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            'Bedrock support requires: pip install -U "anthropic[bedrock]"'
        ) from exc

    if backend == "mantle":
        cls = getattr(anthropic, "AnthropicBedrockMantle", None)
        if cls is None:
            raise ImportError(
                "Your 'anthropic' SDK lacks AnthropicBedrockMantle (needed for Opus 4.8 "
                'on Bedrock). Upgrade with: pip install -U "anthropic[bedrock]".'
            )
        return cls(aws_region=region)

    if backend in ("bedrock", "legacy"):
        cls = getattr(anthropic, "AnthropicBedrock", None)
        if cls is None:  # pragma: no cover
            raise ImportError('Install Bedrock support: pip install -U "anthropic[bedrock]".')
        return cls(aws_region=region)

    raise ValueError(
        f"Unknown Bedrock backend '{backend}'. Use 'mantle' (Opus 4.8) or 'bedrock' (Sonnet 4.6)."
    )


class _Backend:
    """One concrete (client, model) target. The client is created lazily."""

    def __init__(self, backend: str, model: str, region: str):
        self.backend = backend
        self.model = model
        self.region = region
        self._client = None

    def client(self):
        if self._client is None:
            self._client = _make_client(self.backend, self.region)
        return self._client


class BedrockProvider(LLMProvider):
    name = "bedrock"

    def __init__(self, settings: Settings):
        self._settings = settings
        # Primary first, then fallback(s).
        self._chain = [
            _Backend(settings.primary_backend, settings.model, settings.aws_region),
            _Backend(settings.fallback_backend, settings.fallback_model, settings.aws_region),
        ]
        self.model = settings.model  # the primary, for reporting

    def complete(
        self,
        *,
        messages: list[Message],
        system: str | None = None,
        max_tokens: int | None = None,
        thinking: str | None = None,
        effort: str | None = None,
        **kwargs: Any,
    ) -> LLMResponse:
        s = self._settings
        last_exc: Exception | None = None

        for i, be in enumerate(self._chain):
            params: dict[str, Any] = {
                "model": be.model,
                "max_tokens": max_tokens or s.max_tokens,
                "messages": messages,
            }
            if system:
                params["system"] = system

            mode = thinking if thinking is not None else s.thinking
            if mode == "adaptive":
                params["thinking"] = {"type": "adaptive"}
                params["output_config"] = {"effort": effort or s.effort}

            params.update(kwargs)

            try:
                resp = be.client().messages.create(**params)
            except Exception as exc:
                last_exc = exc
                has_more = i < len(self._chain) - 1
                logger.warning(
                    "Bedrock backend '%s' (%s) failed: %s%s",
                    be.backend,
                    be.model,
                    exc,
                    " — falling back" if has_more else "",
                )
                continue

            text = "".join(
                b.text for b in resp.content if getattr(b, "type", None) == "text"
            )
            usage: dict[str, int] = {}
            if getattr(resp, "usage", None) is not None:
                usage = {
                    "input_tokens": getattr(resp.usage, "input_tokens", 0),
                    "output_tokens": getattr(resp.usage, "output_tokens", 0),
                }
            return LLMResponse(
                text=text,
                model=getattr(resp, "model", be.model),
                stop_reason=getattr(resp, "stop_reason", None),
                usage=usage,
                raw=resp,
            )

        raise RuntimeError(
            f"All Bedrock backends failed. Last error: "
            f"{type(last_exc).__name__}: {last_exc}"
        ) from last_exc
