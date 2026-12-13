"""Policy is selected on calibration only. Evidence is computed once on evaluation."""

from __future__ import annotations
from collections import Counter, defaultdict
from math import sqrt, log
from statistics import fmean, variance
from .contracts import METRICS

ALL = None
LABELS = ("correct", "wrong", "review")


def outcome(pred, score, truth, t):
    return "review" if score < t else ("correct" if pred == truth else "wrong")


def group_rates(rows, ta, tb):
    # Per-group vector for baseline wrong/review and candidate wrong/review.
    groups = defaultdict(lambda: [0, 0, 0, 0, 0])
    for r in rows:
        v = groups[r.group]
        a = outcome(r.a, r.a_score, r.truth, ta)
        b = outcome(r.b, r.b_score, r.truth, tb)
        v[0] += 1
        v[1] += a == "wrong"
        v[2] += a == "review"
        v[3] += b == "wrong"
        v[4] += b == "review"
    return [tuple(n / v[0] for n in v[1:]) for v in groups.values()]


def parts(rows, required):
    by = defaultdict(list)
    for r in rows:
        by[r.segment].append(r)
    return [(ALL, rows)] + [(s, by[s]) for s in required]


def interval(values, low, high, log_term):
    n = len(values)
    if n < 2:
        return (low, high)
    v = variance(values)
    radius = sqrt(2 * v * log_term / n) + 7 * (high - low) * log_term / (3 * (n - 1))
    mean = fmean(values)
    return max(low, mean - radius), min(high, mean + radius)


def observation(v, c):
    aw, ar, bw, br = v
    fee = c["challenger_fee"] - c["baseline_fee"]
    return (
        (fee + (bw - aw) * c["wrong"] + (br - ar) * c["review"]) * 100,
        bw * 100,
        br * 100,
    )


def values_for(vectors, c):
    obs = [observation(v, c) for v in vectors]
    return list(zip(*obs)) if obs else [(), (), ()]


def choose(rows, p):
    groups = parts(rows, p["required_slices"])
    c = p["costs"]
    limits = p["limits"]
    choices = []
    for t in p["threshold_grid"]:
        obj = None
        peak = 0.0
        sufficient = True
        for s, part in groups:
            vs = group_rates(part, p["baseline_threshold"], t)
            if len(vs) < p["minimum_groups"]:
                sufficient = False
            if not vs:
                continue
            delta, wrong, review = (fmean(x) for x in values_for(vs, c))
            if s is None:
                obj = delta
            peak = max(
                peak, wrong - limits["error_per_100"], review - limits["review_per_100"]
            )
        choices.append(
            {
                "threshold": t,
                "delta_cost_per_100": obj,
                "max_operational_excess": peak,
                "sufficient": sufficient,
                "eligible": sufficient and peak <= 0,
            }
        )
    # If constraints cannot be met, keep the least-overage operating point for diagnosis.
    # Among feasible settings minimize estimated cost then choose the lower threshold on ties.
    winner = min(
        choices,
        key=lambda a: (
            not a["eligible"],
            a["max_operational_excess"],
            float("inf") if a["delta_cost_per_100"] is None else a["delta_cost_per_100"],
            a["threshold"],
        ),
    )
    return winner, choices


def planning_n(values, lo, hi, cap, log_term, min_groups):
    # Approximation: use current variance and distance to the cap; NOT a power guarantee.
    n = len(values)
    if n < 2:
        return None
    center = fmean(values)
    target = abs(cap - center)
    if target < 1e-9:
        return None
    v = variance(values)

    def resolves(k):
        return (
            sqrt(2 * v * log_term / k) + 7 * (hi - lo) * log_term / (3 * (k - 1))
            < target
        )

    left = max(n + 1, min_groups)
    right = left
    while right <= 10_000_000 and not resolves(right):
        right *= 2
    if right > 10_000_000:
        return None
    while left < right:
        mid = (left + right) // 2
        if resolves(mid):
            right = mid
        else:
            left = mid + 1
    return left - n


def _classify_gate_bounds(values, low, high, cap, log_term, min_groups):
    n = len(values)
    lo, hi = interval(values, low, high, log_term)
    if n < min_groups:
        return lo, hi, "thin", min_groups - n
    if lo > cap:
        return lo, hi, "fail", None
    if hi <= cap:
        return lo, hi, "pass", None
    return lo, hi, "uncertain", planning_n(values, low, high, cap, log_term, min_groups)


def _summarize_population(scope, part, ta, tb, p, bounds, log_term):
    c = p["costs"]
    vs = group_rates(part, ta, tb)
    n = len(vs)
    vals = values_for(vs, c)
    gates = []
    for j, metric in enumerate(METRICS):
        series = vals[j]
        low, high = bounds[j]
        cap = p["limits"][metric]
        lo, hi, status, more = _classify_gate_bounds(
            series, low, high, cap, log_term, p["minimum_groups"]
        )
        gates.append(
            {
                "scope": scope,
                "metric": metric,
                "point": fmean(series) if series else None,
                "low": lo,
                "high": hi,
                "cap": cap,
                "groups": n,
                "status": status,
                "planning_additional_groups": more,
            }
        )
    if not vs:
        return gates, {"scope": scope, "rows": 0, "groups": 0}, vs
    aw, ar, bw, br = (100 * fmean(x) for x in zip(*vs))
    summary = {
        "scope": scope,
        "rows": len(part),
        "groups": n,
        "base_wrong": aw,
        "base_review": ar,
        "cand_wrong": bw,
        "cand_review": br,
        "base_cost": c["baseline_fee"] * 100 + aw * c["wrong"] + ar * c["review"],
        "cand_cost": c["challenger_fee"] * 100 + bw * c["wrong"] + br * c["review"],
    }
    return gates, summary, vs


