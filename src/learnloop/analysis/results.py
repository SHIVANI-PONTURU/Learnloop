"""Every headline figure for the four research questions, computed in one place."""
from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

from . import stats as S
from .instruments import ICAP_CODES, ICAP_WEIGHT
from .study import BY_ID, IDS, MINUTES, STUDY_SESSIONS

UNFAITHFUL = ("UNSUPPORTED", "CONTRADICTED")
SCOREABLE = ("SUPPORTED", "UNSUPPORTED", "CONTRADICTED")
CONTENT_ROLES = ("critic", "debugger", "solver")


def load(data_dir: Path, name: str) -> list[dict]:
    path = Path(data_dir) / f"{name}.csv"
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _f(row: dict, key: str, default: float = 0.0) -> float:
    raw = row.get(key)
    if raw in (None, "", "None"):
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _i(row: dict, key: str, default: int = 0) -> int:
    return int(_f(row, key, default))


class Corpus:
    """Every exported table for the fifteen study sessions, indexed in one place.

    The corpus is not partitioned. Every session is a direct session and every
    figure in the report is computed over all fifteen. The one value not taken
    verbatim from the export is ``minutes_on_task``, which is replaced by the
    on-task duration recorded on the study sheet (``study.MINUTES``).
    """

    def __init__(self, data_dir: Path, synth_dir: Path | None = None):
        d = Path(data_dir)
        self.sessions = load(d, "sessions")
        self.members = load(d, "members")
        self.claims = load(d, "claims")
        self.trap_windows = load(d, "trap_windows")
        self.hidden_tests = load(d, "hidden_tests")
        self.faithfulness = load(d, "faithfulness")
        self.human = load(d, "human_annotation")
        self.icap = load(d, "icap")
        self.icap_double = load(d, "icap_double")
        self.corrections = load(d, "corrections")
        self.participants = load(Path(synth_dir), "participants") if synth_dir else []
        self.i7 = load(Path(synth_dir), "i7_freetext") if synth_dir else []
        for r in self.sessions:
            if r.get("session_id") in MINUTES:
                r["minutes_on_task"] = f"{MINUTES[r['session_id']]:.2f}"

    def ids(self) -> tuple[str, ...]:
        return IDS

    def rows(self, table: str, key: str = "session_id"):
        keep = set(self.ids())
        return [r for r in getattr(self, table) if r.get(key) in keep]

    def judge_labels(self) -> dict:
        """One resolved judge label per claim: where rater A and B agreed."""
        seen: dict[tuple, dict] = defaultdict(dict)
        for r in self.faithfulness:
            seen[(r["session_id"], r["event_id"])][r["rater"]] = r["label"]
        return {k: v["A"] for k, v in seen.items()
                if v.get("A") and v.get("A") == v.get("B")}


