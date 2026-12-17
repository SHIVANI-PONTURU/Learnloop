"""A small-model call on the Bedrock Mantle endpoint, for cheap side tasks."""
from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

_TIMEOUT_S = 20


def _mantle_host(region: str) -> str:
    return f"https://bedrock-mantle.{region}.api.aws"


def _bearer() -> str:
    """The Mantle API key."""
    return (os.environ.get("AWS_BEARER_TOKEN_BEDROCK")
            or os.environ.get("BEDROCK_API_KEY")
            or "")


def complete_small(prompt: str, *, model: str, region: str,
                   max_tokens: int = 220, system: str = "") -> str:
    """One short completion, or "" on any problem."""
    model = (model or "").strip()
    if not model:
        return ""
    if "." not in model:
        logger.warning("memory summary model %r has no provider prefix, skipping", model)
        return ""

    try:
        if model.startswith("anthropic."):
            return _via_sdk(prompt, model=model, region=region,
                            max_tokens=max_tokens, system=system)
        return _via_openai_surface(prompt, model=model, region=region,
                                   max_tokens=max_tokens, system=system)
    except Exception as exc:  # noqa: BLE001
        logger.warning("small-model call failed (%s: %s)", type(exc).__name__, exc)
        return ""


def _via_sdk(prompt: str, *, model: str, region: str, max_tokens: int, system: str) -> str:
    """Claude ids go through the Messages surface, via the Mantle SDK client."""
    import anthropic
    cls = getattr(anthropic, "AnthropicBedrockMantle", None)
    if cls is None:
        raise ImportError('needs: pip install -U "anthropic[bedrock]"')
    kwargs = {"aws_region": region}
    key = _bearer()
    if key:
        kwargs["api_key"] = key
    client = cls(**kwargs)
    resp = client.messages.create(
        model=model, max_tokens=max_tokens,
        system=system or anthropic.NOT_GIVEN,
        messages=[{"role": "user", "content": prompt}],
    )
    parts = [b.text for b in getattr(resp, "content", []) if getattr(b, "type", "") == "text"]
    return "\n".join(parts).strip()


def _via_openai_surface(prompt: str, *, model: str, region: str,
                        max_tokens: int, system: str) -> str:
    """Everything else goes through Mantle's OpenAI-compatible surface."""
    key = _bearer()
    if not key:
        raise RuntimeError(
            "a Mantle API key is required for non-Claude models; set "
            "AWS_BEARER_TOKEN_BEDROCK (or BEDROCK_API_KEY)")
    messages = ([{"role": "system", "content": system}] if system else []) + \
               [{"role": "user", "content": prompt}]
    body = json.dumps({"model": model, "messages": messages,
                       "max_tokens": max_tokens, "temperature": 0.2}).encode("utf-8")
    req = urllib.request.Request(
        f"{_mantle_host(region)}/v1/chat/completions", data=body, method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=_TIMEOUT_S) as resp:
        doc = json.loads(resp.read().decode("utf-8"))
    choices = doc.get("choices") or []
    if not choices:
        return ""
    return (choices[0].get("message", {}).get("content") or "").strip()
