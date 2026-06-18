"""Minimal Python code runner for LearnLoop.

⚠️  TEMPORARY / NOT ISOLATED.  This runs code in a subprocess on the host with
only a timeout and a throwaway working directory. It is enough to let the Phase 1
tutor ground its claims in REAL execution output, but it provides NO security
isolation. **Phase 3 replaces it** with a network-isolated, resource-capped
sandbox (the proposal's §4.9 — untrusted code must be treated as hostile). Do not
run untrusted third-party code through this; in Phase 1 it runs the learner's own
intro-Python code on a single machine.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT_S = 5.0
_MAX_CAPTURE = 8000  # truncate very long output so it never floods the prompt


@dataclass
class ExecutionResult:
    stdout: str
    stderr: str
    returncode: int | None  # None when it timed out
    timed_out: bool
    duration_s: float

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    def summary(self) -> str:
        """Compact, LLM-readable rendering used as grounding context."""
        head = (
            f"TIMED OUT after {self.duration_s:.1f}s"
            if self.timed_out
            else f"exit code: {self.returncode}"
        )
        out = self.stdout if self.stdout.strip() else "(empty)"
        err = self.stderr if self.stderr.strip() else "(empty)"
        return f"{head}\nstdout:\n{out}\nstderr:\n{err}"


def _truncate(s: str) -> str:
    if len(s) > _MAX_CAPTURE:
        return s[:_MAX_CAPTURE] + f"\n...[truncated {len(s) - _MAX_CAPTURE} chars]"
    return s


def _as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def run_python(
    code: str,
    *,
    stdin: str = "",
    timeout_s: float = DEFAULT_TIMEOUT_S,
) -> ExecutionResult:
    """Run ``code`` as a Python script in a subprocess. NOT sandboxed (see module note).

    Returns an :class:`ExecutionResult` capturing stdout, stderr, exit code, and
    whether it timed out. ``python -I`` is used for a little hardening (ignores
    ``PYTHON*`` env vars and the user site-packages) — not a security boundary.
    """
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="learnloop_run_") as tmp:
        script = Path(tmp) / "main.py"
        script.write_text(code, encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(script)],
                input=stdin,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                cwd=tmp,
            )
            return ExecutionResult(
                stdout=_truncate(proc.stdout),
                stderr=_truncate(proc.stderr),
                returncode=proc.returncode,
                timed_out=False,
                duration_s=time.monotonic() - start,
            )
        except subprocess.TimeoutExpired as exc:
            return ExecutionResult(
                stdout=_truncate(_as_text(exc.stdout)),
                stderr=_truncate(_as_text(exc.stderr)),
                returncode=None,
                timed_out=True,
                duration_s=time.monotonic() - start,
            )