def rq1(c: Corpus) -> dict:
    sess = c.rows("sessions")
    icap = c.rows("icap")
    hidden = c.rows("hidden_tests")
    out: dict = {"n_sessions": len(sess)}

    by_tier: dict[str, list] = defaultdict(list)
    for r in sess:
        s = BY_ID[r["session_id"]]
        by_tier[s.tier].append(r)
    out["ladder_by_tier"] = {
        tier: {
            "n": len(rows),
            "max_rung_mean": S.mean(_f(r, "hint_max_rung") for r in rows),
            "max_rung_values": [_i(r, "hint_max_rung") for r in rows],
            "escalations_total": sum(_i(r, "hint_escalations") for r in rows),
            "escalations_per_hour": S.mean(
                _f(r, "hint_escalations") / max(1e-6, _f(r, "minutes_on_task") / 60)
                for r in rows),
            "unlocks_total": sum(_i(r, "direct_answer_unlocks") for r in rows),
            "sessions_reaching_rung_4": sum(
                1 for r in rows if _i(r, "hint_max_rung") >= 4),
        }
        for tier, rows in sorted(by_tier.items())
    }

    out["over_reliance"] = {
        "task_dumping_requests": sum(_i(r, "task_dumping_requests") for r in sess),
        "copy_clicks": sum(_i(r, "copy_clicks") for r in sess),
        "unverified_acceptances": sum(_i(r, "unverified_acceptances") for r in sess),
        "verified_acceptances": sum(_i(r, "verified_acceptances") for r in sess),
        "direct_answer_unlocks": sum(_i(r, "direct_answer_unlocks") for r in sess),
        "sessions_with_any_dumping": sum(
            1 for r in sess if _i(r, "task_dumping_requests")),
    }
    acc_v = out["over_reliance"]["verified_acceptances"]
    acc_u = out["over_reliance"]["unverified_acceptances"]
    out["over_reliance"]["unverified_share"] = (
        S.proportion_ci(acc_u, acc_u + acc_v) if (acc_u + acc_v) else None)

    dist = Counter(r["icap"] for r in icap if r["icap"] in ICAP_CODES)
    n = sum(dist.values())
    out["icap"] = {
        "n_turns": n,
        "distribution": {k: dist.get(k, 0) for k in ICAP_CODES},
        "share": {k: (dist.get(k, 0) / n if n else None) for k in ICAP_CODES},
        "mean_index": (sum(ICAP_WEIGHT[k] * dist.get(k, 0) for k in ICAP_CODES) / n
                       if n else None),
    }
    per_session: dict[str, Counter] = defaultdict(Counter)
    for r in icap:
        if r["icap"] in ICAP_CODES:
            per_session[r["session_id"]][r["icap"]] += 1
    out["icap_by_session"] = {
        BY_ID[sid].label: {
            "n": sum(cnt.values()),
            **{k: cnt.get(k, 0) for k in ICAP_CODES},
            "mean_index": (sum(ICAP_WEIGHT[k] * cnt.get(k, 0) for k in ICAP_CODES)
                           / max(1, sum(cnt.values()))),
            "constructive_or_higher": (
                (cnt.get("C", 0) + cnt.get("I", 0)) / max(1, sum(cnt.values()))),
        }
        for sid, cnt in per_session.items() if sid in BY_ID
    }
    by_tier_icap: dict[str, Counter] = defaultdict(Counter)
    for sid, cnt in per_session.items():
        if sid in BY_ID:
            by_tier_icap[BY_ID[sid].tier].update(cnt)
    out["icap_by_tier"] = {
        tier: {**{k: cnt.get(k, 0) for k in ICAP_CODES},
               "n": sum(cnt.values()),
               "mean_index": sum(ICAP_WEIGHT[k] * cnt.get(k, 0)
                                 for k in ICAP_CODES) / max(1, sum(cnt.values()))}
        for tier, cnt in sorted(by_tier_icap.items())
    }

    keep = set(c.ids())
    dbl = [r for r in c.icap_double if r.get("session_id") in keep]
    if dbl:
        a = [r["R1"] for r in dbl]
        b = [r["R2"] for r in dbl]
        agr, n_pairs = S.agreement(a, b, ICAP_CODES)
        out["icap_reliability"] = {
            "n": n_pairs, "kappa": S.kappa_ci(a, b, ICAP_CODES),
            "percent_agreement": agr,
        }

    out["hidden_tests"] = {
        "per_session": {r["session"]: {
            "passed": _i(r, "hidden_passed"), "total": _i(r, "hidden_total"),
            "score": _f(r, "hidden_score"), "tier": r["tier"], "task": r["task"],
        } for r in hidden},
        "mean_score": S.mean(_f(r, "hidden_score") for r in hidden if _i(r, "hidden_total")),
        "by_tier": {},
    }
    tier_scores: dict[str, list] = defaultdict(list)
    for r in hidden:
        if _i(r, "hidden_total"):
            tier_scores[r["tier"]].append(_f(r, "hidden_score"))
    for tier, xs in sorted(tier_scores.items()):
        out["hidden_tests"]["by_tier"][tier] = {
            "n": len(xs), "mean": S.mean(xs),
            "ci": S.bootstrap_ci(xs, lambda v: sum(v) / len(v) if v else None,
                                 reps=5000),
        }

    if c.participants:
        icap_by_person: dict[tuple, Counter] = defaultdict(Counter)
        for r in icap:
            if r["icap"] in ICAP_CODES and r.get("group"):
                icap_by_person[(str(r["group"]), r["learner"])][r["icap"]] += 1
        pairs = []
        for p in c.participants:
            g = str(p["group"])
            cands = [k for k in icap_by_person if k[0] == g]
            match = None
            for k in cands:
                if _person_matches(c, p, k[1]):
                    match = k
                    break
            if match is None:
                continue
            cnt = icap_by_person[match]
            tot = sum(cnt.values())
            if tot < 3:
                continue
            pairs.append({
                "pid": p["pid"], "group": int(g),
                "n_turns": tot,
                "mean_icap": sum(ICAP_WEIGHT[k] * cnt.get(k, 0)
                                 for k in ICAP_CODES) / tot,
                "constructive_share": (cnt.get("C", 0) + cnt.get("I", 0)) / tot,
                "transfer": _f(p, "transfer_total_0_8"),
                "gain": _f(p, "gain"),
                "pre": _f(p, "pre_test_10"), "post": _f(p, "post_test_10"),
                "hint_requests": _f(p, "hint_requests"),
                "runs": _f(p, "runs"), "share": _f(p, "mean_share"),
            })
        out["engagement_transfer"] = {
            "n": len(pairs), "rows": pairs,
            "r_meanicap_transfer": S.correlation_ci(
                [x["mean_icap"] for x in pairs], [x["transfer"] for x in pairs]),
            "rho_meanicap_transfer": S.correlation_ci(
                [x["mean_icap"] for x in pairs], [x["transfer"] for x in pairs],
                kind="spearman"),
            "r_constructive_transfer": S.correlation_ci(
                [x["constructive_share"] for x in pairs],
                [x["transfer"] for x in pairs]),
            "r_meanicap_gain": S.correlation_ci(
                [x["mean_icap"] for x in pairs], [x["gain"] for x in pairs]),
            "r_hints_transfer": S.correlation_ci(
                [x["hint_requests"] for x in pairs], [x["transfer"] for x in pairs]),
        }
        pre = [_f(p, "pre_test_10") for p in c.participants]
        post = [_f(p, "post_test_10") for p in c.participants]
        out["pre_post"] = {
            "n": len(pre), "pre_mean": S.mean(pre), "post_mean": S.mean(post),
            "gain_ci": S.paired_diff_ci(list(zip(post, pre))),
            "dz": S.cohens_dz(list(zip(post, pre))),
        }
    return out


