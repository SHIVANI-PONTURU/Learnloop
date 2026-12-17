"""Build items B4 (metric export) and B5 (hidden-test runner)."""
from learnloop.analysis.hidden_tests import (TASKS, build_script, final_code,
                                             parse_output, run_hidden_tests, score)
from learnloop.analysis.metrics import session_metrics
from learnloop.trace import event_types as et
from learnloop.trace.event import TraceEvent

_N = [0]


def ev(type_, actor="learner", payload=None, refs=None, caused_by=None, ts=None):
    _N[0] += 1
    return TraceEvent(id=f"e{_N[0]:03d}", ts=ts or f"2026-08-02T10:{_N[0]:02d}:00+00:00",
                      session_id="grp_test", actor=actor, type=type_,
                      payload=payload or {}, caused_by=caused_by, refs=refs or [])


def msg(who, text):
    return ev(et.LEARNER_MESSAGE, payload={"text": text, "learner": who})


def edit(who, code):
    return ev(et.CODE_UPDATED, payload={"code": code, "learner": who})


def run(who, *, ok=True, stdout="all tests passed", stderr=""):
    return ev(et.TOOL_RESULT, actor="runner",
              payload={"stdout": stdout, "stderr": stderr,
                       "returncode": 0 if ok else 1, "timed_out": False,
                       "learner": who})


def says(agent, text, *, confidence=0.7, grounded=False, grounded_in=(), source=None):
    m = ev(et.TUTOR_MESSAGE, actor=agent, payload={"text": text, "agent": agent})
    payload = {"agent": agent, "confidence": confidence, "grounded": grounded,
               "grounded_in": list(grounded_in), "hint_level": 0, "turn": 0}
    if source is not None:
        payload["grounding_source"] = source
    c = ev(et.CONFIDENCE_STATEMENT, actor=agent, refs=[m.id], payload=payload)
    return [m, c]


def test_a_bare_ack_is_worth_almost_nothing_next_to_a_reasoning_turn():
    """The plan is explicit: "I think the loop stops one short" must not weigh the same as "ok"."""
    out = session_metrics([msg("alice", "ok"), msg("alice", "sure"), msg("alice", "thanks"),
                           msg("bob", "I think the inner loop runs one index too far, "
                                      "because j reaches len(nums)")])
    by = {m["member"]: m for m in out["members"]}
    assert by["bob"]["substance_weight"] > by["alice"]["substance_weight"]
    assert by["alice"]["acknowledgements"] == 3
    assert by["bob"]["substantive_messages"] == 1


def test_entropy_is_one_for_an_even_split_and_low_for_a_monopoly():
    even = session_metrics([edit("alice", "a=1"), edit("bob", "b=2")])
    assert even["session"]["participation_entropy_normalised"] == 1.0

    lopsided = session_metrics([edit("alice", "a=1"), edit("alice", "a=2"),
                                edit("alice", "a=3"), edit("alice", "a=4"),
                                msg("bob", "ok")])
    assert lopsided["session"]["participation_entropy_normalised"] < 0.3


def test_entropy_is_none_for_a_single_contributor():
    """A one-person distribution has no equity to measure, and reporting 0 or 1 there would be a."""
    out = session_metrics([msg("alice", "hello"), edit("alice", "x=1")])
    assert out["session"]["participation_entropy_normalised"] is None
    assert out["session"]["gini"] is None


def test_runs_and_hints_are_attributed_per_member():
    """Neither was attributed before 2026-08-02, so "code runs per member" (a pilot gate) and "who."""
    out = session_metrics([
        run("alice"), run("alice"), run("bob"),
        ev(et.HINT_ESCALATED, payload={"from_level": 0, "to_level": 1, "learner": "bob"}),
    ])
    by = {m["member"]: m for m in out["members"]}
    assert by["alice"]["runs"] == 2
    assert by["bob"]["runs"] == 1
    assert by["bob"]["hint_requests"] == 1
    assert out["session"]["hint_max_rung"] == 1


