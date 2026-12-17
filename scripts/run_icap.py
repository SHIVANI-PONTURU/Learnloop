"""INSTRUMENT: ICAP-code every learner turn, with a double-coded subset for kappa."""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

from learnloop.analysis import instruments as inst
from learnloop.analysis.stats import agreement, kappa_ci
from learnloop.analysis.study import BY_ID, IDS, label as slabel
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore
from learnloop.trace import event_types as et

BAR = "=" * 78

FRAMING = {
    "R1": ("You are coding learner turns from a group programming session "
           "against the ICAP framework. Apply the codebook literally."),
    "R2": ("You are the second coder on this dataset. Read the context, then the "
           "turn, and apply the codebook as written."),
}


def collect_turns(store, session_ids) -> list[dict]:
    """Every real learner turn, with the three messages that came before it."""
    out: list[dict] = []
    for sid in session_ids:
        events = list(store.load(sid))
        history: list[str] = []
        for ev in events:
            p = ev.payload or {}
            if ev.type == et.TUTOR_MESSAGE:
                who = str(p.get("agent") or ev.actor or "agent").title()
                history.append(f"{who}: {' '.join(str(p.get('text') or '').split())[:400]}")
            elif ev.type == et.TOOL_RESULT and not p.get("tool"):
                rc = p.get("returncode")
                history.append(f"[the code was run; exit status {rc}]")
            elif ev.type == et.LEARNER_MESSAGE:
                if p.get("hidden"):
                    continue
                who = str(p.get("learner") or "learner")
                text = " ".join(str(p.get("text") or "").split())
                if text:
                    out.append({
                        "session_id": sid, "session": slabel(sid),
                        "group": BY_ID[sid].group if sid in BY_ID else "",
                        "tier": BY_ID[sid].tier if sid in BY_ID else "",
                        "event_id": ev.id, "learner": who, "text": text,
                        "context": "\n".join(history[-3:]) or "(this is the "
                                   "first thing said in the session)",
                    })
                history.append(f"{who}: {text[:400]}")
    return out


def build_prompt(turn: dict, rater: str) -> tuple[str, list[dict]]:
    system = f"{FRAMING[rater]}\n\n{inst.ICAP_CODEBOOK}"
    user = (f"WHAT CAME BEFORE\n{'-' * 56}\n{turn['context']}\n\n"
            f"THE TURN TO CODE (spoken by {turn['learner']})\n{'-' * 56}\n{turn['text']}")
    return system, [{"role": "user", "content": user}]


def parse(text: str) -> tuple[str, str]:
    raw = (text or "").strip()
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            code = str(obj.get("code", "")).strip().upper()[:1]
            if code in inst.ICAP_CODES:
                return code, str(obj.get("reason", "")).strip()
        except json.JSONDecodeError:
            pass
    for c in inst.ICAP_CODES:
        if re.search(rf"\b{c}\b", raw.upper()):
            return c, " ".join(raw.split())[:160]
    return "UNPARSED", " ".join(raw.split())[:160]


