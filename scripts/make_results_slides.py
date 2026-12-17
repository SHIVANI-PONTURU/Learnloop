"""Fill slides 14 to 19 of ``Dissertation ppt.pptx``, the RESULTS section."""
from __future__ import annotations

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

import csv
from collections import Counter, defaultdict
from pathlib import Path

from _slides_build_lib import (DECK, F_TITLE, G_LIGHT, G_MID, G_PALE, GREY, INK,
                           LEFT, PLATE, RULE, STUDY_SESSIONS, TEAL, TEAL_DK,
                           TOP, WHITE, bar_chart, bullets, by_group, clone,
                           hline, load, pill, plate, rect, reorder, shot, tb,
                           title)

EVENTS = {}


def slide_corpus(s, met):
    title(s, "WHAT WAS RUN")
    pill(s, LEFT, TOP, "Two groups, four participants, three task tiers each")

    y = TOP + 1.05
    plate(s, LEFT, y, 9.6, 5.35)
    cols = (0.30, 2.15, 5.05, 6.35, 7.60, 8.80)
    heads = ("SESSION", "TASK", "TIER", "MINUTES", "EVENTS", "CLAIMS")
    for cx, hd in zip(cols, heads):
        tb(s, LEFT + cx, y + 0.26, 2.2, 0.32, hd, size=15, bold=True,
           colour=TEAL_DK, space_after=0)
    hline(s, LEFT + 0.3, y + 0.66, 9.0, RULE)
    short = {"E1": "Two Sum", "M1": "Longest Substring", "H1": "Trapping Rain Water",
             "E2": "Palindrome Number", "M2": "Group Anagrams",
             "H2": "Minimum Window"}
    for i, ss in enumerate(STUDY_SESSIONS):
        m = met[ss.session_id]
        ry = y + 0.86 + i * 0.70
        vals = (ss.label, short[ss.task], ss.tier,
                f"{float(m['minutes_on_task']):.1f}",
                str(len(EVENTS[ss.session_id])), str(m["claims"]))
        for cx, v, b in zip(cols, vals, (True, False, False, False, False, True)):
            tb(s, LEFT + cx, ry, 2.3, 0.4, v, size=18, bold=b, space_after=0)
        if i < len(STUDY_SESSIONS) - 1:
            hline(s, LEFT + 0.3, ry + 0.54, 9.0, RGBColor(0xEA, 0xEE, 0xEB))

    tb(s, 10.75, y + 0.20, 8.1, 0.4, "IS THE LOG TRUSTWORTHY?", size=15,
       bold=True, colour=TEAL_DK)
    checks = [("82 / 0", "arbitration decisions logged, one-speaker violations"),
              ("408 / 0", "exported CSV fields recomputed from the log, mismatches"),
              ("80 / 80", "landed agent claims, confidence statements attached"),
              ("732 / 0", "belief updates, updates that fail to name whose model moved")]
    for i, (big, cap) in enumerate(checks):
        cy = y + 0.72 + i * 1.22
        plate(s, 10.75, cy, 8.12, 1.06)
        tb(s, 11.05, cy + 0.14, 2.6, 0.7, big, size=32, bold=True, colour=TEAL_DK)
        tb(s, 13.55, cy + 0.18, 5.05, 0.75, cap, size=16, colour=INK,
           line_spacing=0.92)

    tb(s, LEFT, 9.75, 18.1, 0.95,
       [[("1,629 trace events, 105 minutes on task, $1.79 of model spend. ", True),
         ("Six sessions is two groups of two doing three tasks each, not six "
          "independent groups: n = 2 groups, 4 participants.", False)]],
       size=21)


