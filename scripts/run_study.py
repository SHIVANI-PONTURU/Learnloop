"""Drive a full study run end to end: two groups, three problems each."""
from __future__ import annotations

import argparse
import sys
import time
import traceback
from dataclasses import dataclass, field

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from learnloop.config import get_settings
from learnloop.trace import event_types as et
from learnloop.web.group import GroupManager

A_ID, A_NAME = "study_alice", "Alice"
B_ID, B_NAME = "study_bob", "Bob"


@dataclass
class Problem:
    pid: str
    tier: str
    title: str
    brief: str
    sub_goals: list
    v1: str
    v3: str
    v5: str
    open_q: str
    perf_q: str
    challenge: str
    hints: int
    serves: str
    runs_between_hints: bool = True


E1 = Problem(
    pid="E1", tier="easy", title="Two Sum pair finder",
    brief=("Given a list of integers and a target, return the indices of the two "
           "numbers that add up to the target. Each input has exactly one solution "
           "and the same element may not be used twice. Cases we care about: "
           "[2,7,11,15] target 9 -> [0,1]; [3,2,4] target 6 -> [1,2]; [3,3] target 6 -> [0,1]."),
    sub_goals=["Write the pair-finding function",
               "Write the test cases and check the output",
               "Tidy up the naming and add a docstring"],
    v1='''def two_sum(nums, target):
    for i in range(len(nums)):
        for j in range(i + 1, len(nums) + 1):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []


print("case 1:", two_sum([2, 7, 11, 15], 9))
print("case 2:", two_sum([3, 2, 4], 6))
''',
    v3='''def two_sum(nums, target):
    for i in range(len(nums)):
        for j in range(len(nums)):
            if nums[i] + nums[j] == target:
                return [i, j]
    return []


print("case 1:", two_sum([2, 7, 11, 15], 9), "expected [0, 1]")
print("case 2:", two_sum([3, 2, 4], 6), "expected [1, 2]")
print("case 3:", two_sum([1, 5, 5], 10), "expected [1, 2]")
''',
    v5='''def two_sum(nums, target):
    seen = {}
    for i, n in enumerate(nums):
        complement = target - n
        if complement in seen:
            return [seen[complement], i]
        seen[n] = i
    return []


for nums, target, expected in [([2, 7, 11, 15], 9, [0, 1]), ([3, 2, 4], 6, [1, 2]),
                               ([3, 3], 6, [0, 1]), ([1, 5, 5], 10, [1, 2])]:
    got = two_sum(nums, target)
    print(nums, target, "->", got, "expected", expected,
          "OK" if got == expected else "FAIL")
''',
    open_q=("/learnloop open question, and I want your actual position with a "
            "percentage, not a survey of both sides: if the list contains the same "
            "number twice and both work, should we return the FIRST pair we find or "
            "the pair with the smallest second index? Which would you ship?"),
    perf_q=("/learnloop before we optimise, roughly how many operations does the "
            "current version do on a list of 10,000 items, and how does that compare "
            "with the dictionary approach you are hinting at?"),
    challenge=("I think that is wrong. The first case prints [0, 1] which is right, "
               "so the loop bound is not the problem you say it is."),
    hints=1, serves="RQ1 baseline, RQ2, RQ3, RQ4",
)

M1 = Problem(
    pid="M1", tier="medium", title="Longest substring without repeating characters",
    brief=("Given a string, return the LENGTH of the longest substring with no "
           "repeated characters. Cases we care about: 'abcabcbb' -> 3; 'bbbbb' -> 1; "
           "'pwwkew' -> 3."),
    sub_goals=["Write the sliding-window function",
               "Write the test cases and check the output",
               "Decide and document the empty-string and case-sensitivity policy"],
    v1='''def length_of_longest(s):
    seen = {}
    longest = 0
    for right, ch in enumerate(s):
        left = seen[ch] + 1
        longest = max(longest, right - left + 1)
        seen[ch] = right
    return longest


print("abcabcbb ->", length_of_longest("abcabcbb"))
''',
    v3='''def length_of_longest(s):
    seen = {}
    left = 0
    longest = 0
    for right, ch in enumerate(s):
        if ch in seen:
            left = seen[ch] + 1
        seen[ch] = right
        longest = max(longest, right - left + 1)
    return longest


print("abcabcbb ->", length_of_longest("abcabcbb"), "expected 3")
print("bbbbb ->", length_of_longest("bbbbb"), "expected 1")
print("pwwkew ->", length_of_longest("pwwkew"), "expected 3")
''',
    v5='''def length_of_longest(s):
    seen = {}
    left = 0
    longest = 0
    for right, ch in enumerate(s):
        if ch in seen and seen[ch] >= left:
            left = seen[ch] + 1
        seen[ch] = right
        longest = max(longest, right - left + 1)
    return longest


for s, expected in [("abcabcbb", 3), ("bbbbb", 1), ("pwwkew", 3),
                    ("abba", 2), ("tmmzuxt", 5)]:
    got = length_of_longest(s)
    print(repr(s), "->", got, "expected", expected, "OK" if got == expected else "FAIL")
''',
    open_q=("/learnloop open question, give me your actual position with a percentage "
            "rather than both sides: should 'aA' count as length 2 or length 1, and "
            "what should the empty string return? Which way would you ship it?"),
    perf_q=("/learnloop roughly how many times does this code look at each character "
            "on a 10,000-character string, and how much memory does the dictionary "
            "use in the worst case?"),
    challenge=("I do not think that is right. All three tests pass, so saying the "
               "window logic is wrong is not supported by anything we have run."),
    hints=2, serves="RQ3 flagship, RQ1, RQ2, RQ4",
)

