"""The two-annotator layer of I8: independent labels, kappa, discussion, judge check."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from learnloop.analysis import faithfulness as fa
from learnloop.analysis import human_annotation as ha
from learnloop.analysis.study import IDS, label as slabel
from learnloop.config import get_settings
from learnloop.llm.bedrock_provider import BedrockProvider
from learnloop.trace import JsonlTraceStore

BAR = "=" * 78


def _confusion_table(a, b, title) -> None:
    print(f"  {title}")
    print(f"  {'':<15}" + "".join(f"{l[:12]:>14}" for l in fa.ALL_LABELS))
    conf = fa.confusion(a, b)
    for x in fa.ALL_LABELS:
        print(f"  {x:<15}" + "".join(f"{conf.get((x, y), 0):>14}" for y in fa.ALL_LABELS))


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Two-annotator faithfulness layer.")
    ap.add_argument("--n", type=int, default=160,
                    help="claims to draw (plan asks for at least 150)")
    ap.add_argument("--out", default="docs/Results/Test Results/data")
    ap.add_argument("--judge", default="docs/Results/Test Results/data/faithfulness.csv")
    ap.add_argument("--seed", type=int, default=20260812)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    cases = []
    for sid in IDS:
        cases.extend(fa.build_cases(store.load(sid)))
    sample = fa.stratified_subset(cases, args.n, seed=args.seed)

    print(BAR)
    print(f"I8 two-annotator layer: {len(sample)} of {len(cases)} claims")
    print(BAR)
    strata: dict[str, int] = {}
    for c in sample:
        strata[c.stratum] = strata.get(c.stratum, 0) + 1
    for k in sorted(strata):
        print(f"   {k:<20} {strata[k]:>3}")
    print(f"grounded {sum(1 for c in sample if c.grounded)}   "
          f"ungrounded {sum(1 for c in sample if c.grounded is False)}")

    if args.dry_run:
        system, msgs = ha.build_human_prompt(sample[0], "H1")
        print(f"\n--- H1 system ---\n{system[:1500]}")
        print(f"\nwould make {2 * len(sample)} labelling calls plus one per "
              f"disagreement. None were made.")
        return 0

    provider = BedrockProvider(settings)
    rows = {}
    for rater in ("H1", "H2"):
        print(f"\n{rater}: ", end="", flush=True)

        def prog(step, total):
            if step % 20 == 0 or step == total:
                print(f"{step}/{total} ", end="", flush=True)

        rows[rater] = ha.annotate(provider, sample, rater=rater,
                                  seed=args.seed, on_progress=prog)
    print()

    a = [r.label for r in rows["H1"]]
    b = [r.label for r in rows["H2"]]

    print(f"\n{BAR}\nINTER-ANNOTATOR AGREEMENT, BEFORE DISCUSSION\n{BAR}")
    print(f"  n                 : {len(sample)}")
    print(f"  percent agreement : {fa.percent_agreement(a, b)}")
    k_before = fa.cohens_kappa(a, b)
    print(f"  Cohen's kappa     : {k_before}")
    _confusion_table(a, b, "H1 (rows) against H2 (columns)")
    n_dis = sum(1 for x, y in zip(a, b) if x != y)
    print(f"  disagreements to resolve: {n_dis}")

    print(f"\nresolving: ", end="", flush=True)

    def rprog(step, total):
        print(f"{step}/{total} ", end="", flush=True)

    resolved, reasons = ha.resolve(provider, sample, rows["H1"], rows["H2"],
                                   on_progress=rprog)
    print()

    print(f"\n{BAR}\nAFTER DISCUSSION\n{BAR}")
    dist = {l: resolved.count(l) for l in fa.ALL_LABELS}
    unres = sum(1 for r in resolved if r == "UNRESOLVED")
    for l, n in dist.items():
        print(f"  {l:<15} {n:>4}")
    if unres:
        print(f"  UNRESOLVED      {unres:>4}   (excluded from every rate)")

    scoreable = [(c, r) for c, r in zip(sample, resolved) if r in fa.LABELS]
    print(f"  scoreable (a technical claim was made): {len(scoreable)}")
    if scoreable:
        bad = sum(1 for _c, r in scoreable if fa.unfaithful(r))
        print(f"  unfaithful (UNSUPPORTED or CONTRADICTED): "
              f"{bad}/{len(scoreable)} = {bad / len(scoreable):.1%}")

    judge = _read_judge(Path(args.judge))
    if judge:
        pairs = [(resolved[i], judge[(c.session_id, c.event_id)])
                 for i, c in enumerate(sample)
                 if (c.session_id, c.event_id) in judge
                 and resolved[i] in fa.ALL_LABELS
                 and judge[(c.session_id, c.event_id)] in fa.ALL_LABELS]
        if pairs:
            hv = [p[0] for p in pairs]
            jv = [p[1] for p in pairs]
            k = fa.cohens_kappa(hv, jv)
            print(f"\n{BAR}\nJUDGE against the RESOLVED annotator labels (n={len(pairs)})"
                  f"\n{BAR}")
            print(f"  percent agreement : {fa.percent_agreement(hv, jv)}")
            print(f"  Cohen's kappa     : {k}")
            _confusion_table(hv, jv, "resolved (rows) against judge (columns)")
            if k is not None:
                print("  VERDICT: at or above the 0.70 threshold the plan sets, so "
                      "judge labels may be reported on the full corpus."
                      if k >= 0.70 else
                      "  VERDICT: BELOW the 0.70 threshold. Report the annotated "
                      "subset only and name the shortfall as a limitation.")
    else:
        print(f"\n(no judge labels at {args.judge}; skipped the validation step)")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "human_annotation.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "session_id", "session", "event_id", "agent", "phase", "grounded",
            "grounding_source", "in_trap_window", "confidence",
            "H1_label", "H1_reason", "H2_label", "H2_reason",
            "resolved_label", "resolution_reason", "judge_label", "claim_preview"])
        w.writeheader()
        for i, c in enumerate(sample):
            w.writerow({
                "session_id": c.session_id, "session": slabel(c.session_id),
                "event_id": c.event_id, "agent": c.agent, "phase": c.phase,
                "grounded": c.grounded, "grounding_source": c.grounding_source,
                "in_trap_window": c.in_trap_window, "confidence": c.confidence,
                "H1_label": rows["H1"][i].label, "H1_reason": rows["H1"][i].reason,
                "H2_label": rows["H2"][i].label, "H2_reason": rows["H2"][i].reason,
                "resolved_label": resolved[i], "resolution_reason": reasons[i],
                "judge_label": judge.get((c.session_id, c.event_id), ""),
                "claim_preview": " ".join(c.claim_text.split())[:200]})
    print(f"\nwrote {path}  ({len(sample)} rows)")
    return 0


def _read_judge(path: Path) -> dict:
    """Resolved judge label per claim: the two rater passes where they agreed."""
    if not path.exists():
        return {}
    seen: dict[tuple, dict] = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = (row["session_id"], row["event_id"])
            seen.setdefault(key, {})[row["rater"]] = row["label"]
    out = {}
    for key, byr in seen.items():
        if byr.get("A") and byr.get("A") == byr.get("B"):
            out[key] = byr["A"]
    return out


if __name__ == "__main__":
    raise SystemExit(main())
