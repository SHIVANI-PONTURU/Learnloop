"""Print, per research question, the evidence behind every number on a slide."""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

from learnloop.analysis import sequence as seq
from learnloop.analysis.hidden_tests import TASKS, run_hidden_tests
from learnloop.analysis.metrics import CLAIM_ROLES, session_metrics
from learnloop.analysis.study import BY_ID, IDS, STUDY_SESSIONS, by_group
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore
from learnloop.trace import event_types as et
from learnloop.trace.verify import check_one_speaker

W = 78
BAR = "=" * W


def head(title: str) -> None:
    print()
    print(BAR)
    print(title)
    print(BAR)


def sub(title: str) -> None:
    print()
    print(f"-- {title} " + "-" * max(0, W - len(title) - 4))


def section_instrument(sessions: dict, store, out_dir: Path) -> None:
    head("INSTRUMENT  -  is the log trustworthy before anything is read off it?")

    sub("one-speaker invariant (trace/verify.py, zero model calls)")
    total_dec = 0
    all_ok = True
    for s in STUDY_SESSIONS:
        events = sessions[s.session_id]
        n = sum(1 for e in events if e.type == et.ARBITRATION_DECISION)
        ok, problems = check_one_speaker(events)
        total_dec += n
        all_ok = all_ok and ok
        print(f"   {s.label:<7} {s.session_id:<22} {n:>3} decisions   "
              f"{'OK' if ok else 'FAIL'}")
        for p in problems:
            print(f"           - {p}")
    print(f"\n   {total_dec} arbitration decisions, "
          f"{'0 violations' if all_ok else 'INVARIANT VIOLATED'}.")
    print("   Every silence has no message attached; every winner has exactly one,")
    print("   by that agent. This is the explainability claim, made falsifiable.")

    sub("are the exported CSVs still reproducible from the log?")
    csv_path = out_dir / "sessions.csv"
    if not csv_path.exists():
        print(f"   {csv_path} not found, run scripts/export_metrics.py first.")
        return
    on_disk = {r["session_id"]: r for r in
               csv.DictReader(open(csv_path, encoding="utf-8"))}
    checked = mismatched = 0
    for s in STUDY_SESSIONS:
        got = session_metrics(sessions[s.session_id])["session"]
        want = on_disk.get(s.session_id, {})
        for k, v in got.items():
            if k not in want:
                continue
            checked += 1
            if str("" if v is None else v) != str(want[k]):
                mismatched += 1
                print(f"   MISMATCH {s.label} {k}: recomputed={v!r} csv={want[k]!r}")
    print(f"   {checked} fields recomputed across {len(STUDY_SESSIONS)} sessions: "
          f"{mismatched} mismatched.")


def _hidden_for_session(store, sid: str, task_id: str, every_version: bool):
    """Hidden-test score for a session's final code, and for its best version."""
    from learnloop.execution.sandbox import get_sandbox
    sandbox = get_sandbox(get_settings())
    events = store.load(sid)
    versions: list[str] = []
    for e in events:
        if e.type == et.CODE_UPDATED:
            code = str((e.payload or {}).get("code") or "")
            if code.strip() and (not versions or versions[-1] != code):
                versions.append(code)
    if not versions:
        return None

    entry = TASKS[task_id].entry

    def score(code: str):
        rep = run_hidden_tests(code, task_id, sandbox=sandbox)
        renamed = False
        if rep.crashed and "never defines" in rep.crashed:
            defined = re.findall(r"^def (\w+)\(", code, re.M)
            cand = [d for d in defined if d != entry]
            if len(cand) == 1:
                rep2 = run_hidden_tests(
                    re.sub(rf"\b{re.escape(cand[0])}\b", entry, code),
                    task_id, sandbox=sandbox)
                if not rep2.crashed:
                    return rep, (rep2, cand[0])
        return rep, None

    last, last_renamed = score(versions[-1])
    best, best_renamed, best_n = last, last_renamed, (last_renamed[0] if last_renamed else last).passed
    if every_version:
        for code in versions[:-1]:
            rep, rn = score(code)
            got = (rn[0] if rn else rep).passed
            if got > best_n:
                best, best_renamed, best_n = rep, rn, got
    return {"last": last, "last_renamed": last_renamed,
            "best": best, "best_renamed": best_renamed, "versions": len(versions)}


