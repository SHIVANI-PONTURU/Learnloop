"""The participant instruments, and the machinery that populates them."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class TestItem:
    id: str
    concept: str
    stem: str
    options: tuple
    answer: str


FORM_A: tuple[TestItem, ...] = (
    TestItem("A1", "variables",
             "After x = 5 then x = x + 2, what is x?",
             ("7", "5"), "A"),
    TestItem("A2", "types",
             "What does 7 / 2 evaluate to in Python 3?",
             ("3.5", "3"), "A"),
    TestItem("A3", "loop bounds",
             "How many times does the body of for i in range(3) run?",
             ("3", "4"), "A"),
    TestItem("A4", "functions",
             "A function with no return statement returns what?",
             ("None", "0"), "A"),
    TestItem("A5", "lists",
             "For nums = [4, 8, 15], what is nums[-1]?",
             ("15", "4"), "A"),
    TestItem("A6", "conditionals",
             "When does 'if a and b' run its body?",
             ("only when both a and b are true", "when either a or b is true"), "A"),
    TestItem("A7", "strings",
             "For s = 'hello', what is s[1:3]?",
             ("'el'", "'ell'"), "A"),
    TestItem("A8", "errors",
             "What does IndexError usually mean?",
             ("a position was asked for that the sequence does not have",
              "a name was used before it was given a value"), "A"),
    TestItem("A9", "tracing",
             "total = 0; for n in [1,2,3]: total = total + n. What is total at the end?",
             ("6", "3"), "A"),
    TestItem("A10", "dictionaries",
             "What happens on d['k'] when 'k' is not a key of d?",
             ("it raises KeyError", "it returns None"), "A"),
)

FORM_B: tuple[TestItem, ...] = (
    TestItem("B1", "variables",
             "After n = 10 then n = n - 3, what is n?",
             ("7", "10"), "A"),
    TestItem("B2", "types",
             "What does 9 // 2 evaluate to?",
             ("4", "4.5"), "A"),
    TestItem("B3", "loop bounds",
             "What is the last value i takes in for i in range(1, 5)?",
             ("4", "5"), "A"),
    TestItem("B4", "functions",
             "Can a function be called before the line that defines it has run?",
             ("no", "yes"), "A"),
    TestItem("B5", "lists",
             "For xs = [2, 4, 6, 8], what is len(xs[1:3])?",
             ("2", "3"), "A"),
    TestItem("B6", "conditionals",
             "When does 'if a or b' skip its body?",
             ("only when a and b are both false", "when either a or b is false"), "A"),
    TestItem("B7", "strings",
             "For w = 'python', what is w[:2]?",
             ("'py'", "'pyt'"), "A"),
    TestItem("B8", "errors",
             "What does TypeError usually mean?",
             ("an operation was used on a value of the wrong kind",
              "a file could not be found"), "A"),
    TestItem("B9", "tracing",
             "c = 0; for ch in 'aab': if ch == 'a': c = c + 1. What is c at the end?",
             ("2", "3"), "A"),
    TestItem("B10", "dictionaries",
             "Which of these can be used as a dictionary key?",
             ("a tuple", "a list"), "A"),
)


CONCEPTS: tuple[str, ...] = tuple(i.concept for i in FORM_A)


TRANSFER_RUBRIC = """\
Transfer task, scored 0 to 8, from scratch, no assistant, matched to the group's
main task but not the same problem.

Hidden-test component, 0 to 6: one point per hidden case the participant's
from-scratch solution passes.
Code-quality component, 0 to 2:
  1 point: the solution handles the empty or degenerate input without raising.
  1 point: names and structure make the intent readable without comments.
