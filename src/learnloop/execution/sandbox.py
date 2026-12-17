"""Sandboxed code execution (Phase 3)."""
from __future__ import annotations

import base64
import logging
import shutil
import subprocess
import time
import uuid
from abc import ABC, abstractmethod

from ..config import Settings, get_settings
from ..monitoring import get_metrics
from .runner import ExecutionResult, _as_text, _truncate, run_python

logger = logging.getLogger(__name__)


LANGUAGES: dict[str, dict] = {
    "python": {"image": None, "argv": ["python", "-I", "-"],
               "tmpfs": "/tmp:rw,noexec,nosuid,size=64m",
               "file": "/tmp/main.py", "exec": "python -I /tmp/main.py"},
    "java":   {"image": "eclipse-temurin:21",
               "argv": ["sh", "-c", "cat > /tmp/Main.java && java /tmp/Main.java"],
               "tmpfs": "/tmp:rw,noexec,nosuid,size=128m",
               "memory": "512m", "timeout_s": 20.0,
               "file": "/tmp/Main.java", "exec": "java /tmp/Main.java"},
    "c":      {"image": "gcc:13",
               "argv": ["sh", "-c", "cat > /tmp/main.c && gcc -O0 -o /tmp/a.out /tmp/main.c && /tmp/a.out"],
               "tmpfs": "/tmp:rw,exec,nosuid,size=128m",
               "timeout_s": 15.0,
               "file": "/tmp/main.c",
               "exec": "gcc -O0 -o /tmp/a.out /tmp/main.c && /tmp/a.out"},
    "r":      {"image": "r-base:4.4.2",
               "argv": ["sh", "-c", "cat > /tmp/main.R && Rscript /tmp/main.R"],
               "tmpfs": "/tmp:rw,noexec,nosuid,size=128m",
               "timeout_s": 15.0,
               "file": "/tmp/main.R", "exec": "Rscript /tmp/main.R"},
}


def _stdin_argv(lang: str, code: str) -> list[str]:
    """Command that delivers the program WITHOUT consuming container stdin."""
    spec = LANGUAGES[lang]
    blob = base64.b64encode(code.encode("utf-8")).decode("ascii")
    return ["sh", "-c", f"echo {blob} | base64 -d > {spec['file']} && {spec['exec']}"]


def normalise_language(language: str | None) -> str:
    lang = (language or "python").strip().lower()
    if lang not in LANGUAGES:
        raise ValueError(f"unsupported language '{language}'. Supported: {', '.join(LANGUAGES)}")
    return lang


class Sandbox(ABC):
    name: str = "base"

    @abstractmethod
    def run(self, code: str, *, timeout_s: float | None = None,
            language: str = "python", stdin: str | None = None) -> ExecutionResult:
        """Execute ``code`` and return an :class:`ExecutionResult`."""
        raise NotImplementedError


class SubprocessSandbox(Sandbox):
    """UNSAFE dev fallback: runs on the host with only a timeout."""

    name = "subprocess"

    def __init__(self, settings: Settings):
        self._s = settings
        logger.warning(
            "Using the UNSAFE 'subprocess' sandbox (no isolation). For real isolation, "
            "set LEARNLOOP_SANDBOX=docker with Docker Desktop running."
        )

    def run(self, code: str, *, timeout_s: float | None = None,
            language: str = "python", stdin: str | None = None) -> ExecutionResult:
        lang = normalise_language(language)
        if lang != "python":
            raise RuntimeError(
                f"The subprocess sandbox only runs Python; '{lang}' needs the Docker "
                "sandbox (LEARNLOOP_SANDBOX=docker with Docker Desktop running)."
            )
        return run_python(code, stdin=stdin or "",
                          timeout_s=timeout_s or self._s.sandbox_timeout_s)


