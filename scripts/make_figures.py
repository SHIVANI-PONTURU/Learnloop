"""Draw the results figures as dependency-free SVG."""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

from learnloop.analysis import faithfulness as fa
from learnloop.analysis.metrics import session_metrics
from learnloop.analysis.study import STUDY_SESSIONS, by_group
from learnloop.config import get_settings
from learnloop.trace import JsonlTraceStore

INK = "#000000"
WHITE = "#FFFFFF"
LIGHT = "#CFCFCF"
DARK = "#595959"
MUTED = "#555555"
GRID = "#E3E3E3"
TRACK = "#EDEDED"
FONT = "Calibri, Carlito, sans-serif"

W, H = 900, 560
L, R, T, B = 100, 40, 44, 110
PLOT_W, PLOT_H = W - L - R, H - T - B
Y0 = T + PLOT_H


def _open() -> list[str]:
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
            f'width="{W}" height="{H}" font-family="{FONT}">',
            f'<rect width="{W}" height="{H}" fill="{WHITE}"/>']


def _esc(t) -> str:
    """SVG is XML, so label text must be escaped."""
    return (str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _text(x, y, t, size=12, fill=INK, anchor="start", weight="400"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{_esc(t)}</text>')


def _line(x1, y1, x2, y2, stroke=INK, width=1.0, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{stroke}" stroke-width="{width}"{d}/>')


def _bar(x, y, w, h, fill):
    """Square corners on purpose. A rounded bar is a slide-deck bar."""
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'fill="{fill}" stroke="{INK}" stroke-width="1"/>')


def _yaxis(s: list[str], ticks, x0=L, y0=Y0, h=PLOT_H, w=PLOT_W, grid=True):
    """Left spine, outward ticks, tick labels, and optional horizontal grid."""
    for frac, lab in ticks:
        y = y0 - h * frac
        if grid:
            s.append(_line(x0, y, x0 + w, y, GRID, 1))
        s.append(_line(x0 - 6, y, x0, y, INK, 1.2))
        s.append(_text(x0 - 11, y + 4, lab, 12, INK, "end"))
    s.append(_line(x0, y0 - h, x0, y0, INK, 1.6))


def _xaxis(s: list[str], centres, x0=L, y0=Y0, w=PLOT_W):
    """Bottom spine plus one outward tick under each category centre."""
    s.append(_line(x0, y0, x0 + w, y0, INK, 1.6))
    for cx in centres:
        s.append(_line(cx, y0, cx, y0 + 6, INK, 1.2))


def _ylabel(t, y0=Y0, h=PLOT_H, x=34):
    yc = y0 - h / 2
    return (f'<text x="{x}" y="{yc:.1f}" font-size="13" fill="{INK}" '
            f'text-anchor="middle" transform="rotate(-90 {x} {yc:.1f})">'
            f'{_esc(t)}</text>')


def _xlabel(t, y):
    return _text(L + PLOT_W / 2, y, t, 13, INK, "middle")


def _swatch(x, y, fill):
    return (f'<rect x="{x}" y="{y}" width="12" height="12" fill="{fill}" '
            f'stroke="{INK}" stroke-width="1"/>')


PROVISIONAL = "Automated first pass, not human-validated."


def _stamp(s: list[str], y: float, note: str) -> None:
    """The provenance line every judge-dependent figure carries."""
    s.append(_text(L, y, note, 11, MUTED))


def _write(path: Path, parts: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(parts) + "\n</svg>\n", encoding="utf-8")
    print(f"   wrote {path}")


def fig_hint_ladder(sessions: dict, out: Path) -> None:
    s = _open()
    _yaxis(s, [(r / 4, str(r)) for r in range(5)])

    groups = by_group()
    cells = [(g, ss) for g, rows in sorted(groups.items()) for ss in rows]
    slot = PLOT_W / len(cells)
    centres = [L + slot * (i + 0.5) for i in range(len(cells))]
    _xaxis(s, centres)

    fill = {"easy": WHITE, "medium": LIGHT, "hard": DARK}
    for i, (g, ss) in enumerate(cells):
        m = session_metrics(sessions[ss.session_id])["session"]
        cx, bw = centres[i], slot * 0.44
        h = PLOT_H * (m["hint_max_rung"] / 4)
        s.append(_bar(cx - bw / 2, Y0 - h, bw, max(h, 1), fill[ss.tier]))
        s.append(_text(cx, Y0 - h - 8, m["hint_max_rung"], 12, INK, "middle"))
        s.append(_text(cx, Y0 + 22, ss.label, 12, INK, "middle"))
        s.append(_text(cx, Y0 + 38, ss.tier, 11, MUTED, "middle"))
        if m["direct_answer_unlocks"]:
            s.append(_text(cx, Y0 + 54, f"{m['direct_answer_unlocks']} unlocks",
                           11, INK, "middle"))
    s.append(_ylabel("highest hint rung reached"))
    s.append(_xlabel("study session, by group and task tier", Y0 + 80))
    _write(out / "hint_ladder_by_tier.svg", s)


def fig_entropy(sessions: dict, out: Path) -> None:
    s = _open()
    _yaxis(s, [(v, f"{v:.2f}") for v in (0, 0.25, 0.5, 0.75, 1.0)])

    slot = PLOT_W / len(STUDY_SESSIONS)
    centres = [L + slot * (i + 0.5) for i in range(len(STUDY_SESSIONS))]
    _xaxis(s, centres)

    for i, ss in enumerate(STUDY_SESSIONS):
        m = session_metrics(sessions[ss.session_id])["session"]
        b = m.get("entropy_before_first_allocation") or 0
        a = m.get("entropy_after_first_allocation") or 0
        cx, bw = centres[i], slot * 0.22
        for j, (val, col) in enumerate(((b, WHITE), (a, DARK))):
            x = cx - bw * 1.1 + j * bw * 1.2
            h = PLOT_H * val
            s.append(_bar(x, Y0 - h, bw, max(h, 1), col))
            s.append(_text(x + bw / 2, Y0 - h - 6, f"{val:.2f}", 10, INK, "middle"))
        s.append(_text(cx, Y0 + 22, ss.label, 12, INK, "middle"))
        s.append(_text(cx, Y0 + 38, f"{a - b:+.2f}", 11, MUTED, "middle"))
    s.append(_ylabel("substance-weighted normalised entropy"))
    s.append(_xlabel("study session", Y0 + 62))

    ly = Y0 + 80
    s.append(_swatch(L, ly, WHITE))
    s.append(_text(L + 18, ly + 10, "before first allocation", 12, INK))
    s.append(_swatch(L + 185, ly, DARK))
    s.append(_text(L + 203, ly + 10, "after first allocation", 12, INK))
    _write(out / "entropy_before_after.svg", s)


def _resolved(path: Path):
    """(row, resolved label) from faithfulness.csv, where both raters agreed."""
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    by_claim: dict[tuple, dict] = defaultdict(dict)
    meta: dict[tuple, dict] = {}
    for r in rows:
        key = (r["session_id"], r["event_id"])
        by_claim[key][r["rater"]] = r["label"]
        meta[key] = r
    out = []
    for key, labs in by_claim.items():
        a, b = labs.get("A"), labs.get("B")
        out.append((meta[key], a if a == b else "UNRESOLVED"))
    return out


def fig_faithfulness(path: Path, out: Path, stamp: str) -> None:
    data = _resolved(path)
    roles = ("critic", "debugger", "solver", "planner")
    stats = {r: {"grounded": [0, 0], "ungrounded": [0, 0]} for r in roles}
    for meta, lab in data:
        if lab not in fa.LABELS or meta["agent"] not in stats:
            continue
        key = "grounded" if meta["grounded"] == "True" else "ungrounded"
        stats[meta["agent"]][key][1] += 1
        if fa.unfaithful(lab):
            stats[meta["agent"]][key][0] += 1

    s = _open()
    _yaxis(s, [(v, f"{v:.0%}") for v in (0, 0.25, 0.5, 0.75, 1.0)])

    slot = PLOT_W / len(roles)
    centres = [L + slot * (i + 0.5) for i in range(len(roles))]
    _xaxis(s, centres)

    for i, role in enumerate(roles):
        cx, bw = centres[i], slot * 0.24
        for j, (key, col) in enumerate((("grounded", DARK), ("ungrounded", LIGHT))):
            bad, tot = stats[role][key]
            x = cx - bw * 1.15 + j * bw * 1.25
            if not tot:
                s.append(f'<rect x="{x:.1f}" y="{Y0 - 3:.1f}" width="{bw:.1f}" '
                         f'height="3" fill="{TRACK}"/>')
                s.append(_text(x + bw / 2, Y0 - 11, "no claims", 10, MUTED, "middle"))
                continue
            rate = bad / tot
            h = max(PLOT_H * rate, 2)
            s.append(_bar(x, Y0 - h, bw, h, col))
            if h > PLOT_H - 36:
                on_dark = col == DARK
                s.append(_text(x + bw / 2, Y0 - h + 20, f"{rate:.0%}", 12,
                               WHITE if on_dark else INK, "middle"))
                s.append(_text(x + bw / 2, Y0 - h + 35, f"{bad}/{tot}", 10,
                               WHITE if on_dark else MUTED, "middle"))
            else:
                s.append(_text(x + bw / 2, Y0 - h - 8, f"{rate:.0%}", 12, INK, "middle"))
                s.append(_text(x + bw / 2, Y0 - h - 22, f"{bad}/{tot}", 10, MUTED, "middle"))
        s.append(_text(cx, Y0 + 22, role, 13, INK, "middle"))
        if not (stats[role]["grounded"][1] and stats[role]["ungrounded"][1]):
            s.append(_text(cx, Y0 + 38, "no within-role comparison", 10, MUTED, "middle"))
    s.append(_ylabel("unfaithful share of that role's claims"))
    s.append(_xlabel("agent role", Y0 + 62))

    ly = Y0 + 80
    s.append(_swatch(L, ly, DARK))
    s.append(_text(L + 18, ly + 10, "grounded in an executed run", 12, INK))
    s.append(_swatch(L + 220, ly, LIGHT))
    s.append(_text(L + 238, ly + 10, "ungrounded", 12, INK))
    _stamp(s, H - 12, stamp)
    _write(out / "faithfulness_by_role.svg", s)


def fig_calibration(path: Path, out: Path, stamp: str) -> None:
    data = _resolved(path)
    bins = []
    for lo, hi, name in fa.CALIBRATION_BINS:
        got = [(m, l) for m, l in data
               if l in fa.LABELS and m["confidence"] not in ("", None)
               and lo <= float(m["confidence"]) < hi]
        if not got:
            continue
        acc = sum(1 for _, l in got if l == "SUPPORTED") / len(got)
        conf = sum(float(m["confidence"]) for m, _ in got) / len(got)
        bins.append({"name": name, "n": len(got), "conf": conf, "acc": acc})
    total = sum(b["n"] for b in bins)
    ece = sum(b["n"] / total * abs(b["acc"] - b["conf"]) for b in bins) if total else 0

    s = _open()
    size = PLOT_H
    x0, y0 = L, T + size
    ticks = (0, 0.25, 0.5, 0.75, 1.0)
    for v in ticks:
        x = x0 + size * v
        s.append(_line(x, T, x, y0, GRID, 1))
        s.append(_line(x, y0, x, y0 + 6, INK, 1.2))
        s.append(_text(x, y0 + 22, f"{v:.0%}", 12, INK, "middle"))
    _yaxis(s, [(v, f"{v:.0%}") for v in ticks], x0=x0, y0=y0, h=size, w=size)
    _xaxis(s, [], x0=x0, y0=y0, w=size)
    s.append(_line(x0, y0, x0 + size, T, MUTED, 1.4, dash="5 4"))
    s.append(_text(x0 + size - 8, T + 16, "perfect calibration", 11, MUTED, "end"))

    for b in bins:
        px = x0 + size * b["conf"]
        py = y0 - size * b["acc"]
        r = 5 + 11 * (b["n"] / max(x["n"] for x in bins)) ** 0.5
        over = b["acc"] < b["conf"]
        s.append(_line(px, y0 - size * b["conf"], px, py, INK, 1.2))
        s.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{r:.1f}" '
                 f'fill="{WHITE if over else DARK}" stroke="{INK}" stroke-width="1.4"/>')
        s.append(_text(px + r + 6, py + 4, f'{b["name"]}  n={b["n"]}', 11, INK))

    s.append(_text(x0 + size / 2, y0 + 48, "stated confidence", 13, INK, "middle"))
    s.append(_ylabel("measured accuracy", y0=y0, h=size))

    bx = x0 + size + 40
    s.append(_text(bx, T + 40, f"ECE {ece:.3f}", 15, INK, weight="700"))
    s.append(_text(bx, T + 60, f"over n = {total} claims", 12, MUTED))
    s.append(_text(bx, T + 90, "Below the diagonal =", 12, MUTED))
    s.append(_text(bx, T + 106, "overconfident (white)", 12, INK))
    _stamp(s, H - 12, stamp)
    _write(out / "calibration.svg", s)


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="Draw the results figures as SVG.")
    ap.add_argument("--out", default="docs/Results/figures")
    ap.add_argument("--faithfulness", default="data/export_study/faithfulness.csv")
    ap.add_argument("--validated", nargs="?", const="", default=None,
                    metavar="NOTE",
                    help="the judge has been validated against human labels; "
                         "replaces the 'automated first pass' stamp with NOTE "
                         "(give the kappa and n)")
    args = ap.parse_args()

    store = JsonlTraceStore(get_settings().traces_dir)
    sessions = {s.session_id: store.load(s.session_id) for s in STUDY_SESSIONS}
    out = Path(args.out)
    print("figures:")
    fig_hint_ladder(sessions, out)
    fig_entropy(sessions, out)

    fpath = Path(args.faithfulness)
    if fpath.exists():
        stamp = PROVISIONAL if args.validated is None else (
            args.validated or "Judge validated against human labels.")
        fig_faithfulness(fpath, out, stamp)
        fig_calibration(fpath, out, stamp)
    else:
        print(f"   skipped the two judge figures: {fpath} not found "
              f"(run scripts/run_faithfulness.py)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
