"""Extract and code every correction episode. Serves RQ2."""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from learnloop.analysis import corrections as C
from learnloop.analysis.faithfulness import cohens_kappa, percent_agreement
from learnloop.analysis.study import BY_ID, IDS, label as slabel
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore

BAR = "=" * 78


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Code the correction episodes.")
    ap.add_argument("--out", default="docs/Results/Test Results/data")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    eps: list[C.Episode] = []
    for sid in IDS:
        eps.extend(C.extract(store.load(sid), slabel(sid)))

    print(BAR)
    print(f"{len(eps)} correction episodes across {len(IDS)} sessions")
    print(BAR)
    by_sess = Counter(e.session for e in eps)
    for s in sorted(by_sess, key=lambda x: -by_sess[x]):
        print(f"  {s:<9} {by_sess[s]:>3}")
    print(f"  route: {dict(Counter(e.route for e in eps))}")
    print(f"  agent challenged: {dict(Counter(e.corrected_agent for e in eps))}")
    print(f"  prompted by a nudge: {sum(1 for e in eps if e.prompted)}")
    print(f"  episodes whose correction caused a logged belief update: "
          f"{sum(1 for e in eps if e.belief_updates)}")
    print(f"  episodes where the studio said nothing back: "
          f"{sum(1 for e in eps if not e.agent_reply)}")

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    md = [
        "# Correction episodes\n",
        "Every learner correction in the corpus, with the claim it challenged, "
        "what was on screen at the time, what the studio said back, and the "
        "belief updates the correction caused. Extracted from the traces with "
        "no model calls; the codes in `corrections.csv` are a separate step.\n",
    ]
    for i, e in enumerate(eps, 1):
        md.append(f"\n---\n\n## E{i:02d}  {e.session}  ·  {e.learner} challenged "
                  f"the {e.corrected_agent}  ·  route: {e.route}"
                  f"{'  ·  after a Coordinator nudge' if e.prompted else ''}\n")
        md.append("```\n" + e.block() + "\n```\n")
    (out / "correction_episodes.md").write_text("\n".join(md), encoding="utf-8")
    print(f"\nwrote {out / 'correction_episodes.md'}")

    if args.dry_run:
        if eps:
            system, msgs = C.build_prompt(eps[0], "A")
            print(f"\n--- one prompt, as a coder receives it ---\n{system}\n")
            print(msgs[0]["content"][:2500])
        print(f"\nwould make {2 * len(eps)} calls. None were made.")
        return 0

    from learnloop.llm.bedrock_provider import BedrockProvider
    provider = BedrockProvider(settings)
    rows = {}
    for rater in ("A", "B"):
        print(f"\ncoder {rater}: ", end="", flush=True)

        def prog(step, total):
            if step % 10 == 0 or step == total:
                print(f"{step}/{total} ", end="", flush=True)

        rows[rater] = C.code(provider, eps, rater=rater, on_progress=prog)
    print()

    print(f"\n{BAR}\nAGREEMENT, PER DIMENSION\n{BAR}")
    for dim in C.DIMENSIONS:
        a = [r[dim] for r in rows["A"]]
        b = [r[dim] for r in rows["B"]]
        print(f"  {dim:<30} kappa {cohens_kappa(a, b)}   "
              f"agreement {percent_agreement(a, b)}")

    print(f"\n{BAR}\nRESOLVED DISTRIBUTION (agreed codes only)\n{BAR}")
    resolved = []
    for i, e in enumerate(eps):
        row = {d: (rows["A"][i][d] if rows["A"][i][d] == rows["B"][i][d]
                   else "UNRESOLVED") for d in C.DIMENSIONS}
        resolved.append(row)
    for dim in C.DIMENSIONS:
        cnt = Counter(r[dim] for r in resolved)
        n = sum(v for k, v in cnt.items() if k != "UNRESOLVED")
        print(f"  {dim}")
        for cat in C.CATEGORIES[dim]:
            if cnt.get(cat):
                print(f"      {cat:<24} {cnt[cat]:>3}  {cnt[cat] / max(1, n):>6.0%}")
        if cnt.get("UNRESOLVED"):
            print(f"      {'(unresolved)':<24} {cnt['UNRESOLVED']:>3}")

    path = out / "corrections.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "session_id", "session", "group", "event_id", "learner",
            "corrected_agent", "route", "prompted", "runs_before",
            "belief_updates", "got_a_reply", "reply_agent",
            *[f"A_{d}" for d in C.DIMENSIONS],
            *[f"B_{d}" for d in C.DIMENSIONS],
            *[f"resolved_{d}" for d in C.DIMENSIONS],
            "note", "correction_text"])
        w.writeheader()
        for i, e in enumerate(eps):
            s = BY_ID.get(e.session_id)
            w.writerow({
                "session_id": e.session_id, "session": e.session,
                "group": s.group if s else "",
                "event_id": e.event_id, "learner": e.learner,
                "corrected_agent": e.corrected_agent, "route": e.route,
                "prompted": e.prompted, "runs_before": e.runs_before_in_window,
                "belief_updates": len(e.belief_updates),
                "got_a_reply": bool(e.agent_reply), "reply_agent": e.reply_agent,
                **{f"A_{d}": rows["A"][i][d] for d in C.DIMENSIONS},
                **{f"B_{d}": rows["B"][i][d] for d in C.DIMENSIONS},
                **{f"resolved_{d}": resolved[i][d] for d in C.DIMENSIONS},
                "note": rows["A"][i].get("note", ""),
                "correction_text": e.correction_text[:300]})
    print(f"\nwrote {path}  ({len(eps)} episodes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