class DockerSandbox(Sandbox):
    """Hardened, ephemeral Docker container. Treats the code as hostile."""

    name = "docker"

    def __init__(self, settings: Settings):
        self._s = settings
        self._images_ready: set[str] = set()

    def _docker(self) -> str:
        exe = shutil.which("docker")
        if not exe:
            raise RuntimeError(
                "Docker not found on PATH. Start Docker Desktop (WSL2), or set "
                "LEARNLOOP_SANDBOX=subprocess for UNSAFE dev mode."
            )
        return exe

    def _ensure_image(self, docker: str, img: str) -> None:
        """Make sure the image is local so image pulls don't eat the run timeout."""
        if img in self._images_ready:
            return
        inspect = subprocess.run(
            [docker, "image", "inspect", img], capture_output=True, text=True
        )
        if inspect.returncode != 0:
            err = (inspect.stderr or "").lower()
            if ("cannot connect" in err or "daemon" in err or "pipe" in err) and "no such image" not in err:
                raise RuntimeError(
                    "Docker daemon not reachable. Start Docker Desktop (WSL2), or set "
                    "LEARNLOOP_SANDBOX=subprocess for UNSAFE dev mode."
                )
            pull = subprocess.run(
                [docker, "pull", img], capture_output=True, text=True, timeout=900
            )
            if pull.returncode != 0:
                raise RuntimeError(
                    f"Could not pull sandbox image '{img}': {pull.stderr.strip()}"
                )
        self._images_ready.add(img)

    def _run_args(self, docker: str, name: str, lang: str,
                  *, code: str | None = None) -> list[str]:
        """``code`` is passed only when stdin must stay free for test data."""
        s = self._s
        spec = LANGUAGES[lang]
        tail = _stdin_argv(lang, code) if code is not None else spec["argv"]
        return [
            docker, "run", "--rm", "-i",
            "--name", name,
            "--network", "none",
            "--memory", spec.get("memory") or s.sandbox_memory,
            "--memory-swap", spec.get("memory") or s.sandbox_memory,
            "--cpus", s.sandbox_cpus,
            "--pids-limit", str(s.sandbox_pids),
            "--read-only",
            "--tmpfs", spec["tmpfs"],
            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--user", "65534:65534",
            "-w", "/tmp",
            spec["image"] or s.sandbox_image,
            *tail,
        ]

    def run(self, code: str, *, timeout_s: float | None = None,
            language: str = "python", stdin: str | None = None) -> ExecutionResult:
        lang = normalise_language(language)
        spec = LANGUAGES[lang]
        timeout = timeout_s or spec.get("timeout_s") or self._s.sandbox_timeout_s
        docker = self._docker()
        self._ensure_image(docker, spec["image"] or self._s.sandbox_image)
        name = f"learnloop_run_{uuid.uuid4().hex[:12]}"
        feeding = stdin is not None
        args = self._run_args(docker, name, lang, code=code if feeding else None)

        metrics = get_metrics()
        start = time.monotonic()
        try:
            if feeding:
                proc = subprocess.run(
                    args, input=stdin.encode("utf-8"),
                    capture_output=True, timeout=timeout
                )
                out, err = _as_text(proc.stdout), _as_text(proc.stderr)
            else:
                proc = subprocess.run(
                    args, input=code, capture_output=True, text=True, timeout=timeout
                )
                out, err = proc.stdout, proc.stderr
        except subprocess.TimeoutExpired as exc:
            subprocess.run([docker, "kill", name], capture_output=True, text=True)
            elapsed = time.monotonic() - start
            metrics.sandbox_run(language=lang, duration_s=elapsed, ok=False, timed_out=True)
            return ExecutionResult(
                stdout=_truncate(_as_text(exc.stdout)),
                stderr=_truncate(_as_text(exc.stderr)),
                returncode=None,
                timed_out=True,
                duration_s=elapsed,
            )

        if proc.returncode == 125:
            metrics.sandbox_error(language=lang, error=(err or "").strip()[:200] or "unknown")
            raise RuntimeError(
                f"Docker could not start the sandbox: {err.strip() or 'unknown error'}. "
                "Is Docker Desktop running?"
            )

        elapsed = time.monotonic() - start
        metrics.sandbox_run(language=lang, duration_s=elapsed,
                            ok=proc.returncode == 0, timed_out=False)
        return ExecutionResult(
            stdout=_truncate(out),
            stderr=_truncate(err),
            returncode=proc.returncode,
            timed_out=False,
            duration_s=elapsed,
        )


def get_sandbox(settings: Settings | None = None) -> Sandbox:
    settings = settings or get_settings()
    kind = settings.sandbox.lower()
    if kind == "docker":
        return DockerSandbox(settings)
    if kind in ("subprocess", "unsafe"):
        return SubprocessSandbox(settings)
    raise ValueError(
        f"Unknown sandbox '{settings.sandbox}'. Use 'docker' (isolated) or 'subprocess' (UNSAFE)."
    )