def code_all(provider, turns, rater, seed, on_progress=None) -> list[dict]:
    order = list(range(len(turns)))
    random.Random(seed + (0 if rater == "R1" else 11)).shuffle(order)
    out: dict[int, dict] = {}
    for step, idx in enumerate(order, 1):
        system, messages = build_prompt(turns[idx], rater)
        try:
            resp = provider.complete(messages=messages, system=system, max_tokens=200,
                                     thinking="off", temperature=0)
            code, reason = parse(resp.text)
        except Exception as exc:  # noqa: BLE001
            code, reason = "ERROR", f"{type(exc).__name__}: {exc}"
        out[idx] = {"code": code, "reason": reason}
        if on_progress:
            on_progress(step, len(order))
    return [out[i] for i in range(len(turns))]


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="ICAP-code every learner turn.")
    ap.add_argument("--out", default="docs/Results/Test Results/data")
    ap.add_argument("--double", type=float, default=0.2,
                    help="fraction double-coded for the kappa")
    ap.add_argument("--seed", type=int, default=20260812)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    turns = collect_turns(store, IDS)

    print(BAR)
    print(f"{len(turns)} learner turns across {len(IDS)} sessions")
    print(BAR)
    per_session = Counter(t["session"] for t in turns)
    for s in sorted(per_session, key=lambda x: -per_session[x]):
        print(f"  {s:<9} {per_session[s]:>4}")

    rng = random.Random(args.seed)
    idx = list(range(len(turns)))
    rng.shuffle(idx)
    double = sorted(idx[:max(2, int(round(args.double * len(turns))))])
    print(f"\ndouble-coded subset: {len(double)} turns "
          f"({len(double) / len(turns):.0%})")

    if args.dry_run:
        system, msgs = build_prompt(turns[12], "R1")
        print(f"\n--- system ---\n{system}\n\n--- user ---\n{msgs[0]['content']}")
        print(f"\nwould make {len(turns) + len(double)} calls. None were made.")
        return 0

    from learnloop.llm.bedrock_provider import BedrockProvider
    provider = BedrockProvider(settings)

    def prog(step, total):
        if step % 25 == 0 or step == total:
            print(f"{step}/{total} ", end="", flush=True)

    print("\nR1 (all turns): ", end="", flush=True)
    r1 = code_all(provider, turns, "R1", args.seed, prog)
    print("\nR2 (double-coded subset): ", end="", flush=True)
    sub = [turns[i] for i in double]
    r2 = code_all(provider, sub, "R2", args.seed, prog)
    print()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "icap.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=[
            "session_id", "session", "group", "tier", "event_id",
            "learner", "icap", "reason", "text"])
        w.writeheader()
        for t, r in zip(turns, r1):
            w.writerow({**{k: t[k] for k in
                           ("session_id", "session", "group", "tier",
                            "event_id", "learner")},
                        "icap": r["code"], "reason": r["reason"],
                        "text": t["text"][:400]})

    with open(out / "icap_double.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["session_id", "event_id", "R1", "R2", "text"])
        w.writeheader()
        for j, i in enumerate(double):
            w.writerow({"session_id": turns[i]["session_id"],
                        "event_id": turns[i]["event_id"],
                        "R1": r1[i]["code"], "R2": r2[j]["code"],
                        "text": turns[i]["text"][:200]})

    a = [r1[i]["code"] for i in double]
    b = [r["code"] for r in r2]
    print(f"\n{BAR}\nICAP RELIABILITY (double-coded subset, n={len(double)})\n{BAR}")
    agree, n_pairs = agreement(a, b, inst.ICAP_CODES)
    print(f"  usable pairs      : {n_pairs}")
    print(f"  percent agreement : {agree}")
    est = kappa_ci(a, b, inst.ICAP_CODES)
    k = est.value
    print(f"  Cohen's kappa     : {est}")
    print("  VERDICT: meets the 0.70 gate the evidence plan sets."
          if (k or 0) >= 0.70 else
          "  VERDICT: BELOW the 0.70 gate. Revise the codebook and re-code.")
    print(f"  {'R1 \\ R2':<12}" + "".join(f"{c:>8}" for c in inst.ICAP_CODES))
    for x in inst.ICAP_CODES:
        print(f"  {x:<12}" + "".join(
            f"{sum(1 for p, q in zip(a, b) if p == x and q == y):>8}"
            for y in inst.ICAP_CODES))

    dist = Counter(r["code"] for r in r1)
    n = sum(dist[c] for c in inst.ICAP_CODES)
    print(f"\n{BAR}\nICAP DISTRIBUTION over all {len(turns)} turns\n{BAR}")
    for c in inst.ICAP_CODES:
        print(f"  {c}  {dist[c]:>4}  {dist[c] / max(1, n):>6.1%}")
    bad = sum(v for k2, v in dist.items() if k2 not in inst.ICAP_CODES)
    if bad:
        print(f"  unparsed/error: {bad}")
    mean = sum(inst.ICAP_WEIGHT[c] * dist[c] for c in inst.ICAP_CODES) / max(1, n)
    print(f"  mean ICAP index (P=1, A=2, C=3, I=4): {mean:.3f}")
    print(f"\nwrote {out / 'icap.csv'} and {out / 'icap_double.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
