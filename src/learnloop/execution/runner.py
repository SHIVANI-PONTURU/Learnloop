"""Minimal Python code runner for LearnLoop."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TIMEOUT_S = 5.0
_MAX_CAPTURE = 8000


@dataclass
class ExecutionResult:
    stdout: str
    stderr: str
    returncode: int | None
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
    """Run ``code`` as a Python script in a subprocess. NOT sandboxed (see module note)."""
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="learnloop_run_") as tmp:
        script = Path(tmp) / "main.py"
        script.write_text(code, encoding="utf-8")
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(script)],
                input=stdin.encode("utf-8"),
                capture_output=True,
                timeout=timeout_s,
                cwd=tmp,
            )
            return ExecutionResult(
                stdout=_truncate(_as_text(proc.stdout)),
                stderr=_truncate(_as_text(proc.stderr)),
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
