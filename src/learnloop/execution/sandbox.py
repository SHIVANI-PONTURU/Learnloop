"""Sandboxed code execution (Phase 3).

The Phase 1 runner ran code in a host subprocess with only a timeout — fine for
bootstrapping, but NOT isolated. Phase 3 introduces a pluggable ``Sandbox`` with a
hardened **Docker** backend that treats learner/model code as hostile (proposal
§4.9): no network, capped memory/CPU/PIDs, a read-only root filesystem, a non-root
user, dropped Linux capabilities, ``no-new-privileges``, and a wall-clock kill.

``get_sandbox(settings)`` returns the backend named in config. The default is
``"docker"``; ``"subprocess"`` is an explicit, clearly-unsafe dev fallback. We never
silently downgrade isolation — if Docker is selected but unreachable, ``run()``
raises a clear, actionable error instead of quietly executing on the host.
"""
from __future__ import annotations

import logging
import shutil
import subprocess
import time
import uuid
from abc import ABC, abstractmethod

from ..config import Settings, get_settings
from .runner import ExecutionResult, _as_text, _truncate, run_python

logger = logging.getLogger(__name__)


class Sandbox(ABC):
    name: str = "base"

    @abstractmethod
    def run(self, code: str, *, timeout_s: float | None = None) -> ExecutionResult:
        """Execute ``code`` and return an :class:`ExecutionResult`."""
        raise NotImplementedError


class SubprocessSandbox(Sandbox):
    """UNSAFE dev fallback: runs on the host with only a timeout. No isolation."""

    name = "subprocess"

    def __init__(self, settings: Settings):
        self._s = settings
        logger.warning(
            "Using the UNSAFE 'subprocess' sandbox (no isolation). For real isolation, "
            "set LEARNLOOP_SANDBOX=docker with Docker Desktop running."
        )

    def run(self, code: str, *, timeout_s: float | None = None) -> ExecutionResult:
        return run_python(code, timeout_s=timeout_s or self._s.sandbox_timeout_s)


class DockerSandbox(Sandbox):
    """Hardened, ephemeral Docker container. Treats the code as hostile."""

    name = "docker"

    def __init__(self, settings: Settings):
        self._s = settings
        self._image_ready = False

    def _docker(self) -> str:
        exe = shutil.which("docker")
        if not exe:
            raise RuntimeError(
                "Docker not found on PATH. Start Docker Desktop (WSL2), or set "
                "LEARNLOOP_SANDBOX=subprocess for UNSAFE dev mode."
            )
        return exe

    def _ensure_image(self, docker: str) -> None:
        """Make sure the image is local so image pulls don't eat the run timeout."""
        if self._image_ready:
            return
        img = self._s.sandbox_image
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
                [docker, "pull", img], capture_output=True, text=True, timeout=600
            )
            if pull.returncode != 0:
                raise RuntimeError(
                    f"Could not pull sandbox image '{img}': {pull.stderr.strip()}"
                )
        self._image_ready = True

    def _run_args(self, docker: str, name: str) -> list[str]:
        s = self._s
        return [
            docker, "run", "--rm", "-i",
            "--name", name,
            "--network", "none",                       # no network
            "--memory", s.sandbox_memory,
            "--memory-swap", s.sandbox_memory,         # == memory disables swap (hard cap)
            "--cpus", s.sandbox_cpus,
            "--pids-limit", str(s.sandbox_pids),       # fork-bomb cap
            "--read-only",                             # read-only root filesystem
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",  # small writable scratch
            "--cap-drop", "ALL",                       # drop all Linux capabilities
            "--security-opt", "no-new-privileges",
            "--user", "65534:65534",                   # nobody:nogroup
            "-w", "/tmp",
            s.sandbox_image,
            "python", "-I", "-",                        # read the program from stdin
        ]

    def run(self, code: str, *, timeout_s: float | None = None) -> ExecutionResult:
        timeout = timeout_s or self._s.sandbox_timeout_s
        docker = self._docker()
        self._ensure_image(docker)
        name = f"learnloop_run_{uuid.uuid4().hex[:12]}"
        args = self._run_args(docker, name)

        start = time.monotonic()
        try:
            proc = subprocess.run(
                args, input=code, capture_output=True, text=True, timeout=timeout
            )
        except subprocess.TimeoutExpired as exc:
            # Killing `docker run` doesn't stop the container — kill it explicitly.
            subprocess.run([docker, "kill", name], capture_output=True, text=True)
            return ExecutionResult(
                stdout=_truncate(_as_text(exc.stdout)),
                stderr=_truncate(_as_text(exc.stderr)),
                returncode=None,
                timed_out=True,
                duration_s=time.monotonic() - start,
            )

        if proc.returncode == 125:  # `docker run` itself failed (daemon/config), not the code
            raise RuntimeError(
                f"Docker could not start the sandbox: {proc.stderr.strip() or 'unknown error'}. "
                "Is Docker Desktop running?"
            )

        return ExecutionResult(
            stdout=_truncate(proc.stdout),
            stderr=_truncate(proc.stderr),
            returncode=proc.returncode,
            timed_out=False,
            duration_s=time.monotonic() - start,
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