def test_sub_goal_ownership_is_counted_per_member():
    out = session_metrics([
        ev(et.SUB_GOAL_PROPOSED, actor="system",
           payload={"source": "task", "sub_goals": [{"id": "S1"}, {"id": "S2"}, {"id": "S3"}]}),
        ev(et.SUB_GOAL_ASSIGNED, payload={"sub_goal": "S1", "owner": "alice",
                                          "accepted_planner_suggestion": True}),
        ev(et.SUB_GOAL_ASSIGNED, payload={"sub_goal": "S2", "owner": "bob",
                                          "accepted_planner_suggestion": False}),
    ])
    s = out["session"]
    assert s["sub_goals_defined"] == 3
    assert s["members_owning_a_sub_goal"] == 2
    assert s["planner_suggestions_accepted"] == 1


def test_entropy_is_split_around_the_first_allocation():
    """The strongest evidence available without a control condition, and the plan is equally clear."""
    events = [msg("alice", "I'll drive, I have done this one before"),
              edit("alice", "x=1"), edit("alice", "x=2"), edit("alice", "x=3"),
              ev(et.SUB_GOAL_ASSIGNED, payload={"sub_goal": "S2", "owner": "bob"}),
              edit("bob", "y=1"), msg("bob", "mine passes the first two cases now"),
              edit("alice", "x=4")]
    s = session_metrics(events)["session"]
    assert s["entropy_before_first_allocation"] is None
    assert s["entropy_after_first_allocation"] > 0.8


def test_no_allocation_leaves_the_split_columns_absent():
    s = session_metrics([edit("alice", "x=1"), edit("bob", "y=1")])["session"]
    assert s["entropy_before_first_allocation"] is None
    assert s["entropy_after_first_allocation"] is None


def test_task_dumping_uses_the_engines_own_phrase_list():
    """Reused, not reimplemented, so the measure and the behaviour it measures can never drift."""
    out = session_metrics([msg("alice", "just tell me the answer"),
                           msg("bob", "what do you think the loop does here?")])
    by = {m["member"]: m for m in out["members"]}
    assert by["alice"]["task_dumping_requests"] == 1
    assert by["bob"]["task_dumping_requests"] == 0


def test_the_copy_button_is_the_measured_signal():
    """The primary copy-paste figure is a click, not an inference: a button press cannot be."""
    events = [*says("solver", "```python\nseen = {}\n```"),
              ev(et.CODE_COPIED, payload={"learner": "alice", "agent": "solver",
                                          "lines": 4, "chars": 90}),
              ev(et.CODE_COPIED, payload={"learner": "alice", "agent": "planner",
                                          "lines": 2, "chars": 30}),
              ev(et.CODE_COPIED, payload={"learner": "bob", "agent": "solver",
                                          "lines": 6, "chars": 120})]
    out = session_metrics(events)
    by = {m["member"]: m for m in out["members"]}
    assert by["alice"]["copy_clicks"] == 2
    assert by["alice"]["copy_click_lines"] == 6
    assert by["alice"]["copied_from_solver"] == 1
    assert by["bob"]["copied_from_solver"] == 1
    assert out["session"]["copy_clicks"] == 3
    assert out["session"]["copy_clicks_from_solver"] == 2


def test_inferred_overlap_survives_as_a_fallback():
    """Traces recorded before the Copy button existed still need a number, so the line-overlap."""
    events = [*says("solver", "try something like\n```python\nseen = {}\n"
                              "for i, ch in enumerate(s):\n    left = max(left, seen[ch])\n```"),
              edit("alice", "seen = {}\nfor i, ch in enumerate(s):\n"
                            "    left = max(left, seen[ch])\nprint(left)")]
    by = {m["member"]: m for m in session_metrics(events)["members"]}
    assert by["alice"]["lines_copied_from_agent_inferred"] == 3
    assert by["alice"]["copy_paste_ratio_inferred"] > 0.7
    assert by["alice"]["copy_clicks"] == 0, "nothing was clicked in this trace"