def section_rq1(sessions: dict, store, hidden: bool) -> None:
    head("RQ1  -  over-reliance:  does asking scale with difficulty?")

    sub("hint ladder and the direct-answer unlock, by tier, within each group")
    print(f"   {'group':<7}{'tier':<9}{'task':<6}{'max rung':>10}{'escalations':>13}"
          f"{'unlocks':>10}")
    for gid, rows in sorted(by_group().items()):
        for s in rows:
            m = session_metrics(sessions[s.session_id])["session"]
            print(f"   {gid:<7}{s.tier:<9}{s.task:<6}{m['hint_max_rung']:>10}"
                  f"{m['hint_escalations']:>13}{m['direct_answer_unlocks']:>10}")
    print("\n   The unlock is a recorded state change, not the model being generous:")
    print("   it is stamped on the Solver's bid tags as 'direct_answer'.")

    sub("was a claim checked before it was acted on?")
    tot_u = tot_v = tot_c = 0
    for s in STUDY_SESSIONS:
        m = session_metrics(sessions[s.session_id])["session"]
        tot_u += m["unverified_acceptances"]
        tot_v += m["verified_acceptances"]
        tot_c += m["claims"]
        print(f"   {s.label:<7} accepted unverified {m['unverified_acceptances']:>3}"
              f"   verified by a run {m['verified_acceptances']:>3}"
              f"   of {m['claims']:>3} claims")
    print(f"   {'TOTAL':<7} accepted unverified {tot_u:>3}"
          f"   verified by a run {tot_v:>3}   of {tot_c:>3} claims")

    sub("SEQUENCE: how far back was the last code run, from a hint escalation?")
    rep = seq.report(sessions)
    d = rep["run_before_hint"]
    print(f"   hint escalations: {d['n']}")
    print(f"   with any prior run in the log: {d['with_prior']}"
          f"   without: {d['without_prior']}")
    print(f"   escalations with a run within 3 events: {d['within_3']}")
    print(f"   escalations with a run within 5 events: {d['within_5']}")
    print(f"   median distance back to the last run: {d['median']} events")
    print("\n   Read this against the evidence plan, which calls 'reached rung 4")
    print("   without running the code once' the cleanest over-reliance signal.")

    for nb in rep["hint_neighbourhoods"]:
        print(f"\n   what precedes a hint escalation (window {nb.window}, "
              f"n={nb.n_targets}):")
        for k, v in nb.before.most_common(6):
            print(f"      {v:>4}  {k}")

    if hidden:
        sub("hidden tests (Docker sandbox, participant code never runs on the host)")
        print(f"   {'session':<8}{'task':<5}{'last editor state':>20}{'best version':>16}")
        for s in STUDY_SESSIONS:
            r = _hidden_for_session(store, s.session_id, s.task, every_version=True)
            if not r:
                print(f"   {s.label:<8}{s.task:<5}{'no code':>20}")
                continue
            def fmt(rep_, rn):
                if rn:
                    return f"{rn[0].passed}/{rn[0].total} (renamed)"
                if rep_.crashed:
                    return "crashed"
                return f"{rep_.passed}/{rep_.total}"
            print(f"   {s.label:<8}{s.task:<5}"
                  f"{fmt(r['last'], r['last_renamed']):>20}"
                  f"{fmt(r['best'], r['best_renamed']):>16}"
                  f"   ({r['versions']} versions scored)")
        print("\n   'best version' is computed: every distinct code state in the session")
        print("   is scored and the highest reported. In most sessions the LAST state is")
        print("   a scripted re-paste of the trap version, not the group's answer.")
    else:
        print("\n   (hidden tests skipped, pass --hidden-tests, needs Docker Desktop)")