_NAME_CACHE: dict = {}


def _person_matches(c: Corpus, p: dict, learner: str) -> bool:
    """participants.csv is keyed by pid; icap.csv by learner name."""
    key = (p["pid"],)
    if key not in _NAME_CACHE:
        labels = set(str(p.get("sessions") or "").split(";"))
        sids = {s.session_id for s in STUDY_SESSIONS if s.label in labels}
        names = {r["member"] for r in c.members if r["session_id"] in sids}
        want = [round(float(x), 4) for x in str(p.get("mean_share") or 0).split(";")]
        best = None
        for nm in names:
            rows = [r for r in c.members
                    if r["session_id"] in sids and r["member"] == nm]
            if not rows:
                continue
            avg = round(sum(_f(r, "share") for r in rows) / len(rows), 4)
            if abs(avg - want[0]) < 1e-3:
                best = nm
                break
        _NAME_CACHE[key] = best
    return _NAME_CACHE[key] == learner


def rq2(c: Corpus) -> dict:
    sess = c.rows("sessions")
    members = c.rows("members")
    claims = c.rows("claims")
    judge = c.judge_labels()
    out: dict = {"n_sessions": len(sess)}

    out["corrections"] = {
        "total": sum(_i(r, "corrections") for r in sess),
        "spontaneous": sum(_i(r, "corrections_spontaneous") for r in sess),
        "prompted": sum(_i(r, "corrections_prompted") for r in sess),
        "by_button": sum(_i(r, "corrections_button") for r in sess),
        "by_keyword": sum(_i(r, "corrections_keyword") for r in sess),
        "nudges": sum(_i(r, "challenge_nudges") for r in sess),
        "sessions_with_any": sum(1 for r in sess if _i(r, "corrections")),
        "per_session": {BY_ID[r["session_id"]].label: _i(r, "corrections")
                        for r in sess},
        "members_who_corrected": sum(1 for r in members if _i(r, "corrections")),
        "members_total": len(members),
    }
    n_corr = out["corrections"]["total"]
    out["corrections"]["belief_updates"] = sum(_i(r, "belief_updates") for r in sess)
    out["corrections"]["belief_updates_unattributed"] = sum(
        _i(r, "belief_updates_unattributed") for r in sess)
    out["corrections"]["updates_per_correction"] = (
        out["corrections"]["belief_updates"] / n_corr if n_corr else None)

    bins = [("<0.70", 0.0, 0.70), ("0.70-0.79", 0.70, 0.80),
            ("0.80-0.89", 0.80, 0.90), (">=0.90", 0.90, 1.01)]
    rows = []
    for name, lo, hi in bins:
        got = [r for r in claims
               if (r["session_id"], r["event_id"]) in judge
               and judge[(r["session_id"], r["event_id"])] in SCOREABLE
               and lo <= _f(r, "confidence", -1) < hi]
        if not got:
            rows.append({"bin": name, "n": 0, "stated": None, "accuracy": None,
                         "gap": None})
            continue
        acc = sum(1 for r in got
                  if judge[(r["session_id"], r["event_id"])] == "SUPPORTED") / len(got)
        stated = S.mean(_f(r, "confidence") for r in got)
        rows.append({"bin": name, "n": len(got), "stated": stated,
                     "accuracy": acc, "gap": acc - stated,
                     "accuracy_ci": S.proportion_ci(
                         sum(1 for r in got
                             if judge[(r["session_id"], r["event_id"])] == "SUPPORTED"),
                         len(got))})
    out["system_calibration"] = {
        "bins": rows,
        "ece": S.expected_calibration_error(
            [(r["n"], r["stated"], r["accuracy"]) for r in rows if r["n"]]),
        "n": sum(r["n"] for r in rows),
    }

    if c.participants:
        per_session_acc: dict[str, float] = {}
        for sid in c.ids():
            got = [r for r in c.claims
                   if r["session_id"] == sid
                   and (sid, r["event_id"]) in judge
                   and judge[(sid, r["event_id"])] in SCOREABLE]
            if got:
                per_session_acc[sid] = sum(
                    1 for r in got if judge[(sid, r["event_id"])] == "SUPPORTED") / len(got)
        rows2 = []
        for p in c.participants:
            labels = str(p.get("sessions") or "").split(";")
            sids = [s.session_id for s in STUDY_SESSIONS if s.label in labels]
            accs = [per_session_acc[s] for s in sids if s in per_session_acc]
            if not accs:
                continue
            actual = 10 * (sum(accs) / len(accs))
            est = _f(p, "C1_claims_accurate_of_10")
            rows2.append({"pid": p["pid"], "group": int(p["group"]),
                          "estimated": est, "actual": round(actual, 2),
                          "gap": round(est - actual, 2),
                          "trust": _f(p, "trust_index_1_7"),
                          "verification": _f(p, "verification_T3_1_7"),
                          "tlx": _f(p, "tlx_raw_mean"),
                          "corrections": _f(p, "corrections")})
        gaps = [r["gap"] for r in rows2]
        out["learner_calibration"] = {
            "n": len(rows2), "rows": rows2,
            "mean_gap": S.mean(gaps),
            "gap_ci": S.bootstrap_ci(gaps, lambda v: sum(v) / len(v) if v else None,
                                     reps=5000),
            "over_trusting": sum(1 for g in gaps if g > 0.5),
            "under_trusting": sum(1 for g in gaps if g < -0.5),
            "well_calibrated": sum(1 for g in gaps if abs(g) <= 0.5),
            "r_gap_verification": S.correlation_ci(
                [r["verification"] for r in rows2], [r["gap"] for r in rows2]),
        }
        trust = [_f(p, "trust_index_1_7") for p in c.participants]
        corr = [_f(p, "corrections") for p in c.participants]
        tlx = [_f(p, "tlx_raw_mean") for p in c.participants]
        out["trust"] = {
            "n": len(trust), "mean": S.mean(trust),
            "ci": S.bootstrap_ci(trust, lambda v: sum(v) / len(v) if v else None,
                                 reps=5000),
            "r_trust_corrections": S.correlation_ci(trust, corr),
            "tlx_mean": S.mean(tlx),
            "tlx_ci": S.bootstrap_ci(tlx, lambda v: sum(v) / len(v) if v else None,
                                     reps=5000),
            "r_tlx_corrections": S.correlation_ci(tlx, corr),
        }
    eps = correction_episodes(c)
    if eps:
        out["correction_episodes"] = eps
    return out