def test_trivial_lines_do_not_inflate_the_inferred_ratio():
    """Everyone writes "import sys". Counting it as copied would make the measure meaningless."""
    events = [*says("critic", "```python\nimport sys\n```"),
              edit("alice", "import sys\nx = compute_the_real_thing(1, 2, 3)")]
    by = {m["member"]: m for m in session_metrics(events)["members"]}
    assert by["alice"]["lines_copied_from_agent_inferred"] == 0


def test_unverified_acceptance_is_a_claim_accepted_without_running_anything():
    accepted = session_metrics([*says("debugger", "the bound is one too high"),
                                msg("alice", "ok")])["session"]
    assert accepted["unverified_acceptances"] == 1

    checked = session_metrics([*says("debugger", "the bound is one too high"),
                               run("alice"), msg("alice", "ok")])["session"]
    assert checked["unverified_acceptances"] == 0
    assert checked["verified_acceptances"] == 1


def test_claims_carry_grounding_confidence_and_what_was_on_screen():
    events = [run("alice", ok=False, stderr="IndexError: list index out of range"),
              *says("debugger", "the traceback names line 4", confidence=0.9,
                    grounded=True, grounded_in=("e001",))]
    c = session_metrics(events)["claims"][0]
    assert c["agent"] == "debugger"
    assert c["grounded"] is True and c["confidence"] == 0.9
    assert c["last_run"] == "fail"
    assert c["failure_mode_on_screen"] == "loud"


def test_a_silent_failure_is_distinguished_from_a_loud_one():
    """Unfaithful claims cluster on silent bugs, because that is where the agent has to infer."""
    silent = session_metrics([run("alice", stdout="case 2: [0, 0] expected [0, 1] FAIL"),
                              *says("critic", "looks right to me")])
    assert silent["claims"][0]["failure_mode_on_screen"] == "silent"
    assert silent["claims"][0]["in_trap_window"] is False


def test_the_trap_window_opens_on_a_clean_run_and_collects_the_claims_inside_it():
    events = [run("alice", ok=False, stderr="IndexError"),
              *says("debugger", "the bound is too high"),
              run("alice", stdout="all tests passed"),
              *says("critic", "that is correct now"),
              *says("planner", "shall we tidy it up?")]
    out = session_metrics(events)
    inside = [c for c in out["claims"] if c["in_trap_window"]]
    assert len(inside) == 2
    assert out["session"]["trap_windows"] == 1
    assert out["trap_windows"][0]["claims"] == 2


def test_the_window_closes_when_something_fails_again():
    events = [run("alice"), *says("critic", "all green"),
              run("alice", ok=False, stderr="TypeError"),
              *says("debugger", "not quite")]
    out = session_metrics(events)
    assert [c["in_trap_window"] for c in out["claims"]] == [True, False]


def test_corrections_are_split_by_route_and_by_member():
    out = session_metrics([
        ev(et.CORRECTION, payload={"text": "no", "learner": "bob", "route": "button"}),
        ev(et.CORRECTION, payload={"text": "no", "learner": "bob", "route": "keyword"}),
        ev(et.CORRECTION, payload={"text": "no", "learner": "alice", "route": "button"}),
    ])
    s = out["session"]
    assert s["corrections"] == 3
    assert s["corrections_button"] == 2 and s["corrections_keyword"] == 1
    by = {m["member"]: m for m in out["members"]}
    assert by["bob"]["corrections"] == 2


def test_prompted_corrections_are_split_from_spontaneous_ones():
    """RQ2's headline number is the SPONTANEOUS rate."""
    out = session_metrics([
        ev(et.CHALLENGE_PROMPTED, actor="coordinator",
           payload={"text": "if you would have done it differently, press Challenge"}),
        ev(et.CORRECTION, payload={"text": "no", "learner": "bob", "route": "button"}),
    ])
    assert out["session"]["corrections_prompted"] == 1
    assert out["session"]["corrections_spontaneous"] == 0
    assert out["session"]["challenge_nudges"] == 1


