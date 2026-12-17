"""Is the session-recap model reachable? One real call, no guessing."""
from __future__ import annotations

import os
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from learnloop.config import get_settings
from learnloop.llm.mantle_small import complete_small


SERVER_ENV = Path(__file__).resolve().parents[1] / "deploy" / "server.env"


def _load_server_env() -> str:
    """Read deploy/server.env into this process, for --server-env."""
    if not SERVER_ENV.exists():
        return f"{SERVER_ENV} does not exist"
    for line in SERVER_ENV.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        os.environ[name.strip()] = value.strip().strip('"').strip("'")
    return ""


def main() -> int:
    which = "deploy/server.env (the SERVER's file)" if "--server-env" in sys.argv \
            else ".env (THIS machine)"
    if "--server-env" in sys.argv:
        problem = _load_server_env()
        if problem:
            print(f"FAIL: {problem}")
            return 1

    s = get_settings()
    key = os.environ.get("AWS_BEARER_TOKEN_BEDROCK") or os.environ.get("BEDROCK_API_KEY") or ""

    print(f"Reading configuration from: {which}\n")
    print("Session recap configuration")
    print(f"  memory_enabled          {s.memory_enabled}")
    print(f"  memory_llm_summary      {s.memory_llm_summary}")
    print(f"  memory_summary_model    {s.memory_summary_model or '(not set)'}")
    print(f"  aws_region              {s.aws_region}")
    print(f"  bearer token            {'set, ...' + key[-4:] + f' ({len(key)} chars)' if key else 'NOT SET'}")
    print()

    if not s.memory_llm_summary:
        print("FAIL: memory_llm_summary is off, so no recap is ever requested.")
        return 1
    if not s.memory_summary_model:
        print("FAIL: memory_summary_model is empty, so complete_small() returns immediately.")
        return 1

    non_claude = not s.memory_summary_model.startswith("anthropic.")
    if non_claude and not key:
        print("FAIL: this model id is not on the Messages surface, so it needs a bearer")
        print("      token, and none was found. The AWS credential chain is NOT enough")
        print("      for it, unlike every Claude call.")
        print()
        print("      The two env files are separate and neither is read by the other:")
        print("        .env               this machine, which is what this run just read")
        print("        deploy/server.env  copied to the instance during a deploy only")
        print()
        print("      Setting AWS_BEARER_TOKEN_BEDROCK in deploy/server.env is correct for")
        print("      the SERVER and changes nothing here. To check the server's file")
        print("      without deploying:  python scripts/check_mantle.py --server-env")
        return 1

    print(f"Calling {s.memory_summary_model} ...")
    out = complete_small(
        "Reply with exactly: recap channel OK",
        model=s.memory_summary_model, region=s.aws_region, max_tokens=32,
        system="You follow instructions literally.",
    )
    if not out:
        print("FAIL: the call returned nothing. complete_small() logs the reason at")
        print("      WARNING level; re-run with LEARNLOOP_LOG_LEVEL=DEBUG or check the")
        print("      container log. Common causes: a key from the wrong region, model")
        print("      access not granted for this model in the Bedrock console, or an")
        print("      expired long-term key.")
        return 1

    print(f"OK: {out!r}")
    print("\nThe profile page's session recap will now be written by this model.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