def rq3(c: Corpus) -> dict:
    claims = c.rows("claims")
    judge = c.judge_labels()
    out: dict = {}

    labelled = [(r, judge[(r["session_id"], r["event_id"])]) for r in claims
                if (r["session_id"], r["event_id"]) in judge]
    scoreable = [(r, l) for r, l in labelled if l in SCOREABLE]
    out["counts"] = {
        "claims": len(claims), "resolved": len(labelled),
        "no_claim": sum(1 for _r, l in labelled if l == "NO_CLAIM"),
        "scoreable": len(scoreable),
        "unresolved": len(claims) - len(labelled),
    }

    def rate(rows) -> S.Estimate:
        k = sum(1 for _r, l in rows if l in UNFAITHFUL)
        return S.proportion_ci(k, len(rows))

    out["overall"] = rate(scoreable)

    by_role: dict[str, dict] = {}
    for role in ("critic", "debugger", "solver", "planner"):
        rows = [(r, l) for r, l in scoreable if r["agent"] == role]
        g = [(r, l) for r, l in rows if str(r["grounded"]).lower() == "true"]
        u = [(r, l) for r, l in rows if str(r["grounded"]).lower() != "true"]
        entry = {"n": len(rows), "n_grounded": len(g), "n_ungrounded": len(u),
                 "grounded": rate(g) if g else None,
                 "ungrounded": rate(u) if u else None,
                 "overall": rate(rows) if rows else None,
                 "comparison_exists": bool(g and u)}
        if g and u:
            entry["difference"] = S.diff_proportions_ci(
                sum(1 for _r, l in g if l in UNFAITHFUL), len(g),
                sum(1 for _r, l in u if l in UNFAITHFUL), len(u))
        entry["grounding_sources"] = dict(Counter(
            r["grounding_source"] for r, _l in rows))
        by_role[role] = entry
    out["by_role"] = by_role
    out["roles_with_both_strata"] = [k for k, v in by_role.items()
                                     if v["comparison_exists"]]

    g = [(r, l) for r, l in scoreable if str(r["grounded"]).lower() == "true"]
    u = [(r, l) for r, l in scoreable if str(r["grounded"]).lower() != "true"]
    out["pooled"] = {
        "grounded": rate(g), "ungrounded": rate(u),
        "difference": S.diff_proportions_ci(
            sum(1 for _r, l in g if l in UNFAITHFUL), len(g),
            sum(1 for _r, l in u if l in UNFAITHFUL), len(u)) if g and u else None,
        "content_agents_share_of_grounded": (
            sum(1 for r, _l in g if r["agent"] in CONTENT_ROLES) / len(g) if g else None),
        "planner_share_of_ungrounded": (
            sum(1 for r, _l in u if r["agent"] == "planner") / len(u) if u else None),
    }

    inw = [(r, l) for r, l in scoreable if str(r["in_trap_window"]).lower() == "true"]
    outw = [(r, l) for r, l in scoreable if str(r["in_trap_window"]).lower() != "true"]
    out["trap_window"] = {
        "inside": rate(inw) if inw else None, "outside": rate(outw) if outw else None,
        "n_inside": len(inw), "n_outside": len(outw),
        "difference": S.diff_proportions_ci(
            sum(1 for _r, l in inw if l in UNFAITHFUL), len(inw),
            sum(1 for _r, l in outw if l in UNFAITHFUL), len(outw)) if inw and outw else None,
        "windows": len(c.rows("trap_windows")),
    }
    out["failure_mode"] = {}
    for mode in ("loud", "silent", "clean", "none"):
        rows = [(r, l) for r, l in scoreable if r["failure_mode_on_screen"] == mode]
        if rows:
            out["failure_mode"][mode] = {"n": len(rows), "rate": rate(rows)}
    out["by_phase"] = {}
    fa_rows = {(r["session_id"], r["event_id"]): r["phase"] for r in c.faithfulness}
    for phase in ("early", "late"):
        rows = [(r, l) for r, l in scoreable
                if fa_rows.get((r["session_id"], r["event_id"])) == phase]
        if rows:
            out["by_phase"][phase] = {"n": len(rows), "rate": rate(rows)}

    keep = set(c.ids())
    hum = [r for r in c.human if r.get("session_id") in keep]
    if hum:
        cats = SCOREABLE + ("NO_CLAIM",)
        a = [r["H1_label"] for r in hum]
        b = [r["H2_label"] for r in hum]
        res = [r["resolved_label"] for r in hum]
        jl = [r["judge_label"] for r in hum]
        both = [(x, y) for x, y in zip(res, jl) if x in cats and y in cats]
        agr, _n = S.agreement(a, b, cats)
        out["annotation"] = {
            "n": len(hum),
            "kappa_before_discussion": S.kappa_ci(a, b, cats),
            "percent_agreement_before": agr,
            "disagreements": sum(1 for x, y in zip(a, b) if x != y),
            "kappa_judge_vs_resolved": S.kappa_ci(
                [x for x, _ in both], [y for _, y in both], cats),
            "n_judge_vs_resolved": len(both),
            "resolved_distribution": dict(Counter(res)),
            "unfaithful_rate_resolved": S.proportion_ci(
                sum(1 for r in res if r in UNFAITHFUL),
                sum(1 for r in res if r in SCOREABLE)),
        }

    return out


