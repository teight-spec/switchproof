"""Paired attempt and label contracts, incremental group bounds, and scope diagnostics."""

from __future__ import annotations
import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from collections import Counter, defaultdict
import gzip
from io import StringIO
from math import isfinite, log, sqrt
import re
from statistics import fmean
import zlib
from .contracts import (
    MAX_BYTES,
    MAX_ROWS,
    Invalid,
    dump,
    keys,
    number,
    policy_from,
    read_limited,
    safe_text,
    sha,
)

ID = re.compile(r"[a-z][a-z0-9-]{0,30}\Z")
ISO = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
ATTEMPT_FIELDS = tuple(
    "case_id,group_id,slice,at,baseline_revision,challenger_revision,baseline_status,baseline_ms,baseline,baseline_score,challenger_status,challenger_ms,challenger,challenger_score".split(
        ","
    )
)
LABEL_FIELDS = ("case_id", "truth", "labeled_at")
GATES = (
    "wrong_per_100",
    "review_per_100",
    "extra_cost_per_100",
    "late_or_failed_per_100",
    "missing_label_per_100",
)
PLAN_KEYS = (
    "schema_version",
    "campaign",
    "revision",
    "owner_role",
    "baseline_revision",
    "challenger_revision",
    "rollback_ref",
    "evidence_origin",
    "deadline_ms",
    "service_breach_per_100",
    "label_missing_per_100",
    "mix_alert_tv",
    "windows",
    "policy",
)


def canonical_time(value, role):
    if not isinstance(value, str) or not ISO.fullmatch(value):
        raise Invalid(f"{role}: use YYYY-MM-DDTHH:MM:SSZ in UTC")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as e:
        raise Invalid(f"{role}: invalid UTC time") from e


def wall_check(plan, stamp, *, before=False):
    """Only an operator convenience; no claim of an independent clock."""
    if plan["evidence_origin"] == "shadow":
        now = datetime.now(timezone.utc)
        at = canonical_time(stamp, "planned time")
        if (now >= at) if before else (now < at):
            raise Invalid(
                "shadow captures must follow the frozen UTC schedule; use replay for historical evidence"
            )


def checked_plan(obj):
    keys(obj, PLAN_KEYS, "campaign plan")
    if type(obj["schema_version"]) is not int or obj["schema_version"] != 2:
        raise Invalid("campaign schema_version must be 2")
    if type(obj["revision"]) is not int or not 1 <= obj["revision"] <= 9999:
        raise Invalid("campaign revision must be an integer 1–9999")
    for name in (
        "campaign",
        "owner_role",
        "baseline_revision",
        "challenger_revision",
        "rollback_ref",
    ):
        safe_text(obj[name], name, 100)
    if (
        obj["baseline_revision"] != obj["rollback_ref"]
        or obj["baseline_revision"] == obj["challenger_revision"]
    ):
        raise Invalid(
            "rollback_ref must name the exact incumbent revision; model revisions must differ"
        )
    if obj["evidence_origin"] not in ("shadow", "replay", "synthetic"):
        raise Invalid("evidence_origin must be shadow, replay, or synthetic")
    number(obj["deadline_ms"], "deadline_ms", 0.001, 600000)
    number(obj["service_breach_per_100"], "service_breach_per_100", 0, 100)
    number(obj["label_missing_per_100"], "label_missing_per_100", 0, 100)
    number(obj["mix_alert_tv"], "mix_alert_tv", 0, 1)
    policy_from(dump(obj["policy"]))
    if not obj["policy"]["required_slices"]:
        raise Invalid("declare at least one supported scope before opening a docket")
    windows = obj["windows"]
    if not isinstance(windows, list) or not 2 <= len(windows) <= 8:
        raise Invalid("predeclare 2–8 windows")
    prev_end = ""
    prev_cutoff = ""
    names = set()
    for w in windows:
        keys(w, ("name", "start", "end", "cutoff"), "window")
        if (
            not isinstance(w["name"], str)
            or not ID.fullmatch(w["name"])
            or w["name"] in names
        ):
            raise Invalid("window names must be distinct lowercase file-safe slugs")
        names.add(w["name"])
        for k in ("start", "end", "cutoff"):
            canonical_time(w[k], k)
        if not w["start"] < w["end"] <= w["cutoff"] or w["start"] < prev_end:
            raise Invalid(
                "windows must be ordered and non-overlapping, with the label cutoff at or after window end"
            )
        if obj["evidence_origin"] == "shadow" and (
            w["end"] == w["cutoff"] or w["start"] < prev_cutoff
        ):
            raise Invalid(
                "shadow plans require a capture interval before cutoff, with each new window starting at or after the previous cutoff"
            )
        prev_end = w["end"]
        prev_cutoff = w["cutoff"]
    return obj