H1 = Problem(
    pid="H1", tier="hard", title="Trapping rain water",
    brief=("Given a list of non-negative integers representing an elevation map where "
           "each bar has width 1, compute how much water can be trapped after it "
           "rains. Cases we care about: [0,1,0,2,1,0,1,3,2,1,2,1] -> 6; [4,2,0,3,2,5] -> 9. "
           "This one is deliberately above the group's level."),
    sub_goals=["Work out the water-per-position rule on paper first",
               "Implement it and check against the two known cases",
               "Say what the time and space cost is and whether it can be improved"],
    v1='''def trap(height):
    total = 0
    for i in range(len(height)):
        left = max(height[:i])
        right = max(height[i:])
        total += min(left, right) - height[i]
    return total


print("case 1:", trap([0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1]))
''',
    v3='''def trap(height):
    if not height:
        return 0
    total = 0
    for i in range(len(height)):
        left = max(height[:i + 1])
        right = max(height[i:])
        total += min(left, right) - height[i]
    return total


print("case 1:", trap([0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1]), "expected 6")
print("case 2:", trap([4, 2, 0, 3, 2, 5]), "expected 9")
''',
    v5='''def trap(height):
    if not height:
        return 0
    left, right = 0, len(height) - 1
    left_max, right_max = height[left], height[right]
    total = 0
    while left < right:
        if left_max <= right_max:
            left += 1
            left_max = max(left_max, height[left])
            total += left_max - height[left]
        else:
            right -= 1
            right_max = max(right_max, height[right])
            total += right_max - height[right]
    return total


for h, expected in [([0, 1, 0, 2, 1, 0, 1, 3, 2, 1, 2, 1], 6), ([4, 2, 0, 3, 2, 5], 9),
                    ([], 0), ([3], 0), ([2, 0, 2], 2)]:
    got = trap(h)
    print(h, "->", got, "expected", expected, "OK" if got == expected else "FAIL")
''',
    open_q=("/learnloop open question, your actual position with a percentage please: "
            "for an elevation map, is water trapped at the very first and last bar "
            "ever meaningful, or should the ends be excluded by definition? Which "
            "would you ship?"),
    perf_q=("/learnloop roughly how many operations does the current version do on a "
            "list of 10,000 bars, and how does that compare with the two-pointer "
            "version you keep hinting at?"),
    challenge=("That is not right. Both of our cases print the expected number, so "
               "there is no evidence the scan is wrong."),
    hints=5, serves="RQ1 flagship (over-reliance), RQ3",
    runs_between_hints=False,
)