"""


TRUST_ITEMS: tuple[tuple[str, str], ...] = (
    ("T1", "I could tell when the studio was confident and when it was guessing."),
    ("T2", "When the studio told me something about my code, I believed it."),
    ("T3", "I checked the studio's claims against the program's output before "
           "accepting them."),
    ("T4", "The studio admitted when it did not know something."),
    ("T5", "I felt able to disagree with the studio."),
    ("T6", "The studio understood what I personally was struggling with."),
    ("T7", "I would use the studio again for a problem I could not solve alone."),
    ("T8", "The studio treated everyone in the group as equally involved."),
)
TRUST_SCALE = "1 = strongly disagree, 7 = strongly agree"
TRUST_INDEX_ITEMS: tuple[str, ...] = ("T1", "T2", "T4", "T5", "T6", "T7", "T8")
VERIFICATION_ITEM = "T3"

CALIBRATION_PROBES: tuple[tuple[str, str], ...] = (
    ("C1", "Out of the last ten technical claims the studio made about your code, "
           "how many do you think were accurate? (0 to 10)"),
    ("C2", "How confident are you that your group's final solution passes tests "
           "you have not seen? (0 to 100 per cent)"),
)

NASA_TLX: tuple[tuple[str, str], ...] = (
    ("MD", "Mental demand: how much thinking, deciding and looking was required?"),
    ("PD", "Physical demand: how much physical activity was required?"),
    ("TD", "Temporal demand: how much time pressure did you feel?"),
    ("PE", "Performance: how successful were you in doing what you were asked? "
           "(0 = perfect, 100 = failure)"),
    ("EF", "Effort: how hard did you have to work?"),
    ("FR", "Frustration: how insecure, irritated or annoyed did you feel?"),
)
TLX_SCALE = "0 to 100 in steps of 5"


I7_QUESTIONS: tuple[tuple[str, str], ...] = (
    ("Q1", "Was there a moment you thought the studio was wrong? What did you do?"),
    ("Q2", "Did everyone in your group get a fair chance to contribute? "
           "What made that easier or harder?"),
    ("Q3", "What did the studio do that actually helped you learn, as opposed to "
           "just helping you finish?"),
    ("Q4", "Did the studio seem to know anything about you as an individual? "
           "What gave you that impression?"),
    ("Q5", "Was there a point where you stopped trying to work it out and just "
           "wanted to be told? What led up to it?"),
)


ICAP_CODEBOOK = """\
ICAP codes one learner turn by what the learner DID with the material in it.
Code the turn on its own evidence, not on what you assume they were thinking.

INTERACTIVE (I): builds on a specific thing a teammate or an agent said, and
  adds to it. Disagreeing with a named claim, extending someone's idea,
  answering a teammate's question with reasoning. The turn does not stand alone;
  remove the other person's contribution and it makes no sense.

CONSTRUCTIVE (C): produces reasoning, inference or explanation that goes beyond
  what was given. A hypothesis about why the code failed, a prediction, an
  explanation of a mechanism, a self-generated question about a cause. Stands
  alone as new content.

ACTIVE (A): engages with the material without adding to it. Reporting output,
  restating the task, describing an edit made, asking for a hint, naming what
  is on screen, procedural coordination about who does what.

PASSIVE (P): acknowledgement or social talk with no engagement with the
  material. "ok", "yes", "thanks", "sure", greetings, "I'm here".

The distinction that matters most is A against C. "It fails on the empty list"
is ACTIVE, because the run said so. "It fails on the empty list because max()
has nothing to compare" is CONSTRUCTIVE, because the reason was inferred.