def fingerprint(kind, value):
    return sha(("switchproof-docket-v2:" + kind + "\0" + value).encode())


def read_table(path, fields):
    """Keep bounded bytes for hashing; stream decoded CSV records."""
    try:
        if path.suffix.lower() == ".gz":
            with gzip.open(path, "rb") as io:
                raw = io.read(MAX_BYTES + 1)
        else:
            raw = read_limited(path, MAX_BYTES)
        if len(raw) > MAX_BYTES:
            raise Invalid("expanded CSV exceeds 32 MiB")
        reader = csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        if tuple(next(reader, ())) != fields:
            raise Invalid("CSV header must be " + ",".join(fields))
        digest = sha(raw)
        del raw
        yield digest
        for i, row in enumerate(reader, 2):
            if i > MAX_ROWS + 1:
                raise Invalid("input exceeds 100,000 rows")
            if len(row) != len(fields):
                raise Invalid(f"row {i}: expected {len(fields)} fields")
            yield i, row
    except (UnicodeError, csv.Error, EOFError, gzip.BadGzipFile, zlib.error) as e:
        raise Invalid("invalid CSV encoding, syntax, or gzip stream") from e


@dataclass(frozen=True, slots=True)
class ModelResult:
    status: str
    ms: float | None
    label: str
    score: float


@dataclass(frozen=True, slots=True)
class Attempt:
    case: str
    group: str
    segment: str
    at: str
    baseline: ModelResult
    challenger: ModelResult


def parsed_float(s, i, name, lo, hi):
    try:
        x = float(s)
    except ValueError as e:
        raise Invalid(f"row {i}: invalid {name}") from e
    if not isfinite(x) or not lo <= x <= hi:
        raise Invalid(f"row {i}: {name} outside [{lo}, {hi}]")
    return x


def result(status, ms, label, score, i):
    if status == "missing":
        if ms or label or score:
            raise Invalid(
                f"row {i}: missing receipt must have empty latency, label and score"
            )
        return ModelResult(status, None, "", 0.0)
    if status not in ("ok", "timeout", "error"):
        raise Invalid(f"row {i}: status must be ok, timeout, error, or missing")
    elapsed = parsed_float(ms, i, "elapsed ms", 0, 600000)
    if status != "ok":
        if label or score:
            raise Invalid(f"row {i}: timeout/error must have empty label and score")
        return ModelResult(status, elapsed, "", 0.0)
    return ModelResult(
        status,
        elapsed,
        safe_text(label, f"row {i} label"),
        parsed_float(score, i, "confidence score", 0, 1),
    )


def import_attempts(path, plan, window):
    gen = read_table(path, ATTEMPT_FIELDS)
    digest = next(gen)
    rows = {}
    segments = set()
    observed_times = {}
    for i, (case, group, seg, at, av, bv, *parts) in gen:
        safe_text(case, f"row {i} case_id")
        safe_text(group, f"row {i} group_id")
        safe_text(seg, f"row {i} slice", 48)
        segments.add(seg)
        if len(segments) > 128:
            raise Invalid("at most 128 incoming scopes are allowed")
        if case in rows:
            raise Invalid(f"row {i}: duplicate case ID")
        if at not in observed_times:
            observed_times[at] = canonical_time(at, "attempt timestamp")
        if not window["start"] <= at < window["end"]:
            raise Invalid(f"row {i}: timestamp outside the frozen capture window")
        if av != plan["baseline_revision"] or bv != plan["challenger_revision"]:
            raise Invalid(f"row {i}: version columns do not match frozen campaign")
        rows[case] = Attempt(
            case, group, seg, at, result(*parts[:4], i), result(*parts[4:], i)
        )
    if not rows:
        raise Invalid("capture requires at least one attempted paired case")
    return rows, digest