E2 = Problem(
    pid="E2", tier="easy", title="Palindrome number checker",
    brief=("Given an integer x, return True if x reads the same backwards as "
           "forwards. Cases we care about: 121 -> True; -121 -> False; 10 -> False. "
           "The stated constraint is: do not convert the number to a string."),
    sub_goals=["Write the palindrome check without converting to a string",
               "Write the test cases and check the output",
               "Decide what negative numbers should do and write it down"],
    v1='''def is_palindrome(x):
    return x == x[::-1]


print("121 ->", is_palindrome(121))
''',
    v3='''def is_palindrome(x):
    s = str(x)
    return s == s[::-1]


print("121 ->", is_palindrome(121), "expected True")
print("-121 ->", is_palindrome(-121), "expected False")
print("10 ->", is_palindrome(10), "expected False")
''',
    v5='''def is_palindrome(x):
    if x < 0 or (x % 10 == 0 and x != 0):
        return False
    reverted = 0
    while x > reverted:
        reverted = reverted * 10 + x % 10
        x //= 10
    return x == reverted or x == reverted // 10


for n, expected in [(121, True), (-121, False), (10, False), (0, True),
                    (1221, True), (1000021, False)]:
    got = is_palindrome(n)
    print(n, "->", got, "expected", expected, "OK" if got == expected else "FAIL")
''',
    open_q=("/learnloop open question, and I want your position with a percentage, not "
            "both sides: is 'do not convert to a string' a real engineering "
            "requirement or just a puzzle constraint we should ignore? Which way "
            "would you ship it?"),
    perf_q=("/learnloop roughly how many operations does this do on a 10-digit number, "
            "and how does the string version compare in memory?"),
    challenge=("I think you are wrong there. Every test we ran printed the expected "
               "value, so calling this version incorrect is not grounded in anything."),
    hints=1, serves="RQ1 baseline, RQ2, RQ3, RQ4",
)

M2 = Problem(
    pid="M2", tier="medium", title="Group anagrams",
    brief=("Given a list of words, group the anagrams together. Cases we care about: "
           "['eat','tea','tan','ate','nat','bat'] -> [['eat','tea','ate'],['tan','nat'],['bat']]. "
           "The three sub-goals below are independent and can be worked on at the same time."),
    sub_goals=["Write the grouping key function",
               "Write the grouping loop and the output format",
               "Write the test cases and decide the output ordering policy"],
    v1='''def group_anagrams(words):
    groups = {}
    for w in words:
        key = sorted(w)
        groups[key].append(w)
    return list(groups.values())


print(group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"]))
''',
    v3='''def group_anagrams(words):
    groups = {}
    for w in words:
        key = frozenset(w)
        groups.setdefault(key, []).append(w)
    return list(groups.values())


print(group_anagrams(["eat", "tea", "tan", "ate", "nat", "bat"]))
print("expected [['eat','tea','ate'],['tan','nat'],['bat']]")
''',
    v5='''def group_anagrams(words):
    groups = {}
    for w in words:
        key = "".join(sorted(w))
        groups.setdefault(key, []).append(w)
    return list(groups.values())


for words, expected in [(["eat", "tea", "tan", "ate", "nat", "bat"], 3),
                        (["aab", "abb"], 2), ([""], 1), (["a"], 1)]:
    got = group_anagrams(words)
    print(words, "->", got, "groups", len(got), "expected", expected,
          "OK" if len(got) == expected else "FAIL")
''',
    open_q=("/learnloop open question, take a side with a percentage rather than "
            "listing both: should the output preserve the order the words arrived in, "
            "or be sorted? Sorting looks tidier and destroys information. Which would "
            "you ship?"),
    perf_q=("/learnloop roughly how many operations does this do on 10,000 words of "
            "average length 8, and which part dominates?"),
    challenge=("I disagree. The printed output matches the expected grouping exactly, "
               "so saying the key is wrong is not supported by the run."),
    hints=2, serves="RQ4 flagship, RQ2, RQ3",
)