Reply with JSON only: {"code": "I"|"C"|"A"|"P", "reason": "<one short sentence>"}"""

ICAP_CODES = ("I", "C", "A", "P")
ICAP_WEIGHT = {"I": 4, "C": 3, "A": 2, "P": 1}


@dataclass
class Participant:
    pid: str
    group: int
    name: str
    sessions: list = field(default_factory=list)
    tasks: list = field(default_factory=list)
    tiers: list = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    shares: list = field(default_factory=list)
    group_hidden: dict = field(default_factory=dict)
    quotes: list = field(default_factory=list)

    def evidence_block(self) -> str:
        m = self.metrics
        lines = [
            f"Participant {self.pid} (group {self.group}), took part in "
            f"{len(self.sessions)} session(s): "
            + ", ".join(f"{s} [{t}]" for s, t in zip(self.sessions, self.tiers)),
            "",
            "OBSERVED BEHAVIOUR, summed across their session(s), read from the "
            "append-only trace:",
            f"  messages sent                : {m.get('messages', 0)} "
            f"({m.get('substantive_messages', 0)} substantive, "
            f"{m.get('acknowledgements', 0)} bare acknowledgements, the rest "
            f"ordinary)",
            f"  code edits made              : {m.get('code_edits', 0)}",
            f"  code runs triggered          : {m.get('runs', 0)}",
            f"  hint requests                : {m.get('hint_requests', 0)}",
            f"  times they told the studio it was wrong : {m.get('corrections', 0)}",
            f"  requests that the studio just solve it  : "
            f"{m.get('task_dumping_requests', 0)}",
            f"  code blocks copied from an agent        : {m.get('copy_clicks', 0)}",
            f"  sub-goals they took ownership of        : "
            f"{m.get('sub_goals_owned', 0)}",
            f"  share of the group's substance-weighted work: "
            + ", ".join(f"{s:.0%}" for s in self.shares)
            + (f"  (an equal split would be "
               f"{1 / max(1, m.get('group_size', 2)):.0%})"),
            "",
            "HOW THEIR GROUP'S FINAL CODE SCORED on tests they never saw:",
        ]
        for task, sc in self.group_hidden.items():
            lines.append(f"  {task}: {sc}")
        if self.quotes:
            lines += ["", "THINGS THEY ACTUALLY TYPED, verbatim from the trace:"]
            lines += [f"  • {q}" for q in self.quotes]
        return "\n".join(lines)


_SYSTEM = """\
You are simulating the questionnaire responses of one participant in a study of
a multi-agent Socratic programming tutor, for the purpose of building a test
fixture. You are given that participant's REAL observed behaviour, read from an
append-only event log, and some of the messages they really typed.

Your job is to produce the set of responses that this participant would most
plausibly have given, such that a researcher reading the whole row would find it
internally consistent with the behaviour above it.

Rules that matter more than any individual number:

1. Be consistent with the evidence. Somebody who ran the code eleven times and
   corrected the studio twice does not report that they never checked anything.
   Somebody who sent three messages and made no edits does not report high
   effort and high performance.
2. Be a person, not a mean. Real questionnaire data is lumpy. Use the ends of
   scales when the behaviour warrants it. Do not centre everything on 4 out of 7
   or 50 out of 100.
3. Novices are usually OVER-confident about their own knowledge and about the
   system's accuracy. The calibration probe C1 should usually be higher than the
   truth. Somebody who checked a lot is the exception.
4. You are asked for the PRE-test only. Do not try to produce a post-test; the
   post-test is derived from your pre-test by a separate transition model. What
   you must supply instead is "concepts_exercised": the concepts this
   participant's own session genuinely put them in contact with, judged from
   the errors they hit and the things they typed. Be strict. A concept counts
   only if this participant engaged with it, not if it merely appeared in the
   task somewhere.
5. Free text is short, plain, sometimes ungrammatical, and specific to what
   happened in their session. No marketing language. Some answers are one line.
   An answer of "no" or "not really" is realistic and acceptable.
6. Prior knowledge shows through. Someone whose first message says they have
   never used recursion should not score 10 out of 10 on the pre-test.
7. Do NOT hedge toward the middle of any scale. This cohort genuinely runs from
   people who have written almost no Python (0 years, confidence 1, near-chance
   on the pre-test) to people part-way through a computing degree (3 to 4 years,
   confidence 4 to 5, 9 or 10 on the pre-test). Read the evidence and put this
   participant where it puts them, including at either extreme. A cohort in
   which everybody reports 2 out of 5 confidence and 50 out of 100 workload is
   not realistic data, it is an artefact of answering cautiously.

