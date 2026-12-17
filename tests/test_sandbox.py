"""Phase 3 tests for the sandbox layer. Docker-independent, no daemon needed."""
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
    r = SubprocessSandbox(Settings()).run("print(6 * 7)")
    assert r.ok
    assert r.stdout.strip() == "42"