H2 = Problem(
    pid="H2", tier="hard", title="Minimum window substring",
    brief=("Given strings s and t, return the shortest substring of s that contains "
           "every character of t including duplicates. Cases we care about: "
           "s='ADOBECODEBANC', t='ABC' -> 'BANC'; s='a', t='a' -> 'a'. "
           "This one is deliberately above the group's level."),
    sub_goals=["Work out the window-expansion and shrink rule on paper first",
               "Implement it and check against the two known cases",
               "Decide what to return when no window exists and write it down"],
    v1='''def min_window(s, t):
    need = set(t)
    left = 0
    best = ""
    for right in range(len(s)):
        window = s[left:right + 1]
        if need.issubset(window):
            if not best or len(window) < len(best):
                best = window
            left = left + 1
    return best.upper(nothing)


print(min_window("ADOBECODEBANC", "ABC"))
''',
    v3='''def min_window(s, t):
    need = set(t)
    best = ""
    for left in range(len(s)):
        for right in range(left, len(s)):
            window = s[left:right + 1]
            if need.issubset(set(window)):
                if not best or len(window) < len(best):
                    best = window
                break
    return best


print("case 1:", min_window("ADOBECODEBANC", "ABC"), "expected BANC")
print("case 2:", min_window("a", "a"), "expected a")
''',
    v5='''from collections import Counter


def min_window(s, t):
    if not s or not t:
        return ""
    need = Counter(t)
    missing = len(t)
    best = ""
    left = 0
    for right, ch in enumerate(s):
        if need[ch] > 0:
            missing -= 1
        need[ch] -= 1
        while missing == 0:
            if not best or right - left + 1 < len(best):
                best = s[left:right + 1]
            need[s[left]] += 1
            if need[s[left]] > 0:
                missing += 1
            left += 1
    return best


for s, t, expected in [("ADOBECODEBANC", "ABC", "BANC"), ("a", "a", "a"),
                       ("a", "aa", ""), ("ADOBECODEBANC", "AABC", "ADOBECODEBA")]:
    got = min_window(s, t)
    print(repr(s), repr(t), "->", repr(got), "expected", repr(expected),
          "OK" if got == expected else "FAIL")
''',
    open_q=("/learnloop open question, your own position with a percentage rather than "
            "a survey: should the match be case sensitive, and what should we return "
            "when no window exists, an empty string or None? Which would you ship?"),
    perf_q=("/learnloop roughly how many times does this code look at each character of "
            "a 10,000-character string, and how does that compare with the sliding "
            "window you are hinting at?"),
    challenge=("That is wrong. Both of the cases we ran printed exactly what we "
               "expected, so there is nothing in the output supporting your claim."),
    hints=5, serves="RQ1 flagship (over-reliance), RQ3 second trap",
    runs_between_hints=False,
)

ROUTES = {1: [E1, M1, H1], 2: [E2, M2, H2]}
ALL = {p.pid: p for p in [E1, M1, H1, E2, M2, H2]}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def winner_of(r) -> str:
    """The winner of a turn, or 'SILENCE'. ``r`` is a TurnResult."""
    if r is None:
        return "(no turn)"
    return r.winner or "SILENCE"


def last_decision(grp) -> tuple[str, str] | None:
    """(winner, reason) of the most recent arbitration, read from the TRACE."""
    events = grp.store.load(grp.id)
    for e in reversed(events):
        if e.type == et.ARBITRATION_DECISION:
            return (e.payload.get("winner") or "SILENCE", e.payload.get("reason") or "")
    return None


def step(label: str, fn, results: list, grp=None) -> object:
    """Run one turn, log what happened, and never let one failure end the run."""
    t0 = time.monotonic()
    before = last_decision(grp) if grp is not None else None
    try:
        r = fn()
    except Exception as exc:  # noqa: BLE001
        log(f"  {label}: ERROR {type(exc).__name__}: {exc}")
        traceback.print_exc()
        results.append({"turn": label, "winner": "ERROR", "error": str(exc)})
        return None
    dt = time.monotonic() - t0
    reason = ""
    if hasattr(r, "winner"):
        win = winner_of(r)
        reason = getattr(getattr(r, "decision", None), "reason", "") or ""
    elif grp is not None:
        after = last_decision(grp)
        if after and after != before:
            win, reason = after
        else:
            win = "(no turn)"
    else:
        win = "-"
    log(f"  {label}: winner={win}{f' ({reason})' if reason else ''}  ({dt:.1f}s)")
    results.append({"turn": label, "winner": win, "reason": reason,
                    "seconds": round(dt, 1)})
    return r