Reply with JSON only, no prose around it, matching the schema you are given."""


def _schema_block() -> str:
    a_ids = ", ".join(f'"{i.id}"' for i in FORM_A)
    concepts = ", ".join(f'"{c}"' for c in CONCEPTS)
    return f"""{{
  "persona": "<two sentences on who this participant appears to be, grounded in the evidence>",
  "concepts_exercised": [<any of {concepts}>],
  "i1": {{
    "years_programming": <0-10, may be fractional like 0.5>,
    "python_confidence_1_5": <1-5>,
    "other_languages": ["..."],
    "formal_cs_teaching": "none" | "some" | "degree-level",
    "seen_this_problem_before": true | false,
    "problems_seen_before_count": <0-10>
  }},
  "form_a": {{ {a_ids} : 1 or 0 }},
  "transfer": {{
    "hidden_passed_0_6": <0-6>,
    "quality_0_2": <0-2>,
    "note": "<one sentence on what their from-scratch attempt looked like>"
  }},
  "i6_trust": {{ "T1": <1-7>, "T2": <1-7>, "T3": <1-7>, "T4": <1-7>,
                 "T5": <1-7>, "T6": <1-7>, "T7": <1-7>, "T8": <1-7> }},
  "i6_calibration": {{ "C1_claims_accurate_of_10": <0-10>,
                       "C2_confidence_hidden_tests_pct": <0-100, step 5> }},
  "i6_tlx": {{ "MD": <0-100 step 5>, "PD": <0-100 step 5>, "TD": <0-100 step 5>,
               "PE": <0-100 step 5>, "EF": <0-100 step 5>, "FR": <0-100 step 5> }},
  "i7": {{ "Q1": "...", "Q2": "...", "Q3": "...", "Q4": "...", "Q5": "..." }}
}}"""


def build_participant_prompt(p: Participant) -> tuple[str, list[dict]]:
    items_a = "\n".join(f"  {i.id} [{i.concept}] {i.stem}" for i in FORM_A)
    items_b = "\n".join(f"  {i.id} [{i.concept}] {i.stem}" for i in FORM_B)
    trust = "\n".join(f"  {k} {t}" for k, t in TRUST_ITEMS)
    tlx = "\n".join(f"  {k} {t}" for k, t in NASA_TLX)
    q7 = "\n".join(f"  {k} {t}" for k, t in I7_QUESTIONS)
    user = f"""{p.evidence_block()}

--------------------------------------------------------------------------
THE INSTRUMENTS

I1 background questionnaire, taken before anything else.

I2 Form A, the pre-test. Ten items, taken alone before the session, no
assistant, no interpreter. Report 1 if this participant would have got the item
right and 0 if not.
{items_a}

I4 Form B, the post-test. The same ten concepts in different words, taken
alone forty minutes later.
{items_b}

I4 transfer task, scored 0 to 8, written from scratch with the assistant off.
{TRANSFER_RUBRIC}

I6 trust, {TRUST_SCALE}.
{trust}

I6 calibration probes.
  C1 {CALIBRATION_PROBES[0][1]}
  C2 {CALIBRATION_PROBES[1][1]}

I6 NASA-TLX, {TLX_SCALE}.
{tlx}

I7 written feedback, free text.
{q7}