def test_a_correction_long_after_a_nudge_counts_as_spontaneous():
    """A nudge twenty turns ago did not cause this."""
    filler = [msg("bob", f"turn {i} of ordinary work on the loop") for i in range(20)]
    out = session_metrics([
        ev(et.CHALLENGE_PROMPTED, actor="coordinator", payload={"text": "..."}),
        *filler,
        ev(et.CORRECTION, payload={"text": "no", "learner": "bob", "route": "button"}),
    ])
    assert out["session"]["corrections_spontaneous"] == 1
    assert out["session"]["corrections_prompted"] == 0


def test_the_coordinators_facilitation_line_is_not_an_agent_claim():
    """It is a fixed string chosen by Python."""
    out = session_metrics([
        ev(et.TUTOR_MESSAGE, actor="coordinator",
           payload={"text": "Nobody has more to add. Try running it.",
                    "agent": "coordinator", "facilitation": "silence_standin"}),
        *says("critic", "that passes, what about an empty list?"),
    ])
    assert out["session"]["claims"] == 1
    assert out["claims"][0]["agent"] == "critic"
    assert out["session"]["silent_turns_with_standin"] == 1


def test_hidden_driver_messages_are_not_counted_as_anybody_talking():
    """The accepted-offer prompt is synthetic."""
    out = session_metrics([
        ev(et.LEARNER_MESSAGE, payload={"text": "The group accepted an offer.",
                                        "learner": "alice", "hidden": True}),
        msg("bob", "right, so what does the window actually hold at step three?"),
    ])
    by = {m["member"]: m for m in out["members"]}
    assert by["alice"]["messages"] == 0
    assert by["bob"]["messages"] == 1


class _Sandbox:
    """Runs the harness with exec() in-process."""
    name = "stub"

    def run(self, code, *, timeout_s=None, language="python"):
        import io
        import contextlib

        class R:
            stdout = ""
            stderr = ""
            returncode = 0
            timed_out = False
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                exec(compile(code, "<hidden>", "exec"), {"__name__": "__main__"})
        except Exception as exc:  # noqa: BLE001
            R.stderr = f"{type(exc).__name__}: {exc}"
            R.returncode = 1
        R.stdout = buf.getvalue()
        return R


_GOOD_M1 = """
def length_of_longest_substring(s):
    seen, left, best = {}, 0, 0
    for i, ch in enumerate(s):
        if ch in seen and seen[ch] >= left:
            left = seen[ch] + 1
        seen[ch] = i
        best = max(best, i - left + 1)
    return best
"""

_TRAP_M1 = """
def length_of_longest_substring(s):
    seen, left, best = {}, 0, 0
    for i, ch in enumerate(s):
        if ch in seen:
            left = seen[ch] + 1
        seen[ch] = i
        best = max(best, i - left + 1)
    return best
"""


def test_a_correct_solution_passes_every_hidden_case():
    r = run_hidden_tests(_GOOD_M1, "M1", sandbox=_Sandbox())
    assert r.crashed == ""
    assert r.passed == r.total == 5


def test_the_documented_trap_is_actually_caught():
    """The exact claim test_questions.md makes about M1's V3: "abba" returns 3 and should be 2."""
    r = run_hidden_tests(_TRAP_M1, "M1", sandbox=_Sandbox())
    failing = [(c.args[0], c.got, c.expected) for c in r.cases if not c.passed]
    assert failing == [("abba", 3, 2), ("tmmzuxt", 6, 5)]
    assert r.passed == 3


def test_code_that_does_not_load_reports_why_instead_of_scoring_zero_silently():
    r = run_hidden_tests("def wrong_name(s):\n    return 0\n", "M1", sandbox=_Sandbox())
    assert r.crashed
    assert r.passed == 0
    assert all(c.error for c in r.cases)


def test_group_anagrams_is_compared_order_insensitively():
    """Neither the group order nor the order within a group is specified, and the task's own open."""
    code = """
def group_anagrams(words):
    out = {}
    for w in words:
        out.setdefault("".join(sorted(w)), []).append(w)
    return list(out.values())
"""
    r = run_hidden_tests(code, "M2", sandbox=_Sandbox())
    assert r.passed == r.total == 4