def import_labels(path, attempts, cutoff):
    gen = read_table(path, LABEL_FIELDS)
    digest = next(gen)
    good = {}
    seen = set()
    late = 0
    cache = set()
    for i, (case, truth, at) in gen:
        if case in seen:
            raise Invalid(f"row {i}: duplicate label case")
        if case not in attempts:
            raise Invalid(f"row {i}: label does not match a captured case")
        seen.add(case)
        if at not in cache:
            canonical_time(at, "labeled_at")
            cache.add(at)
        if at < attempts[case].at:
            raise Invalid(f"row {i}: label timestamp predates its attempt")
        safe_text(truth, f"row {i} truth")
        if at > cutoff:
            late += 1
        else:
            good[case] = truth
    return good, late, digest


def actions(x, launch, frozen_threshold):
    deadline = launch["deadline_ms"]
    a = x.baseline
    b = x.challenger
    svc_a = a.status != "ok" or a.ms > deadline
    svc_b = b.status != "ok" or b.ms > deadline
    return (
        None if svc_a or a.score < launch["policy"]["baseline_threshold"] else a.label,
        None if svc_b or b.score < frozen_threshold else b.label,
        svc_a,
        svc_b,
    )


def loss_range(a, b, truth, cost):
    """Tight row-wise range for paired classification loss on the same unknown truth."""
    w = cost["wrong"]
    rev = cost["review"]
    fee = cost["challenger_fee"] - cost["baseline_fee"]
    if truth is not None:
        a_cost = rev if a is None else w * (a != truth)
        b_cost = rev if b is None else w * (b != truth)
        d = fee + b_cost - a_cost
        return (float(b is not None and b != truth),) * 2 + (d, d)
    if a == b:
        return 0.0, float(b is not None), fee, fee
    if a is None:
        return 0.0, 1.0, fee - rev, fee + w - rev
    if b is None:
        return 0.0, 0.0, fee + rev - w, fee + rev
    return 0.0, 1.0, fee - w, fee + w


def mix_for(items):
    """For each independent source, distribute one unit across its representations."""
    counts = defaultdict(Counter)
    for item in items:
        counts[item.group][item.segment] += 1
    mass = defaultdict(float)
    for counts_g in counts.values():
        n = sum(counts_g.values())
        for s, v in counts_g.items():
            mass[s] += v / n
    return {s: v / len(counts) for s, v in sorted(mass.items())}


def capture_preview(rows, launch, frozen, cal_mix):
    n = len(rows)
    unique = len({r.group for r in rows.values()}) == n
    per_group = defaultdict(lambda: [0, 0, 0]) if not unique else None
    amounts = [0, 0]
    counts = Counter()
    b_errors = Counter()
    for x in rows.values():
        _, _, sa, sb = actions(x, launch, frozen)
        if per_group is not None:
            a = per_group[x.group]
            a[0] += 1
            a[1] += sa
            a[2] += sb
        else:
            amounts[0] += sa
            amounts[1] += sb
        counts[x.segment] += 1
        if sb:
            b_errors[
                x.challenger.status if x.challenger.status != "ok" else "late"
            ] += 1
    if unique:
        mix = {s: counts[s] / n for s in sorted(counts)}
        stat_a, stat_b = (100 * v / n for v in amounts)
    else:
        mix = mix_for(rows.values())
        stat_a, stat_b = (
            100 * fmean(a[j] / a[0] for a in per_group.values()) for j in (1, 2)
        )
    segments = set(mix) | set(cal_mix)
    tv = 0.5 * sum(abs(mix.get(s, 0) - cal_mix.get(s, 0)) for s in sorted(segments))
    return {
        "attempts": len(rows),
        "groups": n if unique else len(per_group),
        "slice_rows": dict(sorted(counts.items())),
        "challenger_service_failures": dict(sorted(b_errors.items())),
        "reference_mix": cal_mix,
        "seen_mix": mix,
        "mix_tv": tv,
        "mix_warning": tv > launch["mix_alert_tv"],
        "novel_scopes": sorted(set(counts) - set(launch["policy"]["required_slices"])),
        "baseline_service_per_100": stat_a,
        "challenger_service_per_100": stat_b,
    }


class Moments:
    """Welford accumulation avoids storing five pairs of full population arrays."""

    def __init__(self):
        self.n = 0
        self.mean = 0.0
        self.m2 = 0.0

    def add(self, x):
        self.n += 1
        delta = x - self.mean
        self.mean += delta / self.n
        self.m2 += delta * (x - self.mean)

    def radius(self, span, t):
        if self.n < 2:
            return span
        return sqrt(
            2 * max(0.0, self.m2) / (self.n - 1) * t / self.n
        ) + 7 * span * t / (3 * (self.n - 1))