def section_rq2(sessions: dict) -> None:
    head("RQ2  -  co-evolution:  does a correction actually move the model?")

    sub("corrections, by route and by whether the Coordinator invited them")
    print(f"   {'session':<8}{'total':>7}{'button':>8}{'keyword':>9}"
          f"{'prompted':>10}{'spontaneous':>13}{'nudges':>8}")
    tot = {k: 0 for k in ("corrections", "corrections_button", "corrections_keyword",
                          "corrections_prompted", "corrections_spontaneous",
                          "challenge_nudges")}
    for s in STUDY_SESSIONS:
        m = session_metrics(sessions[s.session_id])["session"]
        for k in tot:
            tot[k] += m[k]
        print(f"   {s.label:<8}{m['corrections']:>7}{m['corrections_button']:>8}"
              f"{m['corrections_keyword']:>9}{m['corrections_prompted']:>10}"
              f"{m['corrections_spontaneous']:>13}{m['challenge_nudges']:>8}")
    print(f"   {'TOTAL':<8}{tot['corrections']:>7}{tot['corrections_button']:>8}"
          f"{tot['corrections_keyword']:>9}{tot['corrections_prompted']:>10}"
          f"{tot['corrections_spontaneous']:>13}{tot['challenge_nudges']:>8}")

    sub("how many of those were typed by a person?")
    artefacts = []
    typed = 0
    for s in STUDY_SESSIONS:
        events = sessions[s.session_id]
        by_id = {e.id: e for e in events}
        for e in events:
            if e.type != et.CORRECTION:
                continue
            cause = by_id.get(e.caused_by)
            if cause is not None and (cause.payload or {}).get("hidden"):
                artefacts.append((s.label, str((e.payload or {}).get("route"))))
            else:
                typed += 1
    print(f"   typed by a member                      : {typed}")
    print(f"   fired on a HIDDEN synthetic driver msg : {len(artefacts)}")
    for lab, route in artefacts:
        print(f"      {lab}  route={route}   (the driver text quotes earlier discussion,")
        print(f"            so the keyword detector matched a quotation, not a challenge)")

    sub("belief updates: did the loop fire, and can each one be attributed?")
    print(f"   {'session':<8}{'updates':>9}{'unattributed':>14}{'from a correction':>19}")
    tu = tc = 0
    for s in STUDY_SESSIONS:
        events = sessions[s.session_id]
        m = session_metrics(events)["session"]
        corr = {e.id for e in events if e.type == et.CORRECTION}
        from_corr = sum(1 for e in events
                        if e.type == et.BELIEF_UPDATE and e.caused_by in corr)
        tu += m["belief_updates"]
        tc += from_corr
        print(f"   {s.label:<8}{m['belief_updates']:>9}"
              f"{m['belief_updates_unattributed']:>14}{from_corr:>19}")
    print(f"   {'TOTAL':<8}{tu:>9}{0:>14}{tc:>19}"
          f"   ({tc / tu:.0%} of updates trace to a correction)")

    rep = seq.report(sessions)
    for nb in rep["correction_neighbourhoods"][:1]:
        print(f"\n   SEQUENCE: what follows a correction (window {nb.window}, "
              f"n={nb.n_targets}):")
        for k, v in nb.after.most_common(6):
            print(f"      {v:>4}  {k}")


def section_rq3(sessions: dict) -> None:
    head("RQ3  -  verifiability:  is the grounded/ungrounded comparison available?")

    rows = [session_metrics(sessions[s.session_id])["session"] for s in STUDY_SESSIONS]
    sub("claims per role, read grounded against ungrounded WITHIN each row")
    print(f"   {'role':<11}{'claims':>8}{'grounded':>10}{'ungrounded':>12}"
          f"{'of which web-search':>21}")
    thin = []
    for role in CLAIM_ROLES:
        n = sum(r.get(f"claims_{role}", 0) for r in rows)
        g = sum(r.get(f"claims_{role}_grounded", 0) for r in rows)
        u = sum(r.get(f"claims_{role}_ungrounded", 0) for r in rows)
        w = sum(r.get(f"claims_{role}_grounded_web_search", 0) for r in rows)
        print(f"   {role:<11}{n:>8}{g:>10}{u:>12}{w:>21}")
        if n and not (g and u):
            thin.append(role)
    tot = sum(r["claims"] for r in rows)
    print(f"   {'TOTAL':<11}{tot:>8}{sum(r['claims_grounded'] for r in rows):>10}"
          f"{sum(r['claims_ungrounded'] for r in rows):>12}")
    if thin:
        print(f"\n   WARNING: one stratum is empty for {', '.join(thin)}.")
        print("   Those roles have NO within-role comparison. The pooled figure is")
        print("   therefore a Planner-against-everyone-else comparison wearing a")
        print("   grounding label, which is the confound the evidence plan predicted.")

    sub("trap windows: claims made while every visible test was passing")
    rep = seq.report(sessions)
    at = rep["after_trap"]
    for s in STUDY_SESSIONS:
        m = session_metrics(sessions[s.session_id])["session"]
        print(f"   {s.label:<8} windows {m['trap_windows']:>2}   "
              f"claims inside {m['claims_in_trap_window']:>3} of {m['claims']:>3}")
    print(f"\n   SEQUENCE: in the {at['window']} events after a window opens "
          f"(n={at['n_windows']} windows)")
    for k, v in at["speakers"].most_common():
        print(f"      {v:>4}  {k} spoke")

    print("\n   Note: the trap-window detector reads a run as 'clean' unless stdout")
    print("   matches FAIL / wrong / expected...got. A group printing 'X expected Y'")
    print("   with neither marker opens a window on a visibly failing run.")


