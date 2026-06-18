"""Phase 3 tests for the sandbox layer. Docker-independent — no daemon needed.

The Docker backend's *containment* is validated separately by
scripts/validate_sandbox.py (which needs Docker running); these unit tests cover
the factory wiring and the host-side subprocess backend only.
"""
import pytest

from learnloop.config import Settings
from learnloop.execution import DockerSandbox, SubprocessSandbox, get_sandbox


def test_default_sandbox_is_docker():
    assert Settings.model_fields["sandbox"].default == "docker"


def test_factory_selects_backend():
    assert isinstance(get_sandbox(Settings(sandbox="docker")), DockerSandbox)
    assert isinstance(get_sandbox(Settings(sandbox="subprocess")), SubprocessSandbox)


def test_unknown_sandbox_raises():
    with pytest.raises(ValueError):
        get_sandbox(Settings(sandbox="nope"))


def test_subprocess_sandbox_runs_code():
    # The subprocess backend executes on the host, so this needs no Docker.
    r = SubprocessSandbox(Settings()).run("print(6 * 7)")
    assert r.ok
    assert r.stdout.strip() == "42"
