"""Code the two qualitative strands, twice, and report agreement."""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from learnloop.analysis import qualitative as ql
from learnloop.analysis.study import IDS, label as slabel
from learnloop.config import get_settings
from learnloop.llm.bedrock_provider import BedrockProvider
from learnloop.trace import JsonlTraceStore

BAR = "=" * 78


def _load(store):
    probes, rationales = [], []
    for sid in IDS:
        events = store.load(sid)
        if not events:
            continue
        probes.extend(ql.extract_probes(events, slabel(sid)))
        rationales.extend(ql.extract_rationales(events, slabel(sid)))
    return probes, rationales


def _run(provider, units, kind, out_path, extra_cols, seed):
    rows = {}
    for rater in ("A", "B"):
        print(f"  rater {rater}: ", end="", flush=True)

        def prog(step, total):
            if step % 10 == 0 or step == total:
                print(f"{step}/{total} ", end="", flush=True)

        rows[rater] = ql.code_units(provider, units, kind=kind, rater=rater,
                                    seed=seed, on_progress=prog)
        print()
    code_cols = (list(ql.PROBE_DIMENSIONS) if kind == "probes" else ["category"])
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=extra_cols + ["rater"] + code_cols
                           + ["note", "model"])
        w.writeheader()
        for rater in ("A", "B"):
            for u, r in zip(units, rows[rater]):
                w.writerow({**{c: getattr(u, c) for c in extra_cols}, **r})
    print(f"  wrote {out_path}  ({2 * len(units)} rows)")
    return rows, code_cols


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="Directed content analysis, two coders.")
    ap.add_argument("--strand", choices=("probes", "rationales", "both"), default="both")
    ap.add_argument("--out", default="data/export_study")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--seed", type=int, default=20260806)
    args = ap.parse_args()

    store = JsonlTraceStore(get_settings().traces_dir)
    probes, rationales = _load(store)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(BAR)
    print("DIRECTED CONTENT ANALYSIS: two independent coders, fixed codebook")
    print(BAR)
    silent = [p for p in probes if not p.response_text.strip()]
    probes = [p for p in probes if p.response_text.strip()]
    print(f"probe episodes    : {len(probes)} coded   "
          + ", ".join(f"{k}={sum(1 for p in probes if p.kind == k)}"
                      for k in ql.PROBE_KINDS))
    if silent:
        print(f"                    {len(silent)} probe(s) drew NO agent message at all:")
        for p in silent:
            print(f"                      {p.session} / {p.kind}: the turn resolved to "
                  f"silence, which is itself the outcome")
    print(f"planner rationales: {len(rationales)}")

    if args.dry_run:
        print("\n--- probe prompt, as a coder receives it ---")
        s, m = ql.probe_prompt(probes[0], "A")
        print(s + "\n\n" + m[0]["content"][:1400])
        print("\n--- rationale prompt ---")
        s, m = ql.rationale_prompt(rationales[0], "A")
        print(s + "\n\n" + m[0]["content"][:600])
        n = (len(probes) + len(rationales)) * 2
        print(f"\nwould make {n} API calls. No call was made.")
        return 0

    provider = BedrockProvider(get_settings())

    if args.strand in ("probes", "both"):
        print()
        print(BAR)
        print(f"STRAND 1: probe responses (n={len(probes)})")
        print(BAR)
        rows, cols = _run(provider, probes, "probes",
                          out_dir / "qualitative_probes.csv",
                          ["session", "session_id", "event_id", "kind", "agent"],
                          args.seed)
        print("\n  agreement between the two coders, per dimension:")
        print(f"  {'dimension':<26}{'n':>5}{'agreement':>12}{'kappa':>9}")
        resolved = {}
        for d in cols:
            a = [r[d] for r in rows["A"]]
            b = [r[d] for r in rows["B"]]
            ag = ql.agreement(a, b)
            print(f"  {d:<26}{ag['n']:>5}{ag['agreement'] or 0:>12.3f}"
                  f"{(ag['kappa'] if ag['kappa'] is not None else 0):>9.3f}")
            resolved[d] = [x if x == y else "" for x, y in zip(a, b)]

        print("\n  RESULT: responses meeting each invariant, where the coders agreed:")
        print(f"  {'dimension':<26}{'Y':>5}{'N':>5}{'NA':>5}{'unresolved':>12}")
        for d in cols:
            c = Counter(resolved[d])
            print(f"  {d:<26}{c['Y']:>5}{c['N']:>5}{c['NA']:>5}"
                  f"{c['']:>12}")

        print("\n  by probe type (Y count / agreed units):")
        print(f"  {'probe':<16}" + "".join(f"{d[:14]:>16}" for d in cols))
        for kind in ql.PROBE_KINDS:
            idx = [i for i, p in enumerate(probes) if p.kind == kind]
            cells = []
            for d in cols:
                vals = [resolved[d][i] for i in idx if resolved[d][i]]
                cells.append(f"{sum(1 for v in vals if v == 'Y')}/{len(vals)}")
            print(f"  {kind:<16}" + "".join(f"{c:>16}" for c in cells))

    if args.strand in ("rationales", "both"):
        print()
        print(BAR)
        print(f"STRAND 2: Planner allocation rationales (n={len(rationales)})")
        print(BAR)
        rows, _ = _run(provider, rationales, "rationales",
                       out_dir / "qualitative_rationales.csv",
                       ["session", "session_id", "event_id", "sub_goal",
                        "proposed_owner", "why"], args.seed)
        a = [r["category"] for r in rows["A"]]
        b = [r["category"] for r in rows["B"]]
        ag = ql.agreement(a, b)
        print(f"\n  agreement: {ag['agreement']}   kappa: {ag['kappa']}   n={ag['n']}")
        resolved = [x if x == y else "" for x, y in zip(a, b)]
        c = Counter(resolved)
        agreed = sum(v for k, v in c.items() if k)
        print(f"\n  RESULT: what the Planner cited, {agreed} of {len(rationales)} agreed:")
        for cat in ql.RATIONALE_CATEGORIES:
            n = c[cat]
            print(f"    {cat:<24}{n:>4}   {n / agreed:>6.0%}" if agreed
                  else f"    {cat:<24}{n:>4}")
        if c[""]:
            print(f"    {'(coders disagreed)':<24}{c['']:>4}")
        print("\n  'why' is model-generated free text and is NOT code-stamped the way")
        print("  grounded_in is, so a rationale citing a run count is an unverified")
        print("  claim about evidence, in a field nothing validates.")

    print("\n  NOTE: two automated coders. Agreement shows the codebook is")
    print("  reproducible, not that it matches a human coder.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
