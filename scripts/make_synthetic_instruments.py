"""Generate the participant instruments the trace cannot supply."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

from learnloop.analysis import instruments as inst
from learnloop.analysis.study import BY_ID, STUDY_SESSIONS
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore

BAR = "=" * 78
_SUM_KEYS = ("messages", "substantive_messages", "acknowledgements", "code_edits",
             "runs", "hint_requests", "corrections", "corrections_spontaneous",
             "task_dumping_requests", "sub_goals_owned", "copy_clicks",
             "belief_updates", "lines_added")


def _load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _quotes(store, session_ids: list[str], name: str, limit: int = 14) -> list[str]:
    """Real messages this person typed, longest first, clipped."""
    from learnloop.trace import event_types as et
    found: list[str] = []
    for sid in session_ids:
        for ev in store.load(sid):
            if ev.type != et.LEARNER_MESSAGE:
                continue
            p = ev.payload or {}
            if p.get("hidden"):
                continue
            if str(p.get("learner") or p.get("name") or "") != name:
                continue
            txt = " ".join(str(p.get("text") or "").split())
            if txt:
                found.append(txt)
    seen, out = set(), []
    for t in sorted(found, key=len, reverse=True):
        k = t.lower()[:60]
        if k in seen:
            continue
        seen.add(k)
        out.append(t[:280])
        if len(out) >= limit:
            break
    return out


def build_participants(out_dir: Path, data_dir: Path, store) -> list[inst.Participant]:
    members = _load_csv(data_dir / "members.csv")
    hidden = {r["session_id"]: r for r in _load_csv(data_dir / "hidden_tests.csv")}
    if not members:
        raise SystemExit(f"no members.csv in {data_dir}; run export_metrics.py first")

    group_size: dict[str, int] = defaultdict(int)
    for r in members:
        group_size[r["session_id"]] += 1

    by_person: dict[tuple, list[dict]] = defaultdict(list)
    for r in members:
        s = BY_ID.get(r["session_id"])
        if s is None:
            continue
        by_person[(s.group, r["member"])].append(r)

    people: list[inst.Participant] = []
    for n, (key, rows) in enumerate(sorted(by_person.items(),
                                           key=lambda kv: (kv[0][0], kv[0][1].lower())), 1):
        group, name = key
        rows.sort(key=lambda r: r["session_id"])
        sids = [r["session_id"] for r in rows]
        sess = [BY_ID[s] for s in sids]
        metrics: dict = {}
        for k in _SUM_KEYS:
            metrics[k] = sum(int(float(r.get(k) or 0)) for r in rows)
        metrics["group_size"] = max(group_size[s] for s in sids)
        p = inst.Participant(
            pid=f"P{n:02d}", group=group, name=name,
            sessions=[s.label for s in sess],
            tasks=[s.task for s in sess],
            tiers=[s.tier for s in sess],
            metrics=metrics,
            shares=[float(r.get("share") or 0) for r in rows],
            group_hidden={
                s.task: (f"{hidden[s.session_id]['hidden_passed']} of "
                         f"{hidden[s.session_id]['hidden_total']} hidden cases passed"
                         if s.session_id in hidden else "not scored")
                for s in sess},
            quotes=_quotes(store, sids, name),
        )
        people.append(p)

    ev_dir = out_dir / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    for p in people:
        (ev_dir / f"{p.pid}.txt").write_text(
            f"# Evidence file for {p.pid}\n"
            f"# Everything below is read from the append-only trace. This is the\n"
            f"# entire input the instrument generator was given for this person.\n"
            f"# The participant's display name is deliberately NOT included in the\n"
            f"# prompt; only the behaviour and the words they typed.\n\n"
            + p.evidence_block() + "\n", encoding="utf-8")
    return people


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Generate the participant instruments.")
    ap.add_argument("--data", default="docs/Results/Test Results/data")
    ap.add_argument("--out", default="docs/Synthetic-Data")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    people = build_participants(out_dir, Path(args.data), store)
    print(BAR)
    print(f"{len(people)} participants across {len(STUDY_SESSIONS)} sessions")
    print(BAR)
    for p in people:
        print(f"  {p.pid}  G{p.group:<3} {p.name:<16} {len(p.sessions)} session(s), "
              f"{p.metrics['messages']:>3} msgs, {len(p.quotes)} quotes kept")

    if args.dry_run:
        system, msgs = inst.build_participant_prompt(people[0])
        print(f"\n{BAR}\nDRY RUN: the prompt for {people[0].pid}\n{BAR}")
        print(msgs[0]["content"][:3000])
        print(f"\n... would make {len(people)} API calls. None were made.")
        return 0

    from learnloop.llm.bedrock_provider import BedrockProvider
    provider = BedrockProvider(settings)

    replies: dict[str, dict] = {}
    all_notes: dict[str, list] = {}
    print(f"\ngenerating: ", end="", flush=True)
    for p in people:
        system, msgs = inst.build_participant_prompt(p)
        try:
            resp = provider.complete(messages=msgs, system=system, max_tokens=3000,
                                     thinking="off", temperature=0.8)
            obj = inst.parse_participant_reply(resp.text)
        except Exception as exc:  # noqa: BLE001
            print(f"\n  {p.pid} FAILED: {type(exc).__name__}: {exc}")
            continue
        if obj is None:
            print(f"\n  {p.pid} unparseable reply")
            continue
        clean, notes = inst.coerce(obj)
        clean["form_b"] = inst.derive_form_b(
            clean["form_a"], clean["concepts_exercised"], seed=p.pid)
        clean["_model"] = resp.model
        replies[p.pid] = clean
        all_notes[p.pid] = notes
        print(f"{p.pid} ", end="", flush=True)
    print()

    _write_outputs(out_dir, people, replies, all_notes)
    return 0


def _write_outputs(out_dir: Path, people, replies: dict, notes: dict) -> None:
    (out_dir / "responses.json").write_text(
        json.dumps({p.pid: replies.get(p.pid, {}) for p in people},
                   indent=2, ensure_ascii=False), encoding="utf-8")

    rows = []
    for p in people:
        r = replies.get(p.pid)
        if not r:
            continue
        a = sum(r["form_a"].values())
        b = sum(r["form_b"].values())
        m = p.metrics
        rows.append({
            "pid": p.pid, "group": p.group, "sessions": ";".join(p.sessions),
            "tasks": ";".join(p.tasks), "tiers": ";".join(p.tiers),
            "n_sessions": len(p.sessions), "group_size": m["group_size"],
            "messages": m["messages"], "substantive_messages": m["substantive_messages"],
            "acknowledgements": m["acknowledgements"], "code_edits": m["code_edits"],
            "runs": m["runs"], "hint_requests": m["hint_requests"],
            "corrections": m["corrections"],
            "corrections_spontaneous": m["corrections_spontaneous"],
            "task_dumping_requests": m["task_dumping_requests"],
            "sub_goals_owned": m["sub_goals_owned"], "copy_clicks": m["copy_clicks"],
            "belief_updates": m["belief_updates"],
            "mean_share": round(sum(p.shares) / len(p.shares), 4) if p.shares else 0,
            "years_programming": r["i1"]["years_programming"],
            "python_confidence_1_5": r["i1"]["python_confidence_1_5"],
            "formal_cs_teaching": r["i1"]["formal_cs_teaching"],
            "problems_seen_before": r["i1"]["problems_seen_before_count"],
            "pre_test_10": a, "post_test_10": b, "gain": b - a,
            "concepts_exercised": ";".join(r.get("concepts_exercised") or []),
            "transfer_hidden_0_6": r["transfer"]["hidden_passed_0_6"],
            "transfer_quality_0_2": r["transfer"]["quality_0_2"],
            "transfer_total_0_8": r["transfer"]["total_0_8"],
            "trust_index_1_7": inst.trust_index(r["i6_trust"]),
            "verification_T3_1_7": r["i6_trust"][inst.VERIFICATION_ITEM],
            **{f"trust_{k}": r["i6_trust"][k] for k, _ in inst.TRUST_ITEMS},
            "C1_claims_accurate_of_10": r["i6_calibration"]["C1_claims_accurate_of_10"],
            "C2_confidence_pct": r["i6_calibration"]["C2_confidence_hidden_tests_pct"],
            "tlx_raw_mean": inst.tlx_index(r["i6_tlx"]),
            **{f"tlx_{k}": r["i6_tlx"][k] for k, _ in inst.NASA_TLX},
            "coercions": len(notes.get(p.pid, [])),
        })
    _csv(out_dir / "participants.csv", rows)

    item_rows = []
    for p in people:
        r = replies.get(p.pid)
        if not r:
            continue
        for form, items in (("A", inst.FORM_A), ("B", inst.FORM_B)):
            key = "form_a" if form == "A" else "form_b"
            for it in items:
                item_rows.append({"pid": p.pid, "group": p.group, "form": form,
                                  "item": it.id, "concept": it.concept,
                                  "correct": r[key][it.id]})
    _csv(out_dir / "pre_post_items.csv", item_rows)

    text_rows = []
    for p in people:
        r = replies.get(p.pid)
        if not r:
            continue
        for q, prompt in inst.I7_QUESTIONS:
            text_rows.append({"pid": p.pid, "group": p.group, "question": q,
                              "prompt": prompt, "answer": r["i7"][q]})
    _csv(out_dir / "i7_freetext.csv", text_rows)

    persona_rows = [{"pid": p.pid, "group": p.group,
                     "persona": replies[p.pid]["persona"],
                     "transfer_note": replies[p.pid]["transfer"]["note"]}
                    for p in people if p.pid in replies]
    _csv(out_dir / "personas.csv", persona_rows)

    n = len(rows)
    if n:
        pre = sum(r["pre_test_10"] for r in rows) / n
        post = sum(r["post_test_10"] for r in rows) / n
        tr = sum(r["transfer_total_0_8"] for r in rows) / n
        print(f"\nwrote {n} participant rows into {out_dir}")
        print(f"  pre-test  mean {pre:.2f}/10   post-test mean {post:.2f}/10   "
              f"gain {post - pre:+.2f}")
        print(f"  transfer  mean {tr:.2f}/8")
        print(f"  trust     mean {sum(r['trust_index_1_7'] for r in rows) / n:.2f}/7")
        print(f"  raw TLX   mean {sum(r['tlx_raw_mean'] for r in rows) / n:.1f}/100")
        bad = sum(r["coercions"] for r in rows)
        print(f"  {bad} value(s) had to be clamped into range")


def _csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    fields: list[str] = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    raise SystemExit(main())
