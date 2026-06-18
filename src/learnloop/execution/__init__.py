"""Code execution for LearnLoop.

Phase 1 shipped a minimal, NON-isolated subprocess runner (``run_python``). Phase 3
adds a pluggable ``Sandbox`` with a hardened Docker backend; ``get_sandbox()`` picks
the backend from config (default ``docker``; ``subprocess`` is the unsafe dev fallback).
"""
from .runner import DEFAULT_TIMEOUT_S, ExecutionResult, run_python
from .sandbox import DockerSandbox, Sandbox, SubprocessSandbox, get_sandbox

__all__ = [
    "ExecutionResult",
    "run_python",
    "DEFAULT_TIMEOUT_S",
    "Sandbox",
    "DockerSandbox",
    "SubprocessSandbox",
    "get_sandbox",
]