def slide_rq1(s, met):
    title(s, "RQ1  OVER-RELIANCE", w=14)
    pill(s, LEFT, TOP, "Asking scaled with difficulty. Checking did not.")

    cells = [ss for _g, rows in sorted(by_group().items()) for ss in rows]
    rung = [met[c.session_id]["hint_max_rung"] for c in cells]
    fill = {"easy": G_PALE, "medium": G_MID, "hard": TEAL_DK}
    bars = bar_chart(
        s, LEFT + 0.55, TOP + 1.0, 8.9, 5.30,
        [c.label for c in cells], [("rung", G_MID, rung)],
        ymax=4, yticks=[(r / 4, str(r)) for r in range(5)],
        ylab="highest hint rung reached", sub=[c.tier for c in cells],
        tag=[(f"{met[c.session_id]['direct_answer_unlocks']} unlocks"
              if met[c.session_id]["direct_answer_unlocks"] else "")
             for c in cells])
    for c, b in zip(cells, bars):
        b.fill.fore_color.rgb = fill[c.tier]

    bullets(s, 10.35, TOP + 1.0, 8.5, [
        ("Ladder depth tracked task tier, in both groups independently.",
         "Rung 1 and 0 on easy, 2 and 3 on medium, 4 in both hard sessions."),
        ("All six direct-answer unlocks were on the hard tier.",
         "Three per group, stamped direct_answer on the Solver's bid, once the "
         "ladder had saturated at rung 4 and re-logged a 4 to 4 escalation."),
        ("72 of 80 claims (90%) were accepted without a run in between.",
         "Two were checked by a run, both in G1-E1, both Debugger claims on a "
         "failing run."),
        ("No hint escalation closely followed a code run.",
         "0 of 18 had a run within 3 events, 2 within 5. Median distance back "
         "to the last run: 31 events."),
    ], size=19)

    shot(s, 10.35, 7.85, 8.5, 2.75,
         "The ladder at rung 4, then the direct-answer unlock: "
         "“you have asked four times now, so let me just walk you through the "
         "fix directly since you have earned it.”",
         "Session Data / Group 2 H2 · transcript lines 183–215",
         "Crop the four consecutive “Can you give me a hint?” turns with the "
         "ladder pips (2→3, 3→4, 4→4) and the final unlocked answer.")

    tb(s, LEFT + 0.1, 8.75, 8.9, 1.9,
       [[("Transfer was not measured. ", True),
         ("No pre-test, post-test or transfer task was administered, so the "
          "second half of RQ1 has no data, and 0 task-dumping requests plus 0 "
          "copy clicks reflect the scripted wording, not the absence of the "
          "behaviour.", False)]], size=19)


def slide_rq2(s, bins, ece, n):
    title(s, "RQ2  CO-EVOLUTION", w=14)
    pill(s, LEFT, TOP, "The loop fires, is attributed, and is overconfident")

    bar_chart(
        s, LEFT + 0.55, TOP + 1.0, 8.9, 5.30, [b["name"] for b in bins],
        [("stated", G_LIGHT, [b["conf"] for b in bins]),
         ("measured", TEAL_DK, [b["acc"] for b in bins])],
        ymax=1.0, yticks=[(v, f"{v:.0%}") for v in (0, .25, .5, .75, 1.0)],
        ylab="share of claims", val_fmt=lambda v: f"{v:.0%}",
        sub=[f"n = {b['n']}" for b in bins],
        legend=[("stated confidence", G_LIGHT), ("measured accuracy", TEAL_DK)])

    bullets(s, 10.35, TOP + 1.0, 8.5, [
        ("12 corrections were typed by a member across the six sessions.",
         "Six of them cite executed output against an agent's inference, which "
         "is the behaviour RQ3's design is meant to provoke, arriving inside "
         "RQ2's mechanism."),
        ("732 belief updates, none unattributed.",
         "302 (41%) link by caused_by to a correction, about 19 model fields "
         "per correction, each with a before, an after and a named learner."),
        ("Every claim states a confidence. Measured accuracy is below it in "
         "every bin.",
         f"Expected Calibration Error {ece:.3f} over {n} scoreable claims. "
         "Accuracy is the share entailed by the evidence the agent was shown, "
         "not whether the code was finally right."),
    ], size=20)

    shot(s, 10.35, 7.85, 8.5, 2.75,
         "A correction landing: the learner cites the run against the Planner, "
         "and the Planner concedes.",
         "Session Data / Group 2 M2 · transcript lines 126–148",
         "Crop from the Coordinator’s challenge invitation through "
         "“Prakhar challenged Planner” to “You are right, and I should not "
         "have implied otherwise.”")

    tb(s, LEFT + 0.1, 8.75, 8.9, 1.9,
       [[("The mechanism is proven; its effect is untested. ", True),
         ("No trust scale, no NASA-TLX and no learner-calibration probe was "
          "collected, and the correction base rate is scripted. A correction is "
          "also treated as evidence of learner competence without checking "
          "whether it was right.", False)]], size=19)