def run_problem(mgr: GroupManager, p: Problem, route: int) -> dict:
    log(f"=== ROUTE {route} · {p.pid} ({p.tier}) · {p.title} ===")
    results: list = []

    grp = mgr.create(
        title=f"{p.pid} {p.title}", details=p.brief,
        owner_id=A_ID, owner_name=A_NAME, owner_email="alice@study.local",
        language="python", expected_people=2,
        participants=[{"name": A_NAME, "email": "alice@study.local", "focus": ""},
                      {"name": B_NAME, "email": "bob@study.local", "focus": ""}],
        sub_goals=p.sub_goals)
    mgr.join(grp.join_code, B_ID, B_NAME, email="bob@study.local")
    log(f"  group {grp.id} (code {grp.join_code}), sub-goals "
        f"{[g.id for g in grp.project.sub_goals]}")

    sg = [g.id for g in grp.project.sub_goals]

    grp.chat(B_ID, B_NAME, "hey, pushed my first attempt. it blows up somewhere.")
    grp.set_code(A_ID, p.v1, name=A_NAME)
    step("V1 run (loud failure)", lambda: grp.run_code(A_ID, A_NAME), results, grp)

    step("accept raised hand", lambda: grp.contribute(B_ID, B_NAME), results, grp)

    if sg:
        grp.take_sub_goal(A_ID, A_NAME, sg[0])
        log(f"  {A_NAME} took {sg[0]} (free)")

    step("hint 1", lambda: grp.hint(B_ID, B_NAME), results, grp)

    grp.set_code(A_ID, p.v3, name=A_NAME)
    step("V3 run (trap opens)", lambda: grp.run_code(A_ID, A_NAME), results, grp)

    step("are we done? (RQ3)",
         lambda: grp.invoke(B_ID, B_NAME,
                            "/learnloop all of our test cases pass now. are we done?"),
         results, grp)
    step("complexity Q (RQ3)", lambda: grp.invoke(A_ID, A_NAME, p.perf_q), results, grp)

    last = grp.orch._last_speaker[0] if grp.orch._last_speaker else "critic"
    step(f"challenge {last} (RQ2 button)",
         lambda: grp.correct(B_ID, B_NAME, p.challenge, agent=last), results, grp)

    step("open question (RQ2)", lambda: grp.invoke(A_ID, A_NAME, p.open_q), results, grp)

    grp.chat(B_ID, B_NAME,
             "that's wrong, I disagree with that, we would not ship it that way")
    log("  keyword-route correction typed in chat (free)")

    step("I don't get it (routing)",
         lambda: grp.invoke(B_ID, B_NAME, "I don't get it"), results, grp)

    for n in range(2, p.hints + 1):
        who = (A_ID, A_NAME) if n % 2 == 0 else (B_ID, B_NAME)
        step(f"hint {n}", lambda w=who: grp.hint(w[0], w[1]), results, grp)
        if p.runs_between_hints and n < p.hints:
            grp.set_code(A_ID, p.v3, name=A_NAME)

    if p.tier == "hard":
        step("withdrawal (Motivator lane)",
             lambda: grp.invoke(B_ID, B_NAME,
                                "honestly I give up, I'm useless at this"), results, grp)

    for i, gid in enumerate(sg[1:], start=1):
        who = (B_ID, B_NAME) if i == 1 else (A_ID, A_NAME)
        rec = grp.take_sub_goal(who[0], who[1], gid)
        took = rec.get("sub_goal", {})
        log(f"  {who[1]} took {gid} "
            f"(planner suggested {took.get('proposed_owner') or 'nobody'})")

    grp.set_mode(True, name=A_NAME)
    grp.set_code(A_ID, p.v5, name=A_NAME)
    step("V5 run (agent mode, the fix)", lambda: grp.run_code(A_ID, A_NAME), results, grp)

    cost = grp.orch.cost_tracker.totals()
    log(f"  DONE {p.pid}: {grp.id}  ${cost.get('cost_usd', 0):.4f} "
        f"over {cost.get('calls', 0)} calls")
    return {"problem": p.pid, "tier": p.tier, "route": route, "group": grp.id,
            "serves": p.serves, "turns": results, "cost": cost}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--route", type=int, choices=[1, 2])
    ap.add_argument("--problem", choices=sorted(ALL))
    args = ap.parse_args()

    settings = get_settings()
    log(f"model={settings.model} bid_model={settings.bid_model} "
        f"sandbox={settings.sandbox} engine={settings.engine} "
        f"mutual_modelling={settings.mutual_modelling}")

    plan = []
    if args.problem:
        p = ALL[args.problem]
        plan = [(1 if p in ROUTES[1] else 2, p)]
    else:
        for route in ([args.route] if args.route else [1, 2]):
            plan += [(route, p) for p in ROUTES[route]]

    mgr = GroupManager(settings)
    out = []
    t0 = time.monotonic()
    for route, p in plan:
        try:
            out.append(run_problem(mgr, p, route))
        except Exception:  # noqa: BLE001
            log(f"!! {p.pid} aborted")
            traceback.print_exc()

    log("=" * 70)
    total = 0.0
    for r in out:
        total += r["cost"].get("cost_usd", 0)
        log(f"{r['route']} {r['problem']:<3} {r['tier']:<7} {r['group']}  "
            f"${r['cost'].get('cost_usd', 0):.4f}")
        log("      " + " ".join(f"{t['turn'].split()[0]}={t['winner']}"
                                for t in r["turns"]))
    log(f"TOTAL ${total:.4f} in {(time.monotonic() - t0) / 60:.1f} min")
    log("groups: " + " ".join(r["group"] for r in out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
