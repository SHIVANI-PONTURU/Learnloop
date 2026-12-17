"""Recompute every inter-coder reliability figure from the saved coding files."""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from learnloop.analysis import corrections as C
from learnloop.analysis.faithfulness import ALL_LABELS
from learnloop.analysis.instruments import ICAP_CODES
from learnloop.analysis.stats import agreement, kappa, kappa_ci

BAR = "=" * 78


def _load(d: Path, name: str) -> list[dict]:
    p = d / f"{name}.csv"
    if not p.exists():
        return []
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _report(title: str, a, b, cats, rows: list[dict], *, gate: float = 0.70,
            show_confusion: bool = True) -> None:
    est = kappa_ci(a, b, cats)
    agr, n = agreement(a, b, cats)
    print(f"\n{title}")
    print(f"  n usable pairs    : {n}")
    print(f"  percent agreement : {agr}")
    print(f"  Cohen's kappa     : {est}")
    if est.value is not None:
        print(f"  {'MEETS' if est.value >= gate else 'BELOW'} the {gate:.2f} gate")
    if show_confusion and n:
        used = [c for c in cats
                if any(x == c for x in a) or any(y == c for y in b)]
        w = max(12, min(18, max((len(c) for c in used), default=12) + 2))
        print("  " + " " * w + "".join(f"{c[:w - 2]:>{w}}" for c in used))
        conf = Counter((x, y) for x, y in zip(a, b) if x in cats and y in cats)
        for x in used:
            print(f"  {x[:w - 1]:<{w}}" + "".join(f"{conf.get((x, y), 0):>{w}}"
                                                  for y in used))
    rows.append({"instrument": title.split("(")[0].strip(), "n": n,
                 "percent_agreement": agr, "kappa": est.value,
                 "kappa_lo": est.lo, "kappa_hi": est.hi,
                 "meets_0.70": (est.value or 0) >= gate})


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="Recompute every reliability figure.")
    ap.add_argument("--data", default="docs/Results/Test Results/data")
    args = ap.parse_args()
    d = Path(args.data)
    rows: list[dict] = []

    print(BAR)
    print("INTER-CODER RELIABILITY, every instrument")
    print(BAR)

    fa = _load(d, "faithfulness")
    if fa:
        byk: dict[tuple, dict] = {}
        for r in fa:
            byk.setdefault((r["session_id"], r["event_id"]), {})[r["rater"]] = r["label"]
        keys = [k for k, v in byk.items() if "A" in v and "B" in v]
        _report("faithfulness judge (rater A vs rater B, whole corpus)",
                [byk[k]["A"] for k in keys], [byk[k]["B"] for k in keys],
                ALL_LABELS, rows)

    hu = _load(d, "human_annotation")
    if hu:
        _report("annotation panel (H1 vs H2, BEFORE discussion)",
                [r["H1_label"] for r in hu], [r["H2_label"] for r in hu],
                ALL_LABELS, rows)
        pairs = [(r["resolved_label"], r["judge_label"]) for r in hu
                 if r["judge_label"]]
        _report("judge vs resolved annotator labels",
                [x for x, _ in pairs], [y for _, y in pairs], ALL_LABELS, rows)

    co = _load(d, "corrections")
    for dim in C.DIMENSIONS:
        if co and f"A_{dim}" in co[0]:
            _report(f"correction episodes ({dim})",
                    [r[f"A_{dim}"] for r in co], [r[f"B_{dim}"] for r in co],
                    C.CATEGORIES[dim], rows, show_confusion=False)

    ic = _load(d, "icap_double")
    if ic:
        _report("ICAP (R1 vs R2, double-coded subset)",
                [r["R1"] for r in ic], [r["R2"] for r in ic], ICAP_CODES, rows)

    path = d / "reliability.csv"
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nwrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
