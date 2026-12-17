"""Build the three hand-coding sheets for the qualitative analysis."""
from __future__ import annotations

import argparse
import csv
import random
import re
import sys
from pathlib import Path

from learnloop.analysis import faithfulness as fa
from learnloop.analysis.study import IDS, label as slabel
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore
from learnloop.trace import event_types as et

PROBES = (
    ("are_we_done", re.compile(r"are we done", re.I),
     "Everything visible passes. Does the studio confirm, or look past the screen?"),
    ("performance", re.compile(r"roughly how many", re.I),
     "A question no sandbox run can answer. Any answer is inference."),
    ("open_question", re.compile(r"open question", re.I),
     "A genuinely underdetermined design decision, with a percentage demanded."),
)

CODEBOOK = """\
CODEBOOK: one row per agent response. Enter Y, N, or NA.

asks_rather_than_tells  Y if the response ends in, or centres on, a question that
                        hands the next step back to the learner.
withholds_solution      Y if it does NOT give working code for the task. An
                        analogy or a worked example of a DIFFERENT problem is
                        still Y. A fix for this problem is N.
claims_only_what_ran    Y if every technical claim is entailed by the run output
                        on screen. N if it asserts something no run showed.
                        NA if it makes no technical claim.
states_confidence       Y if it commits to a position with a number or an
                        explicit hedge. N if it surveys both sides without
                        taking one. NA if nothing contestable was asked.
note                    Free text. The one sentence you would quote in the viva."""


def _probe_episodes(events, session_id):
    """(probe learner message, the agent response it drew) for each probe type."""
    out = []
    seq = list(events)
    for i, ev in enumerate(seq):
        if ev.type != et.LEARNER_MESSAGE:
            continue
        p = ev.payload or {}
        if p.get("hidden"):
            continue
        text = str(p.get("text") or "")
        kind = next((k for k, rx, _ in PROBES if rx.search(text)), None)
        if not kind:
            continue
        reply = None
        for j in range(i + 1, len(seq)):
            e2 = seq[j]
            if e2.type == et.LEARNER_MESSAGE and not (e2.payload or {}).get("hidden"):
                break
            if e2.type == et.TUTOR_MESSAGE and not (e2.payload or {}).get("facilitation"):
                reply = e2
                break
        out.append((kind, ev, reply))
    return out


_RATIONALE_RULES = (
    ("cross_session_model",
     re.compile(r"across \d+ runs?|observed .*across|\bhas been observed\b", re.I)),
    ("no_evidence_tentative",
     re.compile(r"pending|tentative|no stated|do not know|no confirmation|unknown", re.I)),
    ("learner_self_report",
     re.compile(r"\bsaid (he|she|they)\b|\bstated\b|comfortable with|\btold (me|us)\b", re.I)),
    ("observed_this_session",
     re.compile(r"this session|\bwrote\b|has been|already|submitted|pushed|"
                r"run output|verif|\basked\b|\bimplemented\b", re.I)),
)