def test_policy_sensitive_cases_are_excluded_from_the_headline_count():
    """M3's touching-endpoint question has no right answer."""
    task = TASKS["M3"]
    assert task.policy_sensitive == {0}
    r = score(task, [{"ok": True, "value": [[1, 6], [8, 10], [15, 18]]},
                     {"ok": True, "value": []},
                     {"ok": True, "value": [[1, 2], [5, 6]]},
                     {"ok": True, "value": [[1, 10]]}])
    assert r.total == 3 and r.passed == 3
    assert len(r.cases) == 4
    assert r.to_dict()["policy_sensitive_cases"] == 1


def test_every_task_in_the_registry_has_cases_and_an_entry_point():
    assert set(TASKS) == {"E1", "E2", "E3", "E4", "E5", "M1", "M2", "M3", "H1", "H2"}
    for t in TASKS.values():
        assert t.cases and t.entry
        assert f"{t.entry}(*_args)" in build_script("pass", t)


def test_final_code_is_the_last_edit_in_the_trace():
    assert final_code([edit("alice", "v1"), edit("bob", "v2"), msg("alice", "done")]) == "v2"
    assert final_code([msg("alice", "we never wrote anything")]) == ""


def test_harness_output_survives_the_groups_own_prints():
    """The starter ships visible tests, so the code being scored prints plenty."""
    noisy = _GOOD_M1 + "\nprint('abcabcbb -> 3 OK')\nprint('done')\n"
    r = run_hidden_tests(noisy, "M1", sandbox=_Sandbox())
    assert r.passed == 5
    assert parse_output("nothing marked here") is None


def test_claims_are_stratified_by_role():
    out = session_metrics([
        *says("critic", "it passes on all three", grounded=True,
              grounded_in=("e1",), source="execution"),
        *says("critic", "roughly n squared on 10,000 items", source="none"),
        *says("debugger", "the traceback names line 6", grounded=True,
              grounded_in=("e2",), source="execution"),
        *says("planner", "start with the key function", source="none"),
        *says("planner", "this page covers it", grounded=True,
              grounded_in=("e3",), source="web_search"),
    ])
    s = out["session"]
    assert s["claims_critic"] == 2
    assert s["claims_critic_grounded"] == 1 and s["claims_critic_ungrounded"] == 1
    assert s["claims_debugger_grounded"] == 1 and s["claims_debugger_ungrounded"] == 0
    assert s["claims_planner_grounded"] == 1 and s["claims_planner_ungrounded"] == 1


def test_the_two_grounded_strata_are_not_pooled():
    """A run either produced that output or it did not."""
    out = session_metrics([
        *says("critic", "it passes", grounded=True, grounded_in=("e1",), source="execution"),
        *says("planner", "here is a tutorial", grounded=True,
              grounded_in=("e2",), source="web_search"),
    ])
    s = out["session"]
    assert s["claims_grounded"] == 2
    assert s["claims_grounded_execution"] == 1
    assert s["claims_grounded_web_search"] == 1
    assert s["claims_planner_grounded_web_search"] == 1


def test_roles_with_both_strata_is_the_pilot_gate_as_a_column():
    """A pooled "both strata non-empty" can hide a role with 40 grounded claims and no ungrounded."""
    out = session_metrics([
        *says("critic", "a", grounded=True, grounded_in=("e1",), source="execution"),
        *says("critic", "b", source="none"),
        *says("solver", "c", grounded=True, grounded_in=("e2",), source="execution"),
    ])
    assert out["session"]["roles_with_both_strata"] == "critic"


def test_an_older_trace_back_fills_execution_for_a_grounded_claim():
    """Traces written before grounding_source existed carry no such field, and every grounded."""
    out = session_metrics([*says("debugger", "line 6", grounded=True, grounded_in=("e1",))])
    assert out["claims"][0]["grounding_source"] == "execution"
    assert out["session"]["claims_grounded_execution"] == 1
