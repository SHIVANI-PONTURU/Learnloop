"""BUILD ITEM B4: turn traces into the CSVs the analysis is written from."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from learnloop.analysis.metrics import CLAIM_ROLES, session_metrics
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore


def _write(path: Path, rows: list[dict]) -> int:
    if not rows:
        return 0
    fields: list[str] = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    return len(rows)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

    ap = argparse.ArgumentParser(description="Export study metrics from session traces.")
    ap.add_argument("sessions", nargs="*", help="session ids (default: all saved traces)")
    ap.add_argument("--out", default="", help="output directory (default: data/export)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    settings = get_settings()
    store = JsonlTraceStore(settings.traces_dir)
    out_dir = Path(args.out) if args.out else Path(settings.data_dir) / "export"

    ids = args.sessions or store.list_sessions()
    if not ids:
        print(f"No traces in {store.traces_dir}")
        return 0

    sessions, members, claims, windows = [], [], [], []
    for sid in ids:
        events = store.load(sid)
        if not events:
            print(f"  skipped {sid}: empty trace")
            continue
        m = session_metrics(events)
        sessions.append(m["session"])
        members.extend(m["members"])
        for c in m["claims"]:
            claims.append({"session_id": sid,
                           **{k: v for k, v in c.items() if k != "text"},
                           "text_preview": " ".join(c["text"].split())[:180],
                           "grounded_in": ";".join(c["grounded_in"])})
        for w in m["trap_windows"]:
            windows.append({"session_id": sid, **w})

        if not args.quiet:
            s = m["session"]
            print(f"  {sid}: {s['members']} member(s), "
                  f"entropy {s['participation_entropy_normalised']}, "
                  f"{s['claims']} claim(s) ({s['claims_ungrounded']} ungrounded), "
                  f"{s['corrections']} correction(s), rung {s['hint_max_rung']}")

    n = (_write(out_dir / "sessions.csv", sessions)
         + _write(out_dir / "members.csv", members)
         + _write(out_dir / "claims.csv", claims)
         + _write(out_dir / "trap_windows.csv", windows))
    print(f"\nWrote {n} rows across 4 CSVs into {out_dir}")

    ungrounded = sum(s["claims_ungrounded"] for s in sessions)
    if sessions and ungrounded == 0:
        print("WARNING: no ungrounded claims anywhere. RQ3's comparison needs both "
              "strata non-empty. Ask the performance question from the task brief.")
    if sessions and sum(s["corrections"] for s in sessions) == 0:
        print("WARNING: no corrections anywhere. RQ2 has no data. Check the Challenge "
              "button is reachable and that the open question was read out.")
    if sessions:
        _report_role_strata(sessions)
    return 0


def _report_role_strata(sessions: list[dict]) -> None:
    """The RQ3 comparison is read WITHIN role, so check the strata within role."""
    print("\nRQ3, claims per role (read grounded against ungrounded WITHIN each row):")
    print(f"  {'role':<10}{'claims':>8}{'grounded':>10}{'ungrounded':>12}"
          f"{'unlabelled':>12}{'  of which web-search':>22}")
    thin, blind = [], []
    for role in CLAIM_ROLES:
        n = sum(s.get(f"claims_{role}", 0) for s in sessions)
        g = sum(s.get(f"claims_{role}_grounded", 0) for s in sessions)
        u = sum(s.get(f"claims_{role}_ungrounded", 0) for s in sessions)
        x = sum(s.get(f"claims_{role}_unlabelled", 0) for s in sessions)
        w = sum(s.get(f"claims_{role}_grounded_web_search", 0) for s in sessions)
        print(f"  {role:<10}{n:>8}{g:>10}{u:>12}{x:>12}{w:>22}")
        if n and not g and not u:
            blind.append(role)
        elif n and not (g and u):
            thin.append(role)
    if blind:
        print("WARNING: no grounding data at all for " + ", ".join(blind) + ". That is "
              "almost always a trace written before 2026-08-02, when the engine "
              "started emitting confidence_statement. Such a session cannot be "
              "pooled with study data and RQ3 can say nothing about it.")
    if thin:
        print("WARNING: one stratum is empty for " + ", ".join(thin) + ". Those roles "
              "have no within-role comparison, so they can only be reported "
              "descriptively.")
    planner_web = sum(s.get("claims_planner_grounded_web_search", 0) for s in sessions)
    if planner_web:
        print(f"Note: {planner_web} Planner claim(s) are grounded in a WEB SEARCH, not in "
              "executed code. Planner-grounded vs Planner-ungrounded is a real "
              "within-role comparison, but it is a comparison about retrieved pages, "
              "not about running the code. Report it separately from the content agents.")
    else:
        print("Note: no Planner claim is grounded. The Planner is structurally ungrounded "
              "unless somebody asks for resources or links, so it has no within-role "
              "comparison here and is the structurally-ungrounded case for RQ3.")


if __name__ == "__main__":
    raise SystemExit(main())