def _classify_release(win, gates):
    reason = None
    if not win["sufficient"]:
        reason = "The calibration split lacks enough independent groups for a required population."
    elif not win["eligible"]:
        reason = "No calibration threshold satisfied the agreed error and review limits."

    has_fail = any(g["status"] == "fail" for g in gates)
    if has_fail or (reason and win["sufficient"]):
        return "HOLD", reason
    if reason or any(g["status"] in ("uncertain", "thin") for g in gates):
        return "MORE_EVIDENCE", reason
    return "CANARY", None


def _record_new_error(r, a, b, changes, traces):
    if b != "wrong" or a == "wrong":
        return
    key = (r.segment, r.truth, r.b)
    changes[key] += 1
    if key in traces:
        return
    traces[key] = {
        "case_id": r.case,
        "group_id": r.group,
        "slice": r.segment,
        "truth": r.truth,
        "baseline": r.a,
        "challenger": r.b,
        "baseline_score": r.a_score,
        "challenger_score": r.b_score,
        "baseline_action": a,
        "challenger_action": b,
    }


def _collect_eval_traces(test, ta, tb, c):
    ledger = []
    transitions = Counter()
    raw_right = [0, 0]
    changes = Counter()
    traces = {}
    loss = {"correct": 0, "wrong": c["wrong"], "review": c["review"]}
    fee_delta = c["challenger_fee"] - c["baseline_fee"]

    for r in sorted(test, key=lambda x: x.case):
        a = outcome(r.a, r.a_score, r.truth, ta)
        b = outcome(r.b, r.b_score, r.truth, tb)
        transitions[(a, b)] += 1
        raw_right[0] += r.a == r.truth
        raw_right[1] += r.b == r.truth
        _record_new_error(r, a, b, changes, traces)
        if (a, r.a) != (b, r.b):
            ledger.append(
                [
                    r.case,
                    r.group,
                    r.segment,
                    r.truth,
                    r.a,
                    r.b,
                    a,
                    b,
                    r.a_score,
                    r.b_score,
                    round(loss[b] - loss[a] + fee_delta, 9),
                ]
            )
    return ledger, transitions, raw_right, changes, traces


def analyze(rows, p, sealed=None):
    dev = [r for r in rows if r.split == "calibration"]
    test = [r for r in rows if r.split == "evaluation"]
    if sealed is None:
        win, choices = choose(dev, p)
        calibration_counts = {"rows": len(dev), "groups": len({r.group for r in dev})}
    else:
        win, choices = sealed["winner"], sealed["choices"]
        calibration_counts = {
            "rows": len(sealed["case_keys"]),
            "groups": len(sealed["group_keys"]),
        }

    tb = win["threshold"]
    ta = p["baseline_threshold"]
    c = p["costs"]
    count = 3 * (1 + len(p["required_slices"]))
    # Two one-sided bounds per gate; union bound across all predeclared gates.
    lt = log(4 * count / (1 - p["confidence"]))
    mx = max(c["wrong"], c["review"])
    fee = c["challenger_fee"] - c["baseline_fee"]
    bounds = [((fee - mx) * 100, (fee + mx) * 100), (0, 100), (0, 100)]

    gates = []
    summaries = []
    rate_global = ()
    for s, part in parts(test, p["required_slices"]):
        pop_gates, pop_summary, vs = _summarize_population(
            s, part, ta, tb, p, bounds, lt
        )
        if s is None:
            rate_global = vs
        gates.extend(pop_gates)
        summaries.append(pop_summary)

    decision, reason = _classify_release(win, gates)
    sensitivity = [
        {
            "wrong_cost": c["wrong"] * multiplier,
            "delta_per_100": (
                fmean([observation(v, {**c, "wrong": c["wrong"] * multiplier})[0] for v in rate_global])
                if rate_global
                else None
            ),
        }
        for multiplier in (0.5, 1.0, 2.0)
    ]
    ledger, transitions, raw_right, changes, traces = _collect_eval_traces(
        test, ta, tb, c
    )
    ranked_changes = sorted(changes.items(), key=lambda x: (-x[1], x[0]))

    report = {
        "schema_version": 1,
        "policy": p,
        "decision": decision,
        "calibration_reason": reason,
        "thresholds": {"baseline": ta, "challenger": tb},
        "calibration_grid": choices,
        "split_counts": {
            "calibration": calibration_counts,
            "evaluation": {"rows": len(test), "groups": len(rate_global)},
        },
        "gates": gates,
        "summaries": summaries,
        "sensitivity": sensitivity,
        "new_errors": [
            {"slice": s, "truth": y, "classified_as": b, "rows": n}
            for (s, y, b), n in ranked_changes[:12]
        ],
        "paired_failure_traces": [traces[k] for k, _ in ranked_changes[:3]],
        "transitions": {a: {b: transitions[(a, b)] for b in LABELS} for a in LABELS},
        "unthresholded_row_accuracy": {
            "baseline": raw_right[0] / len(test) if test else None,
            "challenger": raw_right[1] / len(test) if test else None,
        },
        "changed_rows": len(ledger),
        "not_gated_slices": sorted(
            {r.segment for r in test} - set(p["required_slices"])
        ),
    }
    return report, ledger
