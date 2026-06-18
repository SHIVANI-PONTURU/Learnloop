"""Phase 0 smoke test: prove the Bedrock fallback chain is reachable.

Run:
    python scripts/smoke_test.py

Requires AWS credentials with Bedrock model access (env vars or ~/.aws/credentials)
and a region that serves the models. Makes one cheap call and prints the resolved
model, token usage, and reply. If the primary (Opus 4.8) errors, the provider
automatically falls back to Sonnet 4.6 — the "Resolved model" line tells you which
one actually answered.
"""
from __future__ import annotations

from learnloop.config import get_settings
from learnloop.llm import get_llm


def main() -> int:
    settings = get_settings()
    print(f"Provider : {settings.provider}")
    print(f"Region   : {settings.aws_region}")
    print(f"Primary  : {settings.model}  (backend: {settings.primary_backend})")
    print(f"Fallback : {settings.fallback_model}  (backend: {settings.fallback_backend})")

    try:
        llm = get_llm(settings)
    except Exception as exc:
        print(f"\n[FAILED] Could not initialise provider: {exc}")
        return 1

    try:
        resp = llm.complete(
            system="You are a setup probe for the LearnLoop project.",
            messages=[
                {"role": "user", "content": "Reply with exactly: LearnLoop Phase 0 OK"}
            ],
            max_tokens=32,
        )
    except Exception as exc:
        print(f"\n[FAILED] All Bedrock backends failed: {type(exc).__name__}: {exc}")
        print("Check: AWS credentials set, region correct, and Bedrock model access")
        print("granted for Opus 4.8 and Sonnet 4.6 in the AWS console.")
        return 1

    print("\n--- Response ---")
    print(f"Resolved model : {resp.model}")
    print(f"Stop reason    : {resp.stop_reason}")
    print(f"Token usage    : {resp.usage}")
    print(f"Text           : {resp.text!r}")
    print("\n[OK] Bedrock reachable. Phase 0 environment is ready.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
