"""Multi-language runtimes: the recipe table, validation, and grounding rules."""
import re

import pytest

from learnloop.config import Settings
from learnloop.execution.sandbox import (DockerSandbox, LANGUAGES,
                                         SubprocessSandbox, normalise_language)


def test_all_four_languages_have_complete_recipes():
    assert set(LANGUAGES) == {"python", "java", "c", "r"}
    for lang, spec in LANGUAGES.items():
        assert spec["argv"], lang
        assert "tmpfs" in spec, lang


def test_normalise_language_accepts_case_and_rejects_unknown():
    assert normalise_language("Java") == "java"
    assert normalise_language(None) == "python"
    with pytest.raises(ValueError):
        normalise_language("cobol")


def test_c_scratch_is_executable_others_are_not():
    assert "exec" in LANGUAGES["c"]["tmpfs"] and "noexec" not in LANGUAGES["c"]["tmpfs"]
    for lang in ("python", "java", "r"):
        assert "noexec" in LANGUAGES[lang]["tmpfs"], lang


def test_docker_run_args_use_the_language_recipe():
    s = Settings(sandbox="docker")
    box = DockerSandbox(s)
    java = box._run_args("docker", "n1", "java")
    assert "eclipse-temurin:21" in java
    assert "512m" in java
    py = box._run_args("docker", "n2", "python")
    assert s.sandbox_image in py
    assert py[-3:] == ["python", "-I", "-"]


def test_subprocess_sandbox_is_python_only():
    box = SubprocessSandbox(Settings(sandbox="subprocess"))
    with pytest.raises(RuntimeError):
        box.run("int main(){return 0;}", language="c")
    assert box.run("print(2+2)", language="python").stdout.strip() == "4"


def test_switching_language_drops_stale_grounding(tmp_path):
    from learnloop.execution.runner import ExecutionResult
    from learnloop.llm.base import LLMResponse
    from learnloop.orchestration.orchestrator import Orchestrator
    from learnloop.trace import JsonlTraceStore, Tracer

    class StubLLM:
        model = "stub"
        def complete(self, **kw):
            return LLMResponse(text="{}", model="stub")

    class StubSandbox:
        name = "stub"
        def run(self, code, *, timeout_s=None, language="python"):
            return ExecutionResult(stdout="4", stderr="", returncode=0,
                                   timed_out=False, duration_s=0.01)

    settings = Settings(traces_dir=tmp_path, costs_dir=tmp_path / "c",
                        models_dir=tmp_path / "m", memory_dir=tmp_path / "mem")
    orch = Orchestrator(settings, llm=StubLLM(), bid_llm=StubLLM(), sandbox=StubSandbox(),
                        tracer=Tracer("sessLang", JsonlTraceStore(tmp_path)),
                        session_id="sessLang")
    orch.set_code("print(2+2)")
    orch.run_code()
    assert orch.last_result is not None
    orch.set_language("java")
    assert orch.language == "java"
    assert orch.last_result is None and orch._last_evidence == ()
    orch.set_language("java")


def test_stdin_mode_frees_stdin_without_mounting_or_weakening_flags():
    """Interactive code needs stdin for its DATA, so the program travels in the command (base64)."""
    from learnloop.execution.sandbox import DockerSandbox
    box = DockerSandbox(Settings())
    plain = box._run_args("docker", "n1", "python")
    fed = box._run_args("docker", "n2", "python", code="x = input()")

    for flag in ("--network", "--read-only", "--cap-drop", "--security-opt",
                 "--pids-limit", "--user", "--memory", "--tmpfs"):
        assert plain.count(flag) == fed.count(flag), flag
    assert "--network" in fed and fed[fed.index("--network") + 1] == "none"
    assert "-v" not in fed and "--mount" not in fed

    assert plain[-3:] == ["python", "-I", "-"]
    assert fed[-3] == "sh" and fed[-2] == "-c"
    assert "base64 -d > /tmp/main.py" in fed[-1]
    assert "python -I /tmp/main.py" in fed[-1]
    blob = fed[-1].split("echo ")[1].split(" |")[0]
    assert re.fullmatch(r"[A-Za-z0-9+/=]*", blob), blob


def test_every_language_can_be_fed_stdin():
    from learnloop.execution.sandbox import DockerSandbox
    box = DockerSandbox(Settings())
    for lang in LANGUAGES:
        cmd = box._run_args("docker", "n", lang, code="print(1)")[-1]
        assert "base64 -d >" in cmd and LANGUAGES[lang]["file"] in cmd, lang