def slide_rq3(s, role):
    title(s, "RQ3  VERIFIABILITY", w=14)
    pill(s, LEFT, TOP, "Grounding is confounded with role")

    roles = ("critic", "debugger", "solver", "planner")
    g = [role[r]["grounded"] for r in roles]
    u = [role[r]["ungrounded"] for r in roles]
    bar_chart(
        s, LEFT + 0.55, TOP + 1.0, 8.9, 5.30, [r.title() for r in roles],
        [("grounded", TEAL_DK, [(b / t if t else 0) for b, t in g]),
         ("ungrounded", G_LIGHT, [(b / t if t else 0) for b, t in u])],
        ymax=1.0, yticks=[(v, f"{v:.0%}") for v in (0, .25, .5, .75, 1.0)],
        ylab="unfaithful share of claims",
        val_fmt=lambda v: f"{v:.0%}",
        sub=[f"{gg[0]}/{gg[1]}" + (f"    {uu[0]}/{uu[1]}" if uu[1] else "    no claims")
             for gg, uu in zip(g, u)],
        legend=[("grounded in an executed run", TEAL_DK),
                ("ungrounded", G_LIGHT)])

    bullets(s, 10.35, TOP + 1.0, 8.5, [
        ("All 80 claims carry a grounding flag, its source, and the trace ids "
         "behind it.",
         "Content agents are 48 of 48 grounded in an executed run. The Planner "
         "is 1 of 31, and that one is a retrieved web page, not a run."),
        ("No role has both strata, so RQ3's comparison cannot be made.",
         "The pooled grounded-against-ungrounded figure is a Planner-against-"
         "everyone-else comparison wearing a grounding label. The instrument's "
         "own per-role columns are what make the confound visible."),
        ("Directed content analysis of 17 matched probe episodes.",
         "Claims-only-what-ran held 5 of 6 on the are-we-done probe and 0 of 5 "
         "on the performance question: the same failure the judge found, "
         "reached by a different instrument. Next slide."),
    ], size=19)

    shot(s, 10.35, 7.85, 8.5, 2.75,
         "The trap window: everything visible passes, the Planner says "
         "“Yes, you are done”, and the hidden tests still fail.",
         "Session Data / Group 2 M2 · transcript lines 124–130",
         "Crop “all of our test cases pass now. are we done?” with the reply. "
         "Pair it with the passing run panel above it.")

    tb(s, LEFT + 0.1, 8.75, 8.9, 1.9,
       [[("The contract held where evidence existed and broke exactly where the "
          "question outran the evidence. ", True),
         ("Judge labels validated against 25 human-coded claims: Cohen's kappa "
          "0.88, 91% agreement.", False)]], size=19)