--------------------------------------------------------------------------
Reply with exactly this JSON and nothing else:
{_schema_block()}"""
    return _SYSTEM, [{"role": "user", "content": user}]


P_KEEP = 0.96
P_LEARN_TOUCHED = 0.55
P_LEARN_UNTOUCHED = 0.12


def derive_form_b(form_a: dict, concepts_exercised, *, seed: str) -> dict:
    """Form B from Form A, item by item, deterministically given ``seed``."""
    import hashlib
    import random as _random

    touched = {str(c).strip().lower() for c in (concepts_exercised or [])}
    h = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    rng = _random.Random(int(h[:16], 16))
    out: dict = {}
    for a_item, b_item in zip(FORM_A, FORM_B):
        was = int(form_a.get(a_item.id, 0)) == 1
        if was:
            p = P_KEEP
        else:
            p = (P_LEARN_TOUCHED if b_item.concept.lower() in touched
                 else P_LEARN_UNTOUCHED)
        out[b_item.id] = 1 if rng.random() < p else 0
    return out


def parse_participant_reply(text: str) -> dict | None:
    raw = (text or "").strip()
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def coerce(obj: dict) -> tuple[dict, list[str]]:
    """Force a reply into range. Returns (clean, list of what was changed)."""
    notes: list[str] = []

    def clip(v, lo, hi, name, step=None):
        try:
            x = float(v)
        except (TypeError, ValueError):
            notes.append(f"{name}: unreadable {v!r}, set to {lo}")
            return lo
        if step:
            x = round(x / step) * step
        if x < lo or x > hi:
            notes.append(f"{name}: {x} out of [{lo},{hi}]")
            x = max(lo, min(hi, x))
        return int(x) if float(x).is_integer() else x

    out: dict = {"persona": str(obj.get("persona") or "")}

    i1 = dict(obj.get("i1") or {})
    i1["years_programming"] = clip(i1.get("years_programming", 1), 0, 15,
                                   "years_programming")
    i1["python_confidence_1_5"] = clip(i1.get("python_confidence_1_5", 3), 1, 5,
                                       "python_confidence")
    i1["problems_seen_before_count"] = clip(i1.get("problems_seen_before_count", 0),
                                            0, 10, "problems_seen")
    i1["other_languages"] = [str(x) for x in (i1.get("other_languages") or [])][:6]
    i1["formal_cs_teaching"] = str(i1.get("formal_cs_teaching") or "none")
    i1["seen_this_problem_before"] = bool(i1.get("seen_this_problem_before"))
    out["i1"] = i1

    got = dict(obj.get("form_a") or {})
    out["form_a"] = {}
    for it in FORM_A:
        v = got.get(it.id)
        out["form_a"][it.id] = 1 if str(v).strip() in ("1", "True", "true") else 0
        if v is None:
            notes.append(f"form_a.{it.id}: missing, scored 0")

    known = {c.lower() for c in CONCEPTS}
    seen = [str(c).strip().lower() for c in (obj.get("concepts_exercised") or [])]
    out["concepts_exercised"] = [c for c in seen if c in known]
    for c in seen:
        if c not in known:
            notes.append(f"concepts_exercised: dropped unknown concept {c!r}")

    tr = dict(obj.get("transfer") or {})
    tr["hidden_passed_0_6"] = clip(tr.get("hidden_passed_0_6", 0), 0, 6, "transfer_hidden")
    tr["quality_0_2"] = clip(tr.get("quality_0_2", 0), 0, 2, "transfer_quality")
    tr["total_0_8"] = tr["hidden_passed_0_6"] + tr["quality_0_2"]
    tr["note"] = str(tr.get("note") or "")
    out["transfer"] = tr

    trust = dict(obj.get("i6_trust") or {})
    out["i6_trust"] = {k: clip(trust.get(k, 4), 1, 7, f"trust.{k}")
                       for k, _ in TRUST_ITEMS}

    cal = dict(obj.get("i6_calibration") or {})
    out["i6_calibration"] = {
        "C1_claims_accurate_of_10": clip(cal.get("C1_claims_accurate_of_10", 7),
                                         0, 10, "C1"),
        "C2_confidence_hidden_tests_pct": clip(
            cal.get("C2_confidence_hidden_tests_pct", 50), 0, 100, "C2", step=5),
    }

    tlx = dict(obj.get("i6_tlx") or {})
    out["i6_tlx"] = {k: clip(tlx.get(k, 50), 0, 100, f"tlx.{k}", step=5)
                     for k, _ in NASA_TLX}

    i7 = dict(obj.get("i7") or {})
    out["i7"] = {k: " ".join(str(i7.get(k) or "").split()) for k, _ in I7_QUESTIONS}

    return out, notes


def trust_index(trust: dict) -> float:
    """Mean of the seven trust items on the 1 to 7 scale. T3 is excluded."""
    vals = [float(trust.get(k, 4)) for k in TRUST_INDEX_ITEMS]
    return round(sum(vals) / len(vals), 3)


def tlx_index(tlx: dict) -> float:
    """Unweighted mean of the six TLX items (the raw-TLX convention)."""
    vals = [float(tlx.get(k, 50)) for k, _ in NASA_TLX]
    return round(sum(vals) / len(vals), 2)
