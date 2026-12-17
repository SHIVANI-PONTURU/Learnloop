"""Draw every results figure, in colour, as PDF for LaTeX and PNG to look at.

Colour carries meaning wherever it can. Difficulty tier is always the same
three colours, grounded and ungrounded are always the same pair, and the
palette is separated in lightness as well as hue so the figures survive a
monochrome print and a colour vision deficiency (see ``analysis.figstyle``).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from learnloop.analysis import figstyle as F
from learnloop.analysis.instruments import ICAP_CODES
from learnloop.analysis.study import BY_ID, STUDY_SESSIONS, TIER_ORDER

TIERS = ("easy", "medium", "hard")

# Figures that sit two-to-a-row are drawn at the width they will be
# PLACED at (about 0.5\linewidth = 3.35in), not at full text width, so
# their 9pt labels survive into the compiled PDF instead of shrinking to
# half that. Full-width figures keep FULL.
FULL, HALF = 6.3, 3.15


def _load(path: Path, name: str) -> list[dict]:
    p = path / f"{name}.csv"
    if not p.exists():
        return []
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _f(r, k, d=0.0):
    try:
        return float(r.get(k) or d)
    except (TypeError, ValueError):
        return d


def _order(labels):
    """Session labels in group then tier order, which is how they are read."""
    rank = {s.label: (s.group, TIER_ORDER.index(s.tier)) for s in STUDY_SESSIONS}
    return sorted(labels, key=lambda x: rank.get(x, (99, 9)))


def _tier_legend(ax, **kw):
    F.legend_swatches(ax, [(F.TIER_COLOURS[t], t) for t in TIERS], **kw)


def fig_hint_ladder(res, data, out):
    """Deepest hint rung reached, one bar per session, coloured by tier."""
    sessions = _load(data, "sessions")
    rows = [(BY_ID[r["session_id"]], int(_f(r, "hint_max_rung")))
            for r in sessions if r["session_id"] in BY_ID]
    rows.sort(key=lambda x: (TIER_ORDER.index(x[0].tier), -x[1], x[0].label))
    fig, ax = F.new(6.3, 2.9)
    xs, labels, spans = [], [], []
    pos = 0
    for tier in TIERS:
        grp = [r for r in rows if r[0].tier == tier]
        if not grp:
            continue
        start = pos
        for s, rung in grp:
            ax.bar(pos, rung, width=0.78, **F.tier_style(tier), zorder=3)
            if rung:
                ax.text(pos, rung + 0.08, str(rung), ha="center", va="bottom",
                        fontsize=8, color=F.INK, zorder=4)
            xs.append(pos)
            labels.append(s.label)
            pos += 1
        spans.append((tier, start, pos - 1))
        pos += 0.8
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=90)
    ax.set_ylabel("deepest hint rung reached")
    ax.set_ylim(0, 5.3)
    ax.set_yticks([0, 1, 2, 3, 4])
    for tier, a, b in spans:
        ax.text((a + b) / 2, 4.95, tier, ha="center", va="bottom", fontsize=9,
                color=F.TIER_COLOURS[tier], fontweight="bold")
    ax.axhline(4, color=F.MUTED, linewidth=0.8, linestyle=(0, (3, 3)), zorder=2)
    ax.text(pos - 0.6, 4.45, "rung 4: asking again unlocks the direct answer",
            ha="right", va="bottom", fontsize=8, color=F.MUTED)
    F.save(fig, out, "F1_hint_ladder_by_tier")


def fig_icap(res, data, out):
    """Engagement mix by tier as a share, stacked, Passive at the left."""
    icap = _load(data, "icap")
    if not icap:
        return
    by_tier: dict[str, Counter] = defaultdict(Counter)
    for r in icap:
        if r["icap"] in ICAP_CODES:
            by_tier[r["tier"]][r["icap"]] += 1
    tiers = [t for t in TIERS if by_tier.get(t)]
    fig, ax = F.new(HALF, 2.35)
    order = ("P", "A", "C", "I")
    style = {"P": F.SLATE, "A": F.MIST, "C": F.AMBER, "I": F.BLUE}
    ink = {"P": "white", "A": F.INK, "C": "#3D2A05", "I": "white"}
    bottoms = [0.0] * len(tiers)
    for code in order:
        vals = [by_tier[t][code] / max(1, sum(by_tier[t].values())) for t in tiers]
        ax.barh(range(len(tiers)), vals, left=bottoms, height=0.6,
                facecolor=style[code], edgecolor=F.INK, zorder=3)
        for j, (v, b) in enumerate(zip(vals, bottoms)):
            if v > 0.11:
                ax.text(b + v / 2, j, f"{v:.0%}", ha="center", va="center",
                        fontsize=8, color=ink[code], zorder=4)
        bottoms = [b + v for b, v in zip(bottoms, vals)]
    ax.set_yticks(range(len(tiers)))
    ax.set_yticklabels([f"{t}\n(n={sum(by_tier[t].values())})" for t in tiers])
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("share of learner turns")
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    F.legend_swatches(
        ax, [(style[c], n) for c, n in zip(order, ("Passive", "Active",
                                                   "Constructive", "Interactive"))],
        loc="lower center", bbox_to_anchor=(0.5, -0.52), ncol=2)
    F.save(fig, out, "F2_icap_by_tier")


def fig_engagement_transfer(res, data, out):
    """Engagement against transfer, one point per participant."""
    rows = res["all"]["rq1"].get("engagement_transfer", {}).get("rows") or []
    if len(rows) < 4:
        return
    fig, ax = F.new(4.2, 3.2)
    ax.scatter([r["mean_icap"] for r in rows], [r["transfer"] for r in rows],
               s=34, facecolor=F.BLUE, edgecolor=F.INK, linewidth=0.7,
               alpha=0.85, zorder=3)
    xs = [r["mean_icap"] for r in rows]
    ys = [r["transfer"] for r in rows]
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den > 0:
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
        lo, hi = min(xs), max(xs)
        ax.plot([lo, hi], [my + b * (lo - mx), my + b * (hi - mx)],
                color=F.ROSE, linewidth=1.3, zorder=2)
    est = res["all"]["rq1"]["engagement_transfer"]["r_meanicap_transfer"]
    ax.set_xlabel("mean ICAP index (P=1 … I=4)")
    ax.set_ylabel("transfer task score (0–8)")
    ax.set_ylim(-0.4, 8.4)
    if est.get("value") is not None:
        ax.text(0.97, 0.03,
                f"r = {est['value']:.2f}  [{est['lo']:.2f}, {est['hi']:.2f}]\nn = {n}",
                transform=ax.transAxes, ha="right", va="bottom", fontsize=8,
                color=F.MUTED)
    F.save(fig, out, "F3_engagement_transfer")


def fig_hidden(res, data, out):
    """Hidden-test score per session, grouped and coloured by tier."""
    ht = _load(data, "hidden_tests")
    if not ht:
        return
    ht = [r for r in ht if int(_f(r, "hidden_total"))]
    ht.sort(key=lambda r: (TIER_ORDER.index(r["tier"]), -_f(r, "hidden_score")))
    fig, ax = F.new(HALF, 2.45)
    pos, xs, labels, spans = 0, [], [], []
    for tier in TIERS:
        grp = [r for r in ht if r["tier"] == tier]
        if not grp:
            continue
        start = pos
        for r in grp:
            v = _f(r, "hidden_score")
            ax.bar(pos, v, width=0.78, **F.tier_style(tier), zorder=3)
            xs.append(pos)
            labels.append(r["session"])
            pos += 1
        spans.append((tier, start, pos - 1))
        pos += 0.8
    ax.set_xticks(xs)
    ax.set_xticklabels(labels, rotation=90)
    ax.set_ylim(0, 1.22)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_ylabel("share of hidden cases passed")
    for tier, a, b in spans:
        ax.text((a + b) / 2, 1.06, tier, ha="center", va="bottom", fontsize=9,
                color=F.TIER_COLOURS[tier], fontweight="bold")
    F.save(fig, out, "F4_hidden_tests")


def fig_calibration(res, data, out):
    """Stated confidence against measured accuracy, per confidence bin."""
    bins = res["all"]["rq2"]["system_calibration"]["bins"]
    bins = [b for b in bins if b["n"]]
    if not bins:
        return
    fig, ax = F.new(HALF, 2.75)
    ax.plot([0.5, 1.0], [0.5, 1.0], color=F.MUTED, linewidth=1.0,
            linestyle=(0, (3, 3)), zorder=1)
    ax.text(0.985, 0.995, "perfect calibration", fontsize=8, color=F.MUTED,
            ha="right", va="bottom", rotation=38)
    xs = [b["stated"] for b in bins]
    ys = [b["accuracy"] for b in bins]
    ax.fill_between(xs, ys, xs, color=F.ROSE, alpha=0.13, zorder=1)
    for b, x, y in zip(bins, xs, ys):
        ci = b.get("accuracy_ci") or {}
        if ci.get("lo") is not None:
            ax.plot([x, x], [ci["lo"], ci["hi"]], color=F.BLUE, linewidth=1.1,
                    zorder=2)
    ax.plot(xs, ys, color=F.BLUE, linewidth=1.5, zorder=3)
    ax.scatter(xs, ys, s=38, facecolor=F.BLUE, edgecolor=F.INK, linewidth=0.8,
               zorder=4)
    for b, x, y in zip(bins, xs, ys):
        ax.annotate(f"n={b['n']}", (x, y), textcoords="offset points",
                    xytext=(7, -11), fontsize=8, color=F.MUTED)
    ax.set_xlabel("stated confidence")
    ax.set_ylabel("share of claims labelled SUPPORTED")
    ax.set_xlim(0.5, 1.0)
    ax.set_ylim(0, 1.0)
    ece = res["all"]["rq2"]["system_calibration"]["ece"]
    n = res["all"]["rq2"]["system_calibration"]["n"]
    if ece is not None:
        ax.text(0.03, 0.95, f"ECE = {ece:.3f}\nn = {n}", transform=ax.transAxes,
                ha="left", va="top", fontsize=8, color=F.INK)
    F.save(fig, out, "F5_system_calibration")


def fig_learner_calibration(res, data, out):
    """What each participant thought the studio got right, against what it did."""
    rows = res["all"]["rq2"].get("learner_calibration", {}).get("rows") or []
    if not rows:
        return
    rows = sorted(rows, key=lambda r: r["gap"])
    fig, ax = F.new(6.3, 2.9)
    ys = range(len(rows))
    for i, r in zip(ys, rows):
        over = r["estimated"] >= r["actual"]
        ax.plot([r["actual"], r["estimated"]], [i, i],
                color=F.ROSE if over else F.TEAL, linewidth=1.6, alpha=0.75,
                zorder=1)
    ax.scatter([r["actual"] for r in rows], list(ys), s=26, marker="o",
               facecolor=F.BLUE, edgecolor=F.INK, linewidth=0.6, zorder=3,
               label="measured (judge labels)")
    ax.scatter([r["estimated"] for r in rows], list(ys), s=30, marker="D",
               facecolor=F.AMBER, edgecolor=F.INK, linewidth=0.7, zorder=3,
               label="participant's estimate")
    ax.set_yticks(list(ys))
    ax.set_yticklabels([r["pid"] for r in rows], fontsize=7)
    ax.set_xlabel("accurate claims out of the last ten")
    ax.set_xlim(0, 10.4)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", fontsize=8)
    F.save(fig, out, "F6_learner_calibration")


def fig_corrections(res, data, out):
    """Corrections per session, split by the route that recorded them."""
    sessions = _load(data, "sessions")
    rows = [(BY_ID[r["session_id"]], int(_f(r, "corrections_button")),
             int(_f(r, "corrections_keyword")))
            for r in sessions if r["session_id"] in BY_ID]
    rows.sort(key=lambda x: -(x[1] + x[2]))
    fig, ax = F.new(6.3, 2.7)
    xs = range(len(rows))
    btn = [r[1] for r in rows]
    kw = [r[2] for r in rows]
    ax.bar(xs, btn, width=0.72, facecolor=F.BLUE, edgecolor=F.INK, zorder=3)
    ax.bar(xs, kw, width=0.72, bottom=btn, facecolor=F.AMBER, edgecolor=F.INK,
           zorder=3)
    for x, (b, k) in zip(xs, zip(btn, kw)):
        if b + k:
            ax.text(x, b + k + 0.12, str(b + k), ha="center", va="bottom",
                    fontsize=8, color=F.INK, zorder=4)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([r[0].label for r in rows], rotation=90)
    ax.set_ylabel("corrections recorded")
    F.legend_swatches(ax, [(F.BLUE, "Challenge button"), (F.AMBER, "typed phrase")],
                      loc="upper right")
    F.save(fig, out, "F7_corrections")


def fig_faithfulness(res, data, out):
    """The primary RQ3 figure: unfaithfulness within role, grounded vs not."""
    by_role = res["all"]["rq3"]["by_role"]
    roles = [r for r in ("critic", "debugger", "solver", "planner")
             if by_role.get(r, {}).get("n")]
    from matplotlib.patches import Rectangle
    fig, ax = F.new(HALF, 2.7)
    w = 0.36
    cols = (F.GROUNDED, F.UNGROUNDED)
    ticks = []
    for i, role in enumerate(roles):
        d = by_role[role]
        ns = []
        for j, key in enumerate(("grounded", "ungrounded")):
            est = d.get(key)
            x = i + (j - 0.5) * w
            if est is None or est.get("value") is None:
                # An empty stratum is drawn as a stub so the gap is visible
                # rather than looking like a value of zero.
                ax.add_patch(Rectangle((x - w / 2, 0), w, 0.02,
                                       facecolor="#E9EDF2", edgecolor="none"))
                ns.append("0")
                continue
            ns.append(str(est["n"]))
            ax.bar(x, est["value"], width=w, facecolor=cols[j], edgecolor=F.INK,
                   zorder=3)
            ax.plot([x, x], [est["lo"], est["hi"]], color=F.INK, linewidth=1.0,
                    zorder=4)
        ticks.append(f"{role.title()}\n{'/'.join(ns)}")
    ax.set_xticks(range(len(roles)))
    ax.set_xticklabels(ticks)
    ax.set_ylabel("claims labelled unfaithful")
    ax.set_xlabel("role, and claims grounded / ungrounded", labelpad=2)
    ax.set_ylim(0, 1.22)
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    F.legend_swatches(ax, [(F.GROUNDED, "grounded"),
                           (F.UNGROUNDED, "ungrounded")], loc="upper left",
                      ncol=2, columnspacing=1.0, handlelength=1.2)
    F.save(fig, out, "F8_faithfulness_by_role")


def fig_grounding_composition(res, data, out):
    """Why the pooled grounded-vs-ungrounded figure cannot be read as an effect."""
    claims = _load(data, "claims")
    if not claims:
        return
    roles = ("critic", "debugger", "solver", "planner")
    cols = {"critic": F.TEAL, "debugger": F.BLUE, "solver": F.PLUM,
            "planner": F.AMBER}
    ink = {"critic": "white", "debugger": "white", "solver": "white",
           "planner": "#3D2A05"}
    g = Counter(r["agent"] for r in claims if r["grounded"].lower() == "true")
    u = Counter(r["agent"] for r in claims if r["grounded"].lower() != "true")
    fig, ax = F.new(5.6, 2.4)
    for row, cnt in enumerate((g, u)):
        total = max(1, sum(cnt[r] for r in roles))
        left = 0.0
        for role in roles:
            v = cnt[role] / total
            if v <= 0:
                continue
            ax.barh(row, v, left=left, height=0.55, facecolor=cols[role],
                    edgecolor=F.INK, zorder=3)
            if v > 0.06:
                ax.text(left + v / 2, row, f"{role[:4].title()}\n{cnt[role]}",
                        ha="center", va="center", fontsize=7.5,
                        color=ink[role], zorder=4)
            left += v
    ax.set_yticks([0, 1])
    ax.set_yticklabels([f"grounded\n(n={sum(g[r] for r in roles)})",
                        f"ungrounded\n(n={sum(u[r] for r in roles)})"])
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_xlabel("share of the stratum")
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    F.save(fig, out, "F9_grounding_composition")


def fig_entropy_before_after(res, data, out):
    """Equity before and after the first sub-goal was taken, within session."""
    rows = res["all"]["rq4"]["allocation_split"]["rows"]
    if not rows:
        return
    rows = sorted(rows, key=lambda r: r["before"])
    fig, ax = F.new(6.3, 2.9)
    ys = range(len(rows))
    for i, r in zip(ys, rows):
        up = r["after"] >= r["before"]
        ax.plot([r["before"], r["after"]], [i, i],
                color=F.TEAL if up else F.ROSE, linewidth=1.8, alpha=0.8,
                zorder=1)
    ax.scatter([r["before"] for r in rows], list(ys), s=30, marker="o",
               facecolor=F.AMBER, edgecolor=F.INK, linewidth=0.8, zorder=3,
               label="before the first allocation")
    ax.scatter([r["after"] for r in rows], list(ys), s=30, marker="D",
               facecolor=F.BLUE, edgecolor=F.INK, linewidth=0.7, zorder=3,
               label="after")
    ax.set_yticks(list(ys))
    ax.set_yticklabels([r["session"] for r in rows], fontsize=8)
    ax.set_xlabel("normalised participation entropy (1.0 = an even split)")
    ax.set_xlim(0.3, 1.02)
    ax.grid(axis="x")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower left", fontsize=8)
    F.save(fig, out, "F10_entropy_before_after")


def fig_member_shares(res, data, out):
    """Every member's substance share, one stacked bar per session."""
    members = _load(data, "members")
    if not members:
        return
    by_session: dict[str, list] = defaultdict(list)
    for r in members:
        if r["session_id"] in BY_ID:
            by_session[BY_ID[r["session_id"]].label].append(_f(r, "share"))
    labels = _order(by_session)
    fig, ax = F.new(6.3, 2.8)
    for x, lab in enumerate(labels):
        shares = sorted(by_session[lab], reverse=True)
        bottom = 0.0
        for i, s in enumerate(shares):
            ax.bar(x, s, bottom=bottom, width=0.74, **F.bar_style(i), zorder=3)
            if s > 0.08:
                ax.text(x, bottom + s / 2, f"{s:.0%}", ha="center", va="center",
                        fontsize=7.5, color=F.on(i), zorder=4)
            bottom += s
        n = len(shares)
        ax.plot([x - 0.37, x + 0.37], [1 / n, 1 / n], color=F.INK,
                linewidth=1.0, linestyle=(0, (2, 2)), zorder=5)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=90)
    ax.set_ylim(0, 1.02)
    ax.set_ylabel("share of substance-weighted contribution")
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.text(len(labels) - 0.5, 1.0, "dashed = an even split", ha="right",
            va="bottom", fontsize=8, color=F.MUTED)
    F.save(fig, out, "F11_member_shares")


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
    ap = argparse.ArgumentParser(description="Draw the results figures.")
    ap.add_argument("--results", default="docs/Results/results.json")
    ap.add_argument("--data", default="docs/Results/data")
    ap.add_argument("--out", default="docs/Results/figures")
    args = ap.parse_args()

    res = json.loads(Path(args.results).read_text(encoding="utf-8"))
    data = Path(args.data)
    out = Path(args.out)

    made = []
    for fn in (fig_hint_ladder, fig_icap, fig_engagement_transfer, fig_hidden,
               fig_calibration, fig_learner_calibration, fig_corrections,
               fig_faithfulness, fig_grounding_composition,
               fig_entropy_before_after, fig_member_shares):
        try:
            fn(res, data, out)
            made.append(fn.__name__)
        except Exception as exc:  # noqa: BLE001
            print(f"  {fn.__name__} FAILED: {type(exc).__name__}: {exc}")
    print(f"drew {len(made)} figure(s) into {out}")
    for p in sorted(out.glob("*.pdf")):
        print(f"  {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
