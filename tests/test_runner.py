"""Phase 1 tests for the code runner. Local subprocess only — no network."""
from learnloop.execution.runner import run_python


def test_captures_stdout():
    r = run_python("print(2 + 2)")
    assert r.ok
    assert r.stdout.strip() == "4"
    assert r.returncode == 0
    assert not r.timed_out


def test_captures_error_and_nonzero_exit():
    r = run_python("raise ValueError('boom')")
    assert not r.ok
    assert r.returncode != 0
    assert "ValueError" in r.stderr
    assert "boom" in r.stderr


def test_timeout_is_flagged():
    r = run_python("while True:\n    pass\n", timeout_s=1.0)
    assert r.timed_out
    assert r.returncode is None
    assert not r.ok


def test_summary_mentions_exit_and_streams():
    r = run_python("print('hi')")
    s = r.summary()
    assert "exit code: 0" in s
    assert "stdout:" in s and "stderr:" in s