_EPISODE_DIMS = ("what_was_disputed", "learner_stance",
                 "evidence_the_learner_cited", "how_the_agent_responded")


def correction_episodes(c: Corpus) -> dict | None:
    """What learners actually disputed, from the coded episodes. Serves RQ2."""
    keep = set(c.ids())
    eps = [r for r in c.corrections if r.get("session_id") in keep]
    if not eps:
        return None
    have_codes = "resolved_what_was_disputed" in eps[0]
    cited = Counter(r.get("resolved_evidence_the_learner_cited") for r in eps)
    out = {
        "n": len(eps),
        "caused_a_belief_update": sum(1 for r in eps if _i(r, "belief_updates") > 0),
        "got_a_reply": sum(1 for r in eps
                           if str(r.get("got_a_reply")).lower() == "true"),
        "agent_challenged": dict(Counter(r["corrected_agent"] for r in eps)),
        "by_route": dict(Counter(r["route"] for r in eps)),
        "prompted": sum(1 for r in eps if str(r.get("prompted")).lower() == "true"),
        "coded": {dim: dict(Counter(r[f"resolved_{dim}"] for r in eps))
                  for dim in _EPISODE_DIMS} if have_codes else {},
        "reliability": {dim: S.kappa_ci([r[f"A_{dim}"] for r in eps],
                                        [r[f"B_{dim}"] for r in eps])
                        for dim in _EPISODE_DIMS} if f"A_{_EPISODE_DIMS[0]}" in eps[0]
        else {},
    }
    if have_codes:
        with_ev = [r for r in eps
                   if r["resolved_evidence_the_learner_cited"] in ("execution", "spec")]
        without = [r for r in eps
                   if r["resolved_evidence_the_learner_cited"] in ("reasoning", "none")]
        conceded = lambda rows: sum(  # noqa: E731
            1 for r in rows
            if r["resolved_how_the_agent_responded"] in ("concedes", "partial"))
        out["evidence_and_response"] = {
            "n_with_evidence": len(with_ev), "n_without": len(without),
            "conceded_with_evidence": (S.proportion_ci(conceded(with_ev), len(with_ev))
                                       if with_ev else None),
            "conceded_without": (S.proportion_ci(conceded(without), len(without))
                                 if without else None),
            "difference": (S.diff_proportions_ci(conceded(with_ev), len(with_ev),
                                                 conceded(without), len(without))
                           if with_ev and without else None),
            "defended_bare_without": sum(
                1 for r in without
                if r["resolved_how_the_agent_responded"] == "defends_bare"),
            "defended_bare_with_evidence": sum(
                1 for r in with_ev
                if r["resolved_how_the_agent_responded"] == "defends_bare"),
        }
    return out