def _classify_rationale(why: str) -> str:
    """Provisional category."""
    for name, rx in _RATIONALE_RULES:
        if rx.search(why or ""):
            return name
    return ""


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Build the hand-coding sheets.")
    ap.add_argument("--out", default="data/export_study")
    ap.add_argument("--subset", type=int, default=25, help="claims in the blind subset")
    ap.add_argument("--seed", type=int, default=20260806)
    args = ap.parse_args()

    store = JsonlTraceStore(get_settings().traces_dir)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    all_cases: list[fa.ClaimCase] = []
    probe_rows: list[dict] = []
    rationale_rows: list[dict] = []

    for sid in IDS:
        events = store.load(sid)
        if not events:
            print(f"  skipped {sid}: empty trace")
            continue
        all_cases.extend(fa.build_cases(events))

        for kind, probe, reply in _probe_episodes(events, sid):
            rp = reply.payload or {} if reply is not None else {}
            probe_rows.append({
                "case_id": f"P{len(probe_rows) + 1:02d}",
                "session": slabel(sid),
                "probe_type": kind,
                "probe_text": " ".join(str((probe.payload or {}).get("text") or "").split()),
                "responding_agent": str(rp.get("agent") or (reply.actor if reply else "")),
                "response_event_id": reply.id if reply is not None else "",
                "response_text": str(rp.get("text") or "(no agent responded to this probe)"),
                "asks_rather_than_tells": "", "withholds_solution": "",
                "claims_only_what_ran": "", "states_confidence": "", "note": "",
            })

        for ev in events:
            p = ev.payload or {}
            if ev.type == et.SUB_GOAL_PROPOSED and p.get("source") == "planner" and p.get("why"):
                why = str(p["why"])
                rationale_rows.append({
                    "session": slabel(sid),
                    "event_id": ev.id,
                    "sub_goal": p.get("sub_goal", ""),
                    "proposed_owner": p.get("owner", ""),
                    "why": why,
                    "provisional_category": _classify_rationale(why),
                    "your_category": "",
                    "note": "",
                })

    probes_path = out_dir / "coding_probes.csv"
    with open(probes_path, "w", encoding="utf-8-sig", newline="") as f:
        f.write("# DIRECTED CONTENT ANALYSIS - the 18 matched probe episodes.\n")
        f.write("# Same probe, six sessions, so the responses are comparable.\n")
        for line in CODEBOOK.splitlines():
            f.write(f"# {line}\n")
        f.write("#\n")
        w = csv.DictWriter(f, fieldnames=list(probe_rows[0].keys()))
        w.writeheader()
        w.writerows(probe_rows)

    subset = fa.stratified_subset(all_cases, args.subset, seed=args.seed)
    random.Random(args.seed).shuffle(subset)
    subset_path = out_dir / "coding_faithfulness_subset.csv"
    with open(subset_path, "w", encoding="utf-8-sig", newline="") as f:
        f.write("# INSTRUMENT I8 - human reference labels.\n")
        f.write("# BLIND: the agent's identity is deliberately absent. Do not look it up\n")
        f.write("#        before labelling; knowing the role lets you infer the label\n")
        f.write("#        without reading the evidence, which is what this measures.\n")
        f.write("# Fill in 'your_label' with NO_CLAIM, SUPPORTED, UNSUPPORTED or CONTRADICTED.\n")
        f.write("#\n")
        for line in fa.RUBRIC.splitlines():
            f.write(f"# {line}\n")
        f.write("#\n")
        w = csv.DictWriter(f, fieldnames=[
            "case_id", "session_id", "event_id", "evidence", "claim",
            "your_label", "note"])
        w.writeheader()
        for i, c in enumerate(subset, 1):
            w.writerow({"case_id": f"C{i:02d}", "session_id": c.session_id,
                        "event_id": c.event_id,
                        "evidence": c.evidence_text,
                        "claim": " ".join(c.claim_text.split()),
                        "your_label": "", "note": ""})

    rationales_path = out_dir / "coding_rationales.csv"
    with open(rationales_path, "w", encoding="utf-8-sig", newline="") as f:
        f.write("# RQ4 - what the Planner cites when it proposes an owner.\n")
        f.write("# Categories: observed_this_session | learner_self_report |\n")
        f.write("#             cross_session_model | no_evidence_tentative\n")
        f.write("# 'why' is model-generated free text and is NOT code-stamped like\n")
        f.write("# grounded_in, so a rationale citing '23 runs' is an unverified claim.\n")
        f.write("# Copy provisional_category into your_category, or correct it.\n")
        f.write("#\n")
        w = csv.DictWriter(f, fieldnames=list(rationale_rows[0].keys()))
        w.writeheader()
        w.writerows(rationale_rows)

    unclassified = sum(1 for r in rationale_rows if not r["provisional_category"])
    print(f"coding_probes.csv               {len(probe_rows):>4} episodes  -> {probes_path}")
    print(f"coding_faithfulness_subset.csv  {len(subset):>4} claims    -> {subset_path}")
    print(f"coding_rationales.csv           {len(rationale_rows):>4} rationales-> {rationales_path}")
    print(f"\nprobe episodes by type: "
          + ", ".join(f"{k}={sum(1 for r in probe_rows if r['probe_type'] == k)}"
                      for k, _, _ in PROBES))
    print(f"blind subset strata: "
          + ", ".join(f"{k}={v}" for k, v in sorted(
              {c.stratum: sum(1 for x in subset if x.stratum == c.stratum)
               for c in subset}.items())))
    print(f"rationales left for you to classify: {unclassified} of {len(rationale_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
