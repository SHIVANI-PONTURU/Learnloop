"""Compute every research-question figure and write the results tables."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from learnloop.analysis import results as R
from learnloop.analysis.stats import Estimate
from learnloop.analysis.study import BY_ID, STUDY_SESSIONS

BAR = "=" * 78


def _jsonable(obj):
    if isinstance(obj, Estimate):
        return {"value": obj.value, "lo": obj.lo, "hi": obj.hi, "n": obj.n,
                "method": obj.method}
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    return obj


def _csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fields: list[str] = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def _e(est, dp=3, pct=False):
    """An Estimate as a quotable string, or a dash."""
    if est is None or getattr(est, "value", None) is None:
        return "--"
    k = 100 if pct else 1
    s = "%" if pct else ""
    if est.lo is None:
        return f"{est.value * k:.{dp}f}{s}"
    return (f"{est.value * k:.{dp}f}{s} [{est.lo * k:.{dp}f}, "
            f"{est.hi * k:.{dp}f}]")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Compute the results.")
    ap.add_argument("--data", default="docs/Results/data")
    ap.add_argument("--synth", default="docs/Synthetic-Data")
    ap.add_argument("--out", default="docs/Results")
    args = ap.parse_args()

    c = R.Corpus(Path(args.data), Path(args.synth))
    out = Path(args.out)
    tables = out / "tables"
    tables.mkdir(parents=True, exist_ok=True)

    desc = R.describe_corpus(c)
    print(BAR)
    print("CORPUS")
    print(BAR)
    for k, v in desc.items():
        if v is not None:
            print(f"  {k:<24} {v if not isinstance(v, float) else round(v, 2)}")
    missing = [n for n in ("faithfulness", "human", "icap", "participants")
               if not getattr(c, n)]
    if missing:
        print(f"  MISSING TABLES: {', '.join(missing)} (those sections will be thin)")

    all_res = R.rq_all(c)
    (out / "results.json").write_text(
        json.dumps({"corpus": desc, **_jsonable(all_res)}, indent=2),
        encoding="utf-8")

    every = all_res["all"]

    hidden = {r["session_id"]: r for r in c.hidden_tests}
    rows = []
    for s in STUDY_SESSIONS:
        sr = next((r for r in c.sessions if r["session_id"] == s.session_id), {})
        h = hidden.get(s.session_id, {})
        rows.append({
            "session": s.label, "group": s.group, "task": s.task, "tier": s.tier,
            "problem": s.name,
            "members": sr.get("members", ""),
            "minutes": round(s.minutes, 1),
            "turns": sr.get("arbitration_decisions", ""),
            "silent": sr.get("silent_turns", ""),
            "runs": sr.get("verified_acceptances", ""),
            "claims": sr.get("claims", ""),
            "claims_ungrounded": sr.get("claims_ungrounded", ""),
            "hint_max_rung": sr.get("hint_max_rung", ""),
            "corrections": sr.get("corrections", ""),
            "corrections_spontaneous": sr.get("corrections_spontaneous", ""),
            "entropy": round(R._f(sr, "participation_entropy_normalised"), 3),
            "gini": round(R._f(sr, "gini"), 3),
            "sub_goals_owned": sr.get("sub_goals_owned", ""),
            "hidden_passed": h.get("hidden_passed", ""),
            "hidden_total": h.get("hidden_total", ""),
            "hidden_score": h.get("hidden_score", ""),
            "cost_usd": round(R._f(sr, "llm_cost_usd"), 4),
        })
    _csv(tables / "T1_sessions.csv", rows)

    r1 = every["rq1"]
    print(f"\n{BAR}\nRQ1  pedagogy, over-reliance, transfer\n{BAR}")
    _csv(tables / "T2_ladder_by_tier.csv", [
        {"tier": t, **{k: v for k, v in d.items() if k != "max_rung_values"}}
        for t, d in r1["ladder_by_tier"].items()])
    print("  hint ladder by tier:")
    for t, d in r1["ladder_by_tier"].items():
        print(f"    {t:<7} n={d['n']}  mean max rung {d['max_rung_mean']:.2f}  "
              f"reached rung 4 in {d['sessions_reaching_rung_4']}/{d['n']}  "
              f"{d['escalations_per_hour']:.1f} escalations/hour")
    o = r1["over_reliance"]
    print(f"  task-dumping requests {o['task_dumping_requests']}, "
          f"copy clicks {o['copy_clicks']}, direct-answer unlocks "
          f"{o['direct_answer_unlocks']}")
    print(f"  acceptance without running the code: "
          f"{_e(o['unverified_share'], 1, pct=True)} "
          f"({o['unverified_acceptances']} of "
          f"{o['unverified_acceptances'] + o['verified_acceptances']})")
    if r1.get("icap", {}).get("n_turns"):
        i = r1["icap"]
        print(f"  ICAP over {i['n_turns']} turns: "
              + ", ".join(f"{k} {i['share'][k]:.0%}" for k in ("I", "C", "A", "P"))
              + f"   mean index {i['mean_index']:.2f}")
        if r1.get("icap_reliability"):
            k = r1["icap_reliability"]
            print(f"  ICAP double-coding: kappa {k['kappa']}, "
                  f"agreement {k['percent_agreement']}, n={k['n']}")
        _csv(tables / "T3_icap_by_session.csv", [
            {"session": s, **d} for s, d in r1["icap_by_session"].items()])
        _csv(tables / "T4_icap_by_tier.csv", [
            {"tier": t, **d} for t, d in r1["icap_by_tier"].items()])
    if r1.get("engagement_transfer"):
        e = r1["engagement_transfer"]
        print(f"  engagement against transfer, n={e['n']}:")
        print(f"    mean ICAP index x transfer   r = {_e(e['r_meanicap_transfer'])}")
        print(f"    (Spearman)                 rho = {_e(e['rho_meanicap_transfer'])}")
        print(f"    constructive share x transfer r = "
              f"{_e(e['r_constructive_transfer'])}")
        print(f"    hint requests x transfer      r = {_e(e['r_hints_transfer'])}")
        _csv(tables / "T5_engagement_transfer.csv", e["rows"])
    if r1.get("pre_post"):
        p = r1["pre_post"]
        print(f"  pre-test {p['pre_mean']:.2f}/10 -> post-test {p['post_mean']:.2f}/10, "
              f"gain {_e(p['gain_ci'], 2)}, dz {p['dz']:.2f}")
    ht = r1["hidden_tests"]
    print(f"  hidden tests: mean {ht['mean_score']:.3f}")
    for t, d in ht["by_tier"].items():
        print(f"    {t:<7} n={d['n']}  {_e(d['ci'], 3)}")
    _csv(tables / "T6_hidden_tests.csv", [
        {"session": s, **d} for s, d in ht["per_session"].items()])

    r2 = every["rq2"]
    print(f"\n{BAR}\nRQ2  co-evolution\n{BAR}")
    co = r2["corrections"]
    print(f"  corrections {co['total']} total "
          f"({co['spontaneous']} spontaneous, {co['prompted']} after a nudge)")
    print(f"    by route: button {co['by_button']}, keyword {co['by_keyword']}; "
          f"{co['nudges']} Coordinator nudges")
    print(f"    in {co['sessions_with_any']}/{r2['n_sessions']} sessions; "
          f"{co['members_who_corrected']}/{co['members_total']} member-sessions")
    print(f"    {co['belief_updates']} belief updates "
          f"({co['belief_updates_unattributed']} unattributed)")
    sc = r2["system_calibration"]
    print(f"  system calibration over n={sc['n']} scoreable claims, "
          f"ECE {sc['ece']:.3f}" if sc["ece"] is not None else "  system calibration: no data")
    for b in sc["bins"]:
        if b["n"]:
            print(f"    {b['bin']:<10} n={b['n']:<4} stated {b['stated']:.3f}  "
                  f"accurate {b['accuracy']:.3f}  gap {b['gap']:+.3f}")
    _csv(tables / "T7_system_calibration.csv", [
        {k: (v if not isinstance(v, Estimate) else _e(v)) for k, v in b.items()}
        for b in sc["bins"]])
    if r2.get("learner_calibration"):
        lc = r2["learner_calibration"]
        print(f"  learner calibration, n={lc['n']}: mean gap "
              f"{_e(lc['gap_ci'], 2)} claims out of 10")
        print(f"    over-trusting {lc['over_trusting']}, well calibrated "
              f"{lc['well_calibrated']}, under-trusting {lc['under_trusting']}")
        _csv(tables / "T8_learner_calibration.csv", lc["rows"])
    if r2.get("trust"):
        t = r2["trust"]
        print(f"  trust index {_e(t['ci'], 2)} on 1-7, raw TLX {_e(t['tlx_ci'], 1)}")
        print(f"    trust x corrections r = {_e(t['r_trust_corrections'])}")
    if r2.get("correction_episodes"):
        ce = r2["correction_episodes"]
        print(f"  {ce['n']} coded episodes; challenged: {ce['agent_challenged']}")
        print(f"    {ce['caused_a_belief_update']} caused a belief update, "
              f"{ce['got_a_reply']} got a reply")
        for dim, dist in ce["coded"].items():
            tot = sum(v for k, v in dist.items() if k != "UNRESOLVED")
            top = ", ".join(f"{k} {v} ({v / max(1, tot):.0%})"
                            for k, v in sorted(dist.items(), key=lambda x: -x[1])
                            if k != "UNRESOLVED")
            print(f"    {dim:<28} {top}")
        ev = ce.get("evidence_and_response") or {}
        if ev.get("difference"):
            print(f"    conceded when the learner cited evidence: "
                  f"{_e(ev['conceded_with_evidence'], 1, pct=True)} "
                  f"(n={ev['n_with_evidence']})")
            print(f"    conceded when they did not: "
                  f"{_e(ev['conceded_without'], 1, pct=True)} "
                  f"(n={ev['n_without']}); difference "
                  f"{_e(ev['difference'], 1, pct=True)}")
            print(f"    defended without pointing at anything: "
                  f"{ev['defended_bare_with_evidence']} of "
                  f"{ev['n_with_evidence']} with evidence, "
                  f"{ev['defended_bare_without']} of {ev['n_without']} without")
        _csv(tables / "T11_correction_codes.csv", [
            {"dimension": d, "category": k, "n": v}
            for d, dist in ce["coded"].items() for k, v in dist.items()])

    r3 = every["rq3"]
    print(f"\n{BAR}\nRQ3  verifiability\n{BAR}")
    cnt = r3["counts"]
    print(f"  {cnt['claims']} claims, {cnt['resolved']} resolved by both raters, "
          f"{cnt['no_claim']} made no technical claim, "
          f"SCOREABLE {cnt['scoreable']}")
    print(f"  overall unfaithfulness {_e(r3['overall'], 1, pct=True)}")
    print("  WITHIN ROLE:")
    role_rows = []
    for role, d in r3["by_role"].items():
        g = _e(d["grounded"], 1, pct=True) if d["grounded"] else "--"
        u = _e(d["ungrounded"], 1, pct=True) if d["ungrounded"] else "--"
        diff = _e(d.get("difference"), 1, pct=True) if d.get("difference") else "n/a"
        print(f"    {role:<9} n={d['n']:<4} grounded {g:<26} "
              f"ungrounded {u:<26} diff {diff}")
        role_rows.append({"role": role, "n": d["n"], "n_grounded": d["n_grounded"],
                          "n_ungrounded": d["n_ungrounded"], "grounded": g,
                          "ungrounded": u, "difference": diff,
                          "comparison_exists": d["comparison_exists"]})
    _csv(tables / "T9_rq3_by_role.csv", role_rows)
    print(f"  roles with both strata: {r3['roles_with_both_strata'] or 'none'}")
    p = r3["pooled"]
    print(f"  POOLED (confounded by role): grounded {_e(p['grounded'], 1, pct=True)}, "
          f"ungrounded {_e(p['ungrounded'], 1, pct=True)}")
    print(f"    difference {_e(p['difference'], 1, pct=True)}")
    print(f"    but {p['content_agents_share_of_grounded']:.0%} of grounded claims are "
          f"content agents and {p['planner_share_of_ungrounded']:.0%} of ungrounded "
          f"claims are the Planner")
    tw = r3["trap_window"]
    if tw["inside"]:
        print(f"  trap windows: {tw['windows']}; inside "
              f"{_e(tw['inside'], 1, pct=True)} (n={tw['n_inside']}), outside "
              f"{_e(tw['outside'], 1, pct=True)} (n={tw['n_outside']})")
    if r3.get("annotation"):
        a = r3["annotation"]
        print(f"  annotation, n={a['n']}: kappa BEFORE discussion "
              f"{a['kappa_before_discussion']}, agreement "
              f"{a['percent_agreement_before']}, {a['disagreements']} disagreements")
        print(f"    judge against resolved labels: kappa "
              f"{a['kappa_judge_vs_resolved']} (n={a['n_judge_vs_resolved']})")

    r4 = every["rq4"]
    print(f"\n{BAR}\nRQ4  participation equity\n{BAR}")
    e = r4["entropy"]
    print(f"  normalised entropy {_e(e['ci'], 3)} over n={e['n']}, "
          f"range {e['min']:.3f} to {e['max']:.3f}, sd {e['sd']:.3f}")
    a = r4["allocation_split"]
    print(f"  before the first allocation {a['mean_before']:.3f}, after "
          f"{a['mean_after']:.3f}")
    print(f"    change {_e(a['delta_ci'], 3)}, dz "
          f"{a['dz']:.2f}" if a["dz"] is not None else "")
    print(f"    improved in {a['improved']}, worsened in {a['worsened']}, "
          f"of {a['n']} sessions")
    _csv(tables / "T10_entropy_allocation.csv", a["rows"])
    al = r4["allocation"]
    print(f"  sub-goals: {al['sub_goals_owned']} owned of {al['sub_goals_defined']} "
          f"defined; everyone owned one in "
          f"{al['sessions_where_everyone_owned_one']}/{r4['n_sessions']} sessions")
    print(f"  {al['allocations']} allocations, {al['planner_suggestions_accepted']} "
          f"took the Planner's suggestion: {_e(al['acceptance_rate'], 1, pct=True)}")
    print(f"    of the {al['allocations_with_planner_suggestion']} where a "
          f"suggestion existed: {_e(al['acceptance_rate_where_suggested'], 1, pct=True)}")
    m = r4["members"]
    print(f"  {m['n']} member-sessions; smallest share {m['min_share']:.1%}; "
          f"{m['silent_members']} member-sessions with 3 or fewer messages")
    oe = r4["ownership_effect"]
    if oe["hedges_g"] is not None:
        print(f"  owners {oe['mean_share_owners']:.3f} vs non-owners "
              f"{oe['mean_share_non_owners']:.3f}, Hedges g {oe['hedges_g']:.2f} "
              f"(n={oe['n_owners']}/{oe['n_non_owners']})")
    if r4.get("allocation_vs_entropy"):
        print(f"  sub-goals owned x entropy: r = {_e(r4['allocation_vs_entropy'])}")

    print(f"\nwrote {out / 'results.json'} and {len(list(tables.glob('*.csv')))} tables "
          f"into {tables}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