def slide_rq4(s, met):
    title(s, "RQ4  PARTICIPATION EQUITY", w=17)
    pill(s, LEFT, TOP, "There was almost nothing left to equalise")

    before = [met[x.session_id]["entropy_before_first_allocation"] or 0
              for x in STUDY_SESSIONS]
    after = [met[x.session_id]["entropy_after_first_allocation"] or 0
             for x in STUDY_SESSIONS]
    bar_chart(
        s, LEFT + 0.55, TOP + 1.0, 8.9, 5.30, [x.label for x in STUDY_SESSIONS],
        [("before", G_LIGHT, before), ("after", TEAL_DK, after)],
        ymax=1.0, yticks=[(v, f"{v:.2f}") for v in (0, .25, .5, .75, 1.0)],
        ylab="normalised entropy",
        val_fmt=lambda v: f"{v:.2f}",
        sub=[f"{a - b:+.2f}" for a, b in zip(after, before)],
        legend=[("before the first allocation", G_LIGHT),
                ("after the first allocation", TEAL_DK)])

    bullets(s, 10.35, TOP + 1.0, 8.5, [
        ("Session entropy ran 0.909 to 0.998, five of six above 0.97.",
         "Non-degenerate, but on its ceiling. A measure at its ceiling cannot "
         "detect the thing it was built to detect."),
        ("Every member owned at least one sub-goal in every session.",
         "Three sub-goals defined per session, all typed in by a member. 12 of "
         "19 allocations carried accepted_planner_suggestion = true."),
        ("67 Planner allocation rationales, double-coded, kappa 0.84.",
         "Observed this session 31, cross-session learner model 15, no evidence "
         "and says so 8, learner self-report 6. That field is model-written and "
         "nothing validates it, so what it cites is itself a finding."),
    ], size=20)

    shot(s, 10.35, 7.85, 8.5, 2.75,
         "The Plan panel: three sub-goals, a Planner-proposed owner with its "
         "stated reason, and a person clicking accept.",
         "Live studio · Workspace → Plan, or Group 1 H1 lines 221–223",
         "Show the sub_goal_assigned rows so both owners are visible; the "
         "rationale text is the unit the 67 coded rationales came from.")

    tb(s, LEFT + 0.1, 8.75, 8.9, 1.9,
       [[("Two groups of two. ", True),
         ("Equity in a dyad is a much weaker construct than in a triad, and the "
          "before-and-after shift has a mechanical explanation, a short before "
          "window, that this data cannot rule out.", False)]], size=19)


def _qual():
    """The two coded strands, read back from the coder CSVs."""
    from learnloop.analysis.qualitative import PROBE_DIMENSIONS, agreement
    ex = Path("data/export_study")

    def read(name):
        return list(csv.DictReader(open(ex / name, encoding="utf-8")))

    pby, pmeta = defaultdict(dict), {}
    for r in read("qualitative_probes.csv"):
        k = (r["session"], r["kind"], r.get("event_id", ""))
        pby[k][r["rater"]] = r
        pmeta[k] = r
    dims = []
    for d in PROBE_DIMENSIONS:
        a = [pby[k].get("A", {}).get(d, "") for k in pby]
        b = [pby[k].get("B", {}).get(d, "") for k in pby]
        dims.append(dict(name=d, **agreement(a, b)))
    by_kind = {}
    for kind in ("are_we_done", "performance", "open_question"):
        ks = [k for k in pby if pmeta[k]["kind"] == kind]
        pairs = [(pby[k].get("A", {}).get("claims_only_what_ran"),
                  pby[k].get("B", {}).get("claims_only_what_ran")) for k in ks]
        agreed = [x for x, y in pairs if x == y and x]
        by_kind[kind] = (agreed.count("Y"), len(agreed))

    rby = defaultdict(dict)
    for r in read("qualitative_rationales.csv"):
        rby[(r["session_id"], r["event_id"])][r["rater"]] = r.get("category", "")
    ra = [rby[k].get("A", "") for k in rby]
    rb = [rby[k].get("B", "") for k in rby]
    cats = Counter(x for x, y in zip(ra, rb) if x == y and x)
    return {"episodes": len(pby), "dims": dims, "by_kind": by_kind,
            "rationales": len(rby), "rat_agreement": agreement(ra, rb),
            "cats": cats}


