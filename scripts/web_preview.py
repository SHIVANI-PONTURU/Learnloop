"""Preview-panel launcher: like scripts/web.py but honours the PORT env var."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

import uvicorn


def _docker_is_up(timeout_s: float = 6.0) -> tuple[bool, str]:
    """Is a Docker daemon actually reachable right now?"""
    exe = shutil.which("docker")
    if exe is None:
        return False, "the docker CLI is not on PATH"
    try:
        proc = subprocess.run(
            [exe, "info", "--format", "{{.ServerVersion}}"],
            capture_output=True, text=True, timeout=timeout_s,
        )
    except subprocess.TimeoutExpired:
        return False, f"`docker info` did not answer within {timeout_s:.0f}s"
    except OSError as exc:
        return False, f"could not run `docker info` ({exc.__class__.__name__})"
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        first = detail[0] if detail else f"exit code {proc.returncode}"
        return False, f"`docker info` failed: {first}"
    return True, f"Docker {proc.stdout.strip() or 'daemon'} reachable"


def _choose_sandbox() -> None:
    if os.environ.get("LEARNLOOP_SANDBOX"):
        print(f"[web_preview] sandbox: {os.environ['LEARNLOOP_SANDBOX']} "
              "(from LEARNLOOP_SANDBOX, left alone)", file=sys.stderr)
        return

    ok, why = _docker_is_up()
    if ok:
        os.environ["LEARNLOOP_SANDBOX"] = "docker"
        print(f"[web_preview] sandbox: docker ({why})", file=sys.stderr)
        return

    os.environ["LEARNLOOP_SANDBOX"] = "subprocess"
    print(f"[web_preview] sandbox: subprocess -- UNSAFE, runs learner code on "
          f"this host with no isolation. Chosen because {why}. Start Docker "
          f"Desktop and restart to get real containment.", file=sys.stderr)


if __name__ == "__main__":
    _choose_sandbox()
    port = int(os.environ.get("PORT", "8010"))
    uvicorn.run("learnloop.web.app:app", host="127.0.0.1", port=port)