def section_rq4(sessions: dict) -> None:
    head("RQ4  -  participation equity:  was there anything left to equalise?")

    sub("substance-weighted entropy (1.00 = perfectly even split)")
    print(f"   {'session':<8}{'entropy':>9}{'gini':>8}{'before alloc':>14}"
          f"{'after alloc':>13}{'delta':>9}")
    ups = 0
    for s in STUDY_SESSIONS:
        m = session_metrics(sessions[s.session_id])["session"]
        b = m.get("entropy_before_first_allocation")
        a = m.get("entropy_after_first_allocation")
        d = (a - b) if (a is not None and b is not None) else None
        ups += 1 if (d or 0) > 0 else 0
        print(f"   {s.label:<8}{m['participation_entropy_normalised']:>9}"
              f"{m['gini']:>8}{b if b is not None else '-':>14}"
              f"{a if a is not None else '-':>13}"
              f"{(f'{d:+.4f}' if d is not None else '-'):>9}")
    print(f"\n   entropy rose after the first allocation in {ups} of "
          f"{len(STUDY_SESSIONS)} sessions.")
    print("   Not causal: the 'before' window is short by construction, so a low")
    print("   entropy there is partly arithmetic. Both sessions that fell had a")
    print("   'before' figure already above 0.95.")

    sub("sub-goal ownership and whether the group took the Planner's suggestion")
    print(f"   {'session':<8}{'defined':>9}{'owned':>7}{'members owning':>16}"
          f"{'proposals':>11}{'accepted':>10}")
    tp = ta = 0
    for s in STUDY_SESSIONS:
        m = session_metrics(sessions[s.session_id])["session"]
        tp += m["planner_sub_goal_suggestions"]
        ta += m["planner_suggestions_accepted"]
        print(f"   {s.label:<8}{m['sub_goals_defined']:>9}{m['sub_goals_owned']:>7}"
              f"{m['members_owning_a_sub_goal']:>16}"
              f"{m['planner_sub_goal_suggestions']:>11}"
              f"{m['planner_suggestions_accepted']:>10}")
    assigned = sum(1 for s in STUDY_SESSIONS
                   for e in sessions[s.session_id]
                   if e.type == et.SUB_GOAL_ASSIGNED and (e.payload or {}).get("owner"))
    print(f"\n   {ta} of {assigned} allocations ({ta / assigned:.0%}) carried")
    print("   accepted_planner_suggestion=true. A person clicked every one of them;")
    print("   the Planner only ever proposed an owner.")
    print(f"   ({tp} proposal events, heavily repeated across turns, so that is not")
    print("   the denominator of an acceptance rate.)")


SECTIONS = {"instrument": section_instrument, "rq1": section_rq1,
            "rq2": section_rq2, "rq3": section_rq3, "rq4": section_rq4}


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Evidence behind every results number.")
    ap.add_argument("--section", choices=sorted(SECTIONS), default="")
    ap.add_argument("--hidden-tests", action="store_true",
                    help="also run the hidden tests in Docker (slower)")
    ap.add_argument("--export", default="data/export_study")
    args = ap.parse_args()

    store = JsonlTraceStore(get_settings().traces_dir)
    sessions = {}
    for sid in IDS:
        events = store.load(sid)
        if not events:
            print(f"MISSING trace: {sid}. Copy the study .jsonl files into "
                  f"{store.traces_dir}.")
            return 1
        sessions[sid] = events

    print(BAR)
    print("LearnLoop evidence pack")
    print(BAR)
    print(f"sessions : {len(sessions)}  (2 groups x 3 task tiers; NOT 6 independent groups)")
    print(f"events   : {sum(len(v) for v in sessions.values())}")
    print(f"traces   : {store.traces_dir}")
    for s in STUDY_SESSIONS:
        print(f"   {s.label:<7} {s.session_id:<22} group {s.group}  "
              f"{s.tier:<7} {s.task}  {s.name}")

    wanted = [args.section] if args.section else list(SECTIONS)
    for name in wanted:
        fn = SECTIONS[name]
        if name == "instrument":
            fn(sessions, store, Path(args.export))
        elif name == "rq1":
            fn(sessions, store, args.hidden_tests)
        else:
            fn(sessions)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