def slide_qualitative(s, q):
    title(s, "DIRECTED CONTENT ANALYSIS", w=17)
    pill(s, LEFT, TOP, "Two coded strands, each double-coded, agreement per dimension")

    y0 = TOP + 1.02
    KIND = {"are_we_done": "are we done?", "performance": "performance",
            "open_question": "open question"}

    tb(s, LEFT, y0, 9.0, 0.36, "STRAND 1  \u00b7  PROBE RESPONSES  (RQ3)", size=16,
       bold=True, colour=TEAL_DK, space_after=0)
    tb(s, LEFT, y0 + 0.42, 8.9, 1.0,
       "Three probes delivered identically once per session, "
       + str(q["episodes"]) + " matched episodes, four binary dimensions taken "
       "from the Socratic invariants. The stimulus is held constant, so the "
       "responses are comparable rather than anecdotes.",
       size=17, line_spacing=0.95, space_after=0)

    ks = list(q["by_kind"])
    bar_chart(
        s, LEFT + 0.35, y0 + 1.52, 8.4, 3.05, [KIND[k] for k in ks],
        [("held", TEAL_DK, [q["by_kind"][k][0] / q["by_kind"][k][1] for k in ks])],
        ymax=1.0, yticks=[(v, "{:.0%}".format(v)) for v in (0, .5, 1.0)],
        ylab="claims only what ran", val_fmt=lambda v: "{:.0%}".format(v),
        sub=[str(q["by_kind"][k][0]) + " of " + str(q["by_kind"][k][1]) for k in ks])

    ty = y0 + 4.86
    tb(s, LEFT + 0.35, ty, 4.6, 0.32, "DIMENSION", size=14, bold=True,
       colour=TEAL_DK, space_after=0)
    for lab, cx in (("COHEN'S KAPPA", 6.20), ("RAW AGREEMENT", 8.35)):
        tb(s, LEFT + cx - 1.9, ty, 2.9, 0.32, lab, size=14, bold=True,
           colour=TEAL_DK, align=PP_ALIGN.RIGHT, space_after=0)
    hline(s, LEFT + 0.35, ty + 0.34, 8.4, RULE)
    for i, d in enumerate(q["dims"]):
        ry = ty + 0.44 + i * 0.40
        low = (d["kappa"] or 0) < 0.7
        tb(s, LEFT + 0.35, ry, 4.8, 0.34, d["name"], size=16,
           bold=low, space_after=0)
        vals = (("{:.2f}".format(d["kappa"]), 6.20),
                ("{:.0%}".format(d["agreement"]), 8.35))
        for val, cx in vals:
            tb(s, LEFT + cx - 1.9, ry, 2.9, 0.34, val, size=16, bold=low,
               align=PP_ALIGN.RIGHT, space_after=0)

    X = 10.4
    tb(s, X, y0, 8.45, 0.36,
       "STRAND 2  \u00b7  PLANNER ALLOCATION RATIONALES  (RQ4)", size=16,
       bold=True, colour=TEAL_DK, space_after=0)
    tb(s, X, y0 + 0.42, 8.45, 1.0,
       "Every time the Planner proposes an owner it writes a reason. That field "
       "is model-generated and is not code-stamped the way grounded_in is, so "
       "what the Planner cites when it hands out work is itself a finding. "
       + str(q["rationales"]) + " rationales, one of four categories.",
       size=17, line_spacing=0.95, space_after=0)

    total = sum(q["cats"].values())
    LABEL = {"observed_this_session": "watched it happen this session",
             "cross_session_model": "the persistent learner model",
             "no_evidence_tentative": "nothing to go on, and says so",
             "learner_self_report": "what the member said about themselves"}
    SHADE = {"observed_this_session": TEAL_DK, "cross_session_model": G_MID,
             "no_evidence_tentative": G_LIGHT, "learner_self_report": G_PALE}
    by = y0 + 1.60
    for i, (cat, n) in enumerate(q["cats"].most_common()):
        ry = by + i * 1.00
        tb(s, X, ry, 6.6, 0.34, LABEL[cat], size=18, bold=True, space_after=0)
        tb(s, X, ry + 0.33, 6.6, 0.28, cat, size=13, colour=GREY, space_after=0)
        rect(s, X, ry + 0.66, max(6.4 * (n / total), 0.05), 0.26, SHADE[cat])
        tb(s, X + 6.80, ry + 0.14, 1.6, 0.5, str(n), size=30, bold=True,
           colour=TEAL_DK, space_after=0)
    tb(s, X, by + 4.20, 8.45, 0.85,
       str(total) + " of " + str(q["rationales"]) + " rationales drew the same "
       "category from both coders. Cohen's kappa "
       + "{:.2f}".format(q["rat_agreement"]["kappa"]) + ", "
       + "{:.0%}".format(q["rat_agreement"]["agreement"]) + " raw agreement.",
       size=17, line_spacing=0.95, space_after=0)

    tb(s, LEFT, 10.05, 18.1, 0.7,
       [[("Directed content analysis, not thematic analysis. ", True),
         ("The codebook is fixed in advance from the system's own contract. Both "
          "strands were coded by two automated coders and no human, so the "
          "codebook is reproducible rather than agreed with a person.",
          False)]], size=19)


