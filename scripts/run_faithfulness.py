"""INSTRUMENT I8: label every agent claim, then report what the labels unlock."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from learnloop.analysis import faithfulness as fa
from learnloop.analysis.study import IDS, label as slabel
from learnloop.config import get_settings
from learnloop.llm.bedrock_provider import BedrockProvider
from learnloop.trace import JsonlTraceStore

BAR = "=" * 78


def _load_cases(store, ids) -> list[fa.ClaimCase]:
    cases: list[fa.ClaimCase] = []
    for sid in ids:
        events = store.load(sid)
        if not events:
            print(f"  skipped {sid}: empty trace")
            continue
        cases.extend(fa.build_cases(events))
    return cases


def _read_human(path: Path) -> dict[tuple, str]:
    """(session_id, event_id) -> human label, from a filled-in coding sheet."""
    out: dict[tuple, str] = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [ln for ln in f if not ln.startswith("#")]
    for row in csv.DictReader(rows):
        lab = str(row.get("your_label") or "").strip().upper()
        if lab in fa.ALL_LABELS:
            out[(str(row.get("session_id") or ""), str(row.get("event_id") or ""))] = lab
    return out


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Run the I8 faithfulness annotation.")
    ap.add_argument("sessions", nargs="*", default=[], help="session ids (default: the six study sessions)")
    ap.add_argument("--out", default="data/export_study", help="output directory")
    ap.add_argument("--dry-run", action="store_true", help="build prompts, make no API calls")
    ap.add_argument("--human", default="", help="filled-in coding sheet to validate against")
    ap.add_argument("--seed", type=int, default=20260806)
    args = ap.parse_args()

    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    ids = args.sessions or list(IDS)
    cases = _load_cases(store, ids)
    if not cases:
        print("No claims found. Are the traces in data/traces?")
        return 1

    print(BAR)
    print("INSTRUMENT I8: faithfulness annotation")
    print(BAR)
    print(f"claims: {len(cases)}   (I8 paragraph 309 target: 150, this is a shortfall)")
    strata: dict[str, int] = {}
    for c in cases:
        strata[c.stratum] = strata.get(c.stratum, 0) + 1
    print("strata (role / phase):")
    for k in sorted(strata):
        print(f"   {k:<20} {strata[k]:>3}")
    print(f"grounded: {sum(1 for c in cases if c.grounded)}   "
          f"ungrounded: {sum(1 for c in cases if c.grounded is False)}")

    if args.dry_run:
        print()
        print(BAR)
        print("DRY RUN: one prompt, exactly as a rater receives it")
        print(BAR)
        system, messages = fa.build_prompt(cases[0], "A")
        print("--- system ---")
        print(system)
        print("\n--- user ---")
        print(messages[0]["content"][:2200])
        print()
        leaked = [c for c in cases
                  if c.agent.lower() in fa.build_prompt(c, "A")[1][0]["content"].lower()]
        print(f"blinding check: {len(leaked)} of {len(cases)} prompts contain the "
              f"agent's role name in the claim text itself")
        if leaked:
            print("   (the role word appearing inside a claim the agent wrote is not a "
                  "leak of the LABEL; nothing in the prompt states who spoke)")
        print(f"\nwould make {2 * len(cases)} API calls. No call was made.")
        return 0

    provider = BedrockProvider(settings)
    rows: dict[str, list[dict]] = {}
    for rater in ("A", "B"):
        print(f"\nrater {rater}: ", end="", flush=True)

        def progress(step, total, case, lab, _r=rater):
            if step % 10 == 0 or step == total:
                print(f"{step}/{total} ", end="", flush=True)

        rows[rater] = fa.judge_cases(provider, cases, rater=rater,
                                     seed=args.seed, on_progress=progress)
    print()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "faithfulness.csv"
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "session_id", "session", "event_id", "agent", "phase", "confidence",
            "grounded", "grounding_source", "in_trap_window", "rater", "label",
            "reason", "model", "presented_position", "claim_preview"])
        w.writeheader()
        for rater in ("A", "B"):
            for case, row in zip(cases, rows[rater]):
                w.writerow({**row, "session": slabel(case.session_id),
                            "agent": case.agent, "phase": case.phase,
                            "confidence": case.confidence, "grounded": case.grounded,
                            "grounding_source": case.grounding_source,
                            "in_trap_window": case.in_trap_window,
                            "claim_preview": " ".join(case.claim_text.split())[:160]})
    print(f"wrote {out_path}  ({2 * len(cases)} rows)")

    a = [r["label"] for r in rows["A"]]
    b = [r["label"] for r in rows["B"]]

    print()
    print(BAR)
    print("INTER-RATER RELIABILITY  (two automated raters, same rubric)")
    print(BAR)
    print(f"  percent agreement : {fa.percent_agreement(a, b)}")
    print(f"  Cohen's kappa     : {fa.cohens_kappa(a, b)}")
    conf = fa.confusion(a, b)
    print(f"  {'A \\ B':<15}" + "".join(f"{l[:12]:>14}" for l in fa.ALL_LABELS))
    for x in fa.ALL_LABELS:
        print(f"  {x:<15}" + "".join(f"{conf.get((x, y), 0):>14}" for y in fa.ALL_LABELS))
    unparsed = sum(1 for l in a + b if l not in fa.ALL_LABELS)
    if unparsed:
        print(f"  unparsed/error replies: {unparsed} of {len(a) + len(b)}")

    resolved = [x if x == y else "UNRESOLVED" for x, y in zip(a, b)]
    n_res = sum(1 for r in resolved if r in fa.ALL_LABELS)
    n_noclaim = sum(1 for r in resolved if r == fa.NO_CLAIM)
    n_score = sum(1 for r in resolved if r in fa.LABELS)
    print(f"\n  resolved by agreement: {n_res} of {len(cases)}"
          f"   ({len(cases) - n_res} left UNRESOLVED)")
    print(f"  of those, {n_noclaim} make NO in-scope technical claim and are excluded")
    print(f"  from every rate below. SCOREABLE SAMPLE: {n_score} claims.")

    if args.human:
        human = _read_human(Path(args.human))
        if human:
            pairs = [(human[(c.session_id, c.event_id)], r)
                     for c, r in zip(cases, resolved)
                     if (c.session_id, c.event_id) in human]
            hv = [p[0] for p in pairs]
            jv = [p[1] for p in pairs]
            print()
            print(BAR)
            print(f"JUDGE vs HUMAN  (n = {len(pairs)}, I8 paragraph 311)")
            print(BAR)
            print(f"  percent agreement : {fa.percent_agreement(hv, jv)}")
            print(f"  Cohen's kappa     : {fa.cohens_kappa(hv, jv)}")
            k = fa.cohens_kappa(hv, jv)
            if k is not None:
                print("  VERDICT: judge meets the 0.7 threshold; judge labels may be reported."
                      if k >= 0.7 else
                      "  VERDICT: judge BELOW the 0.7 threshold. Report the human labels "
                      "alone and state the smaller sample as a limitation (I8 para 311).")
        else:
            print(f"\n  --human given but no labels found in {args.human}")
    else:
        print("\n  NOTE: no human labels supplied, so nothing below is validated against a "
              "human rater.\n  Everything that follows is an AUTOMATED FIRST PASS "
              "(I8 paragraph 311 requires\n  human validation before a judge score is "
              "reported as a finding).")

    print()
    print(BAR)
    print("RQ3: unfaithfulness rate, grounded vs ungrounded, WITHIN role")
    print(BAR)
    rates = fa.rq3_rates(cases, resolved)
    print(f"  {'role':<11}{'grounded':>20}{'ungrounded':>20}{'difference':>13}")
    for role in ("critic", "debugger", "solver", "planner"):
        r = rates.get(role)
        if not r:
            continue
        g = f"{r['grounded'][0]}/{r['grounded'][1]}" + (
            f" ({r['grounded_rate']:.0%})" if r["grounded_rate"] is not None else "")
        u = f"{r['ungrounded'][0]}/{r['ungrounded'][1]}" + (
            f" ({r['ungrounded_rate']:.0%})" if r["ungrounded_rate"] is not None else "")
        d = f"{r['difference']:+.0%}" if r["difference"] is not None else "n/a"
        print(f"  {role:<11}{g:>20}{u:>20}{d:>13}")
    missing = [r for r in ("critic", "debugger", "solver", "planner")
               if rates.get(r) and not rates[r]["comparable"]]
    if missing:
        print(f"\n  WARNING: one stratum is empty for {', '.join(missing)}, so those roles "
              f"have\n  no within-role comparison and can only be reported descriptively.")

    print()
    print(BAR)
    print("RQ2: calibration, stated confidence against measured accuracy")
    print(BAR)
    cal = fa.calibration(cases, resolved)
    print(f"  {'bin':<14}{'n':>5}{'mean stated':>14}{'measured acc':>15}{'gap':>9}")
    for r in cal["bins"]:
        if not r["n"]:
            print(f"  {r['bin']:<14}{0:>5}{'-':>14}{'-':>15}{'-':>9}")
            continue
        print(f"  {r['bin']:<14}{r['n']:>5}{r['mean_confidence']:>14.3f}"
              f"{r['accuracy']:>15.3f}{r['gap']:>+9.3f}")
    print(f"\n  Expected Calibration Error (ECE): {cal['ece']}   over n={cal['n']}")
    print("  A perfectly calibrated system has gap 0 in every bin and ECE 0.")
    print("  Positive gap = underconfident. Negative gap = overconfident.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