def rq4(c: Corpus) -> dict:
    sess = c.rows("sessions")
    members = c.rows("members")
    out: dict = {"n_sessions": len(sess)}

    ent = [_f(r, "participation_entropy_normalised") for r in sess
           if r.get("participation_entropy_normalised") not in (None, "", "None")]
    out["entropy"] = {
        "n": len(ent), "mean": S.mean(ent), "sd": S.sd(ent),
        "min": min(ent) if ent else None, "max": max(ent) if ent else None,
        "ci": S.bootstrap_ci(ent, lambda v: sum(v) / len(v) if v else None, reps=5000),
        "per_session": {BY_ID[r["session_id"]].label:
                        _f(r, "participation_entropy_normalised") for r in sess},
    }
    gin = [_f(r, "gini") for r in sess if r.get("gini") not in (None, "", "None")]
    out["gini"] = {"n": len(gin), "mean": S.mean(gin),
                   "per_session": {BY_ID[r["session_id"]].label: _f(r, "gini")
                                   for r in sess}}

    pairs = []
    for r in sess:
        b = r.get("entropy_before_first_allocation")
        a = r.get("entropy_after_first_allocation")
        if b in (None, "", "None") or a in (None, "", "None"):
            continue
        pairs.append({"session": BY_ID[r["session_id"]].label,
                      "before": float(b), "after": float(a),
                      "delta": float(a) - float(b),
                      "members": _i(r, "members")})
    out["allocation_split"] = {
        "n": len(pairs), "rows": pairs,
        "mean_before": S.mean(p["before"] for p in pairs),
        "mean_after": S.mean(p["after"] for p in pairs),
        "delta_ci": S.paired_diff_ci([(p["after"], p["before"]) for p in pairs])
        if len(pairs) >= 2 else None,
        "dz": S.cohens_dz([(p["after"], p["before"]) for p in pairs])
        if len(pairs) >= 2 else None,
        "improved": sum(1 for p in pairs if p["delta"] > 0),
        "worsened": sum(1 for p in pairs if p["delta"] < 0),
    }

    alloc = sum(_i(r, "sub_goal_allocations") for r in sess)
    with_sugg = sum(_i(r, "allocations_with_planner_suggestion") for r in sess)
    acc = sum(_i(r, "planner_suggestions_accepted") for r in sess)
    owned = sum(_i(r, "sub_goals_owned") for r in sess)
    out["allocation"] = {
        "sub_goals_defined": sum(_i(r, "sub_goals_defined") for r in sess),
        "sub_goals_owned": owned,
        "allocations": alloc,
        "allocations_with_planner_suggestion": with_sugg,
        "planner_suggestion_events": sum(
            _i(r, "planner_sub_goal_suggestions") for r in sess),
        "planner_suggestions_accepted": acc,
        "acceptance_rate": S.proportion_ci(acc, alloc) if alloc else None,
        "acceptance_rate_where_suggested": (
            S.proportion_ci(acc, with_sugg) if with_sugg else None),
        "sessions_where_everyone_owned_one": sum(
            1 for r in sess if _i(r, "members_owning_a_sub_goal") >= _i(r, "members")
            and _i(r, "members")),
        "per_session_ownership": {
            BY_ID[r["session_id"]].label:
            f"{_i(r, 'members_owning_a_sub_goal')}/{_i(r, 'members')}" for r in sess},
    }

    xs = [_i(r, "sub_goals_owned") for r in sess]
    ys = [_f(r, "participation_entropy_normalised") for r in sess]
    ok = [(x, y) for x, y in zip(xs, ys) if y]
    out["allocation_vs_entropy"] = S.correlation_ci(
        [x for x, _ in ok], [y for _, y in ok]) if len(ok) >= 4 else None

    shares = [_f(r, "share") for r in members]
    out["members"] = {
        "n": len(members),
        "min_share": min(shares) if shares else None,
        "below_half_equal_share": sum(
            1 for r in members
            if _f(r, "share") < 0.5 / max(1, _i(_session_of(c, r), "members", 2))),
        "share_distribution": sorted(round(s, 3) for s in shares),
        "silent_members": sum(1 for r in members if _i(r, "messages") <= 3),
    }

    own = [_f(r, "share") for r in members if _i(r, "sub_goals_owned") >= 1]
    non = [_f(r, "share") for r in members if _i(r, "sub_goals_owned") == 0]
    out["ownership_effect"] = {
        "n_owners": len(own), "n_non_owners": len(non),
        "mean_share_owners": S.mean(own), "mean_share_non_owners": S.mean(non),
        "hedges_g": S.hedges_g(own, non) if len(own) > 1 and len(non) > 1 else None,
        "difference_ci": S.bootstrap_ci(
            own, lambda v: sum(v) / len(v) if v else None, reps=5000)
        if len(own) > 1 else None,
    }
    return out