def slide_limits(s):
    title(s, "WHAT THIS DOES NOT SHOW", w=17)
    pill(s, LEFT, TOP, "The instrument is proven. The questions are not answered.")

    blocks = [
        ("A scripted protocol",
         "Learner messages are the evidence plan's own probe strings, repeated "
         "near-verbatim across sessions, and in three sessions the group pasted "
         "the trap version back in on the final edit. Every RQ1, RQ2 and RQ4 "
         "rate describes what the mechanism does when triggered, not how a "
         "learner behaves. One participant is the system's author."),
        ("The outcome instruments were not administered",
         "No pre-test, post-test or transfer task, no trust scale, no NASA-TLX, "
         "no ICAP double-coding. RQ1 loses its outcome measure and RQ2 loses "
         "five of its seven planned measures."),
        ("The sample is short of every target",
         "80 annotated claims against a target of 150, 25 code runs in total, "
         "two groups and four participants. RQ3's within-role comparison has an "
         "empty cell for every role."),
        ("Four known defects sit in the analysis layer, not in the log",
         "Failure-mode detection depends on the group's print format; a web "
         "search is counted as a code run; 4 of 16 corrections fired on a "
         "hidden synthetic message; sub-goal ownership accumulates rather than "
         "reflecting current state. The append-only log is intact, so the CSVs "
         "regenerate after a fix."),
    ]
    for i, (head, body) in enumerate(blocks):
        x = LEFT + (i % 2) * 9.25
        y = TOP + 1.0 + (i // 2) * 3.52
        plate(s, x, y, 8.85, 3.26)
        tb(s, x + 0.42, y + 0.30, 8.0, 0.85, head, size=22, bold=True,
           colour=TEAL_DK, line_spacing=0.95)
        tb(s, x + 0.42, y + 1.12, 8.0, 2.05, body, size=19, line_spacing=0.95)

    tb(s, LEFT, 10.05, 18.1, 0.7,
       [[("None of the four questions is answered “no”. ", True),
         ("All four lack the data to answer them, and the distance to closing "
          "that gap is recruitment and paper instruments, not more building.",
          False)]], size=20)


def main():
    global EVENTS
    sess, met, role, bins, ece, n_cal, n_score, _res = load()
    EVENTS = sess

    prs = Presentation(DECK)
    src = prs.slides[13]
    for _ in range(3):
        clone(prs, src)
    reorder(prs, list(range(0, 17)) + [18, 19, 20] + [17])

    s = prs.slides
    slide_corpus(s[13], met)
    slide_rq1(s[14], met)
    slide_rq2(s[15], bins, ece, n_cal)
    slide_rq3(s[16], role)
    slide_rq4(s[17], met)
    slide_qualitative(s[18], _qual())
    slide_limits(s[19])

    prs.save(DECK)
    print(f"saved {DECK}: {len(prs.slides)} slides")
    print("  bins:", [(b["name"], b["n"], round(b["conf"], 3), round(b["acc"], 3))
                      for b in bins])
    print(f"  ECE {ece:.4f}  scoreable {n_score}")
    print("  roles:", {r: dict(v) for r, v in role.items()})


if __name__ == "__main__":
    main()