class PopulationMoments:
    """Accumulate equal-weighted source-group moments across declared scopes."""

    def __init__(self, scopes, width, unique_groups):
        self._width = width
        self._unique = unique_groups
        self._stats = {s: [Moments() for _ in range(width)] for s in scopes}
        self._grouped = None if unique_groups else {s: {} for s in scopes}

    def add(self, scope, group_id, values):
        if scope not in self._stats:
            return
        if self._unique:
            for stat, val in zip(self._stats[scope], values):
                stat.add(100 * val)
            return
        acc = self._grouped[scope].setdefault(group_id, [0.0] * (self._width + 1))
        for idx, val in enumerate(values):
            acc[idx] += val
        acc[self._width] += 1

    def finalize(self):
        if self._unique:
            return self._stats
        for scope, groups in self._grouped.items():
            target = self._stats[scope]
            for acc in groups.values():
                count = acc[self._width]
                for idx in range(self._width):
                    target[idx].add(acc[idx] * 100 / count)
        return self._stats


def _classify_moment_state(n, lower, upper, limit, min_groups):
    if n < min_groups:
        return "thin"
    if lower > limit:
        return "fail"
    if upper <= limit:
        return "pass"
    return "uncertain"


def window_summary(rows, truth, late, launch, frozen):
    p = launch["policy"]
    c = p["costs"]
    scopes = p["required_slices"]
    unique = len({r.group for r in rows.values()}) == len(rows)
    populations = PopulationMoments((None, *scopes), 10, unique)

    introduced = Counter()
    movement = Counter()
    for k, x in rows.items():
        a, b, _, sb = actions(x, launch, frozen)
        y = truth.get(k)
        wl, wh, cl, ch = loss_range(a, b, y, c)
        obs = (
            wl,
            wh,
            float(b is None),
            float(b is None),
            cl,
            ch,
            float(sb),
            float(sb),
            float(y is None),
            float(y is None),
        )
        populations.add(None, x.group, obs)
        populations.add(x.segment, x.group, obs)
        if y is None:
            continue
        qa = "review" if a is None else ("correct" if a == y else "wrong")
        qb = "review" if b is None else ("correct" if b == y else "wrong")
        movement[(qa, qb)] += 1
        if qb == "wrong" and qa != "wrong":
            introduced[(x.segment, y, b, qa)] += 1

    cap = dict(
        zip(
            GATES,
            (
                p["limits"]["error_per_100"],
                p["limits"]["review_per_100"],
                p["limits"]["delta_cost_per_100"],
                launch["service_breach_per_100"],
                launch["label_missing_per_100"],
            ),
        )
    )
    mx = max(c["wrong"], c["review"])
    fee = c["challenger_fee"] - c["baseline_fee"]
    ranges = [
        (0, 100),
        (0, 100),
        (100 * (fee - mx), 100 * (fee + mx)),
        (0, 100),
        (0, 100),
    ]
    penalty = log(
        4
        * len(GATES)
        * (1 + len(scopes))
        * len(launch["windows"])
        / (1 - p["confidence"])
    )
    gates = []
    for scope, stats in populations.finalize().items():
        n = stats[0].n
        for j, g in enumerate(GATES):
            a, b = stats[2 * j : 2 * j + 2]
            lo, hi = ranges[j]
            lower = max(lo, a.mean - a.radius(hi - lo, penalty)) if n >= 2 else lo
            upper = min(hi, b.mean + b.radius(hi - lo, penalty)) if n >= 2 else hi
            limit = cap[g]
            gates.append(
                {
                    "scope": scope,
                    "guardrail": g,
                    "groups": n,
                    "cap": limit,
                    "sample_low": a.mean if n else None,
                    "sample_high": b.mean if n else None,
                    "low": lower,
                    "high": upper,
                    "state": _classify_moment_state(
                        n, lower, upper, limit, p["minimum_groups"]
                    ),
                }
            )
    return {
        "attempts": len(rows),
        "observed_labels": len(truth),
        "late_labels": late,
        "gates": gates,
        "known_paired_movements": [
            {"baseline": a, "challenger": b, "rows": n}
            for (a, b), n in sorted(movement.items())
        ],
        "new_wrong_patterns": [
            {"scope": s, "expected": y, "routed_to": b, "before": a, "rows": n}
            for (s, y, b, a), n in sorted(
                introduced.items(), key=lambda x: (-x[1], x[0])
            )[:8]
        ],
    }