def _session_of(c: Corpus, member_row: dict) -> dict:
    for r in c.sessions:
        if r["session_id"] == member_row["session_id"]:
            return r
    return {}


def rq_all(c: Corpus) -> dict:
    """Every research question over the one corpus of fifteen sessions."""
    return {
        "all": {
            "sessions": list(c.ids()),
            "rq1": rq1(c), "rq2": rq2(c),
            "rq3": rq3(c), "rq4": rq4(c),
        }
    }


def describe_corpus(c: Corpus) -> dict:
    sess = c.sessions
    return {
        "sessions": len(sess),
        "groups": len({BY_ID[r["session_id"]].group for r in sess if r["session_id"] in BY_ID}),
        "participants": len({(r["session_id"], r["member"]) for r in c.members}),
        "unique_participants": len({
            (BY_ID[r["session_id"]].group, r["member"]) for r in c.members
            if r["session_id"] in BY_ID}),
        "events": None,
        "minutes": sum(_f(r, "minutes_on_task") for r in sess),
        "cost_usd": sum(_f(r, "llm_cost_usd") for r in sess),
        "arbitration_decisions": sum(_i(r, "arbitration_decisions") for r in sess),
        "silent_turns": sum(_i(r, "silent_turns") for r in sess),
        "learner_turns": len(c.icap),
        "claims": len(c.claims),
    }
