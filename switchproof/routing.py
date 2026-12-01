"""Pinned comparative ticket routing and physical review-capacity accounting."""

from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import log
import csv
import io
from .contracts import (
    Invalid,
    MAX_ROWS,
    MAX_BYTES,
    dump,
    keys,
    number,
    parse_json,
    read_limited,
    safe_text,
    sha,
)
from .docket import literal_digest
from .shadow import Moments, loss_range, read_table, parsed_float, canonical_time
from .bundle import rounded

ROSTER = ("ticket_id", "group_id", "block", "review_team")
STAFF = ("block", "review_team", "available_minutes", "minutes_per_review")
RESULT_ACTION = ("ticket_id", "model_version", "decision", "route")
RESULT_SCORE = ("ticket_id", "model_version", "label", "score")
AUDIT = ("ticket_id", "audited_route")
SOURCE_FIELDS = ("ID", "Created at")
SOURCE_BY_TEAM = (*SOURCE_FIELDS, "Review team")
WORKLOAD_FIELDS = ("ID", "Workload event UTC")
TIME_FIELDS = {"ticket-creation": SOURCE_FIELDS, "workload-event": WORKLOAD_FIELDS}
SLOTS = ("block", "review_team", "start_utc", "end_utc")
PLAN = (
    "version",
    "study",
    "owner_role",
    "origin",
    "incumbent",
    "candidate",
    "routes",
    "risk",
    "cost",
)
LIMITS = (
    "wrong_per_100",
    "extra_cost_per_100",
    "missing_label_per_100",
    "missing_result_per_100",
    "minimum_groups",
    "confidence",
)
GATES = (
    "wrong_per_100",
    "extra_cost_per_100",
    "missing_label_per_100",
    "unavailable_incumbent_per_100",
    "unavailable_candidate_per_100",
)
STATE = ("STOP_CAPACITY", "STOP_QUALITY", "STOP_RESULTS", "AUDIT", "PILOT_REVIEW")


def check_policy(p):
    keys(p, PLAN, "routing plan")
    if type(p["version"]) is not int or p["version"] != 3:
        raise Invalid("ticket routing version must be 3")
    safe_text(p["study"], "study name", 80)
    safe_text(p["owner_role"], "review owner role", 60)
    if p["origin"] not in ("historical", "rehearsal"):
        raise Invalid("evidence origin must be historical or rehearsal")
    for key in ("incumbent", "candidate"):
        obj = p[key]
        keys(obj, ("version", "min_score"), key)
        safe_text(obj["version"], f"{key} version", 70)
        number(obj["min_score"], f"{key} threshold", 0, 1)
    if p["incumbent"]["version"] == p["candidate"]["version"]:
        raise Invalid("expected two distinct routing versions")
    routes = p["routes"]
    if not isinstance(routes, list) or not 2 <= len(routes) <= 40:
        raise Invalid("list 2–40 routing destinations")
    for name in routes:
        safe_text(name, "routing destination", 48)
    if len(set(routes)) != len(routes):
        raise Invalid("routing destinations must be distinct")
    risk = p["risk"]
    keys(risk, LIMITS, "risk caps")
    for k in ("wrong_per_100", "missing_label_per_100", "missing_result_per_100"):
        number(risk[k], k, 0, 100)
    number(risk["extra_cost_per_100"], "paired cost cap", -1e8, 1e8)
    number(risk["confidence"], "simultaneous confidence", 0.5, 0.9999)
    if (
        type(risk["minimum_groups"]) is not int
        or not 2 <= risk["minimum_groups"] <= MAX_ROWS
    ):
        raise Invalid("minimum_groups must be an integer 2–100,000")
    costs = p["cost"]
    keys(costs, ("wrong_route", "review", "unit"), "unit cost assumptions")
    safe_text(costs["unit"], "cost unit", 32)
    number(costs["wrong_route"], "wrong-route cost", 0.001, 100000)
    number(costs["review"], "review cost", 0, 100000)
    return p


def strict_int(x, what, maxval, minval=0):
    if isinstance(x, str) and x and x.isascii() and x.isdecimal() and len(x) <= 7:
        x = int(x)
    if type(x) is not int or not minval <= x <= maxval:
        raise Invalid(f"{what}: expected integer {minval}–{maxval}")
    return x


def staff_entries(items):
    if not isinstance(items, list) or not 1 <= len(items) <= 480:
        raise Invalid("staffing must have 1–480 desk/block rows")
    lookup = {}
    for item in items:
        keys(item, STAFF, "staffing row")
        b = safe_text(item["block"], "staffing block", 48)
        s = safe_text(item["review_team"], "review team", 48)
        if (b, s) in lookup:
            raise Invalid("duplicate staffing desk/block")
        avail = strict_int(item["available_minutes"], "net minutes available", 100000)
        minutes = strict_int(
            item["minutes_per_review"], "minutes per manual review", 480, 1
        )
        lookup[(b, s)] = (avail, minutes)
    if len(set(s for _, s in lookup)) > 12:
        raise Invalid("choose up to twelve staffed teams in one review")
    return lookup


def staff_table(path):
    gen = read_table(path, STAFF)
    dig = next(gen)
    items = []
    for _, row in gen:
        if len(items) == 480:
            raise Invalid("use at most 480 staffing rows")
        items.append(dict(zip(STAFF, row)))
    lookup = staff_entries(items)
    normalized = [
        dict(zip(STAFF, (b, s, n, m))) for (b, s), (n, m) in sorted(lookup.items())
    ]
    return normalized, dig


@dataclass(frozen=True, slots=True)
class Ticket:
    key: str
    group: str
    block: str
    team: str


@dataclass(frozen=True, slots=True)
class Route:
    mode: str
    target: str | None


MISSING = Route("absent", None)


def require_staff_slot(ticket, staff, row):
    if (ticket.block, ticket.team) not in staff:
        raise Invalid(f"ticket row {row}: no planned staffing row for this desk/block")


def roster(path, staff):
    gen = read_table(path, ROSTER)
    dig = next(gen)
    data = {}
    for i, (key, g, b, s) in gen:
        for v, label, limit in (
            (key, "ticket ID", 100),
            (g, "source group", 100),
            (b, "staffing block", 48),
            (s, "review team", 48),
        ):
            safe_text(v, f"ticket row {i} {label}", limit)
        if key in data:
            raise Invalid(f"ticket row {i}: duplicate attempted ticket ID")
        ticket = Ticket(key, g, b, s)
        if staff is not None:
            require_staff_slot(ticket, staff, i)
        data[key] = ticket
    if not data:
        raise Invalid("attempt roster is empty")
    return data, dig


def csv_head(path):
    import gzip
    import zlib

    try:
        if path.suffix.lower() == ".gz":
            with gzip.open(path, "rb") as stream:
                head = stream.readline(4097)
        else:
            with path.open("rb") as stream:
                head = stream.readline(4097)
        if len(head) > 4096:
            raise Invalid("projection header exceeds its limit")
        fields = tuple(next(csv.reader([head.decode("utf-8-sig")]), ()))
    except (UnicodeError, csv.Error, EOFError, gzip.BadGzipFile, zlib.error) as e:
        raise Invalid("projection header is not valid UTF-8 CSV") from e
    return fields


def result_shape(path):
    fields = csv_head(path)
    if fields not in (RESULT_ACTION, RESULT_SCORE):
        raise Invalid(
            "prediction file must be ticket_id,model_version,decision,route or ticket_id,model_version,label,score; remove text and private fields"
        )
    return fields


def results(path, data, cfg, allowed):
    # Intake can check independent fields while a broken prerequisite is being fixed.
    # Only a result with its roster, policy and allowed labels is eligible to freeze.
    fields = result_shape(path)
    gen = read_table(path, fields)
    dig = next(gen)
    out = {}
    scored = fields == RESULT_SCORE
    for i, (key, version, x, v) in gen:
        if data is None:
            safe_text(key, f"result row {i} ticket ID")
        elif key not in data:
            raise Invalid(f"result row {i}: ticket ID not in the attempted roster")
        if key in out:
            raise Invalid(
                f"result row {i}: duplicate result; resolve retries before comparison"
            )
        if cfg is None:
            safe_text(version, f"result row {i} model version", 70)
        elif version != cfg["version"]:
            raise Invalid(f"result row {i}: model version differs from frozen policy")
        if scored:
            if allowed is None:
                safe_text(x, f"result row {i} route label", 48)
            elif x not in allowed:
                raise Invalid(f"result row {i}: route label is not allowed")
            score = parsed_float(v, i, "score", 0, 1)
            if cfg is None:
                out[key] = Route("unchecked_threshold", None)
            elif score >= cfg["min_score"]:
                out[key] = Route("auto", x)
            else:
                out[key] = Route("review", None)
        else:
            if x not in ("auto", "review", "error"):
                raise Invalid(f"result row {i}: decision must be auto, review or error")
            if x == "auto" and allowed is None:
                safe_text(v, f"result row {i} automatic route", 48)
            elif (x == "auto" and v not in allowed) or (x != "auto" and v):
                raise Invalid(
                    f"result row {i}: an automatic route needs a declared label; review/error must not have one"
                )
            out[key] = Route(x, v if x == "auto" else None)
    return out, dig


def audits(paths, data, allowed):
    if paths is None or paths == []:
        return {}, None
    from pathlib import Path

    if isinstance(paths, Path):
        paths = [paths]
    if not 1 <= len(paths) <= 8:
        raise Invalid("use no more than eight audit exports in one review")
    out = {}
    digests = []
    for path in paths:
        gen = read_table(path, AUDIT)
        digests.append(next(gen))
        seen = set()
        for i, (key, gold) in gen:
            if key not in data or key in seen:
                raise Invalid(
                    f"audit row {i}: unknown or duplicate ticket ID within one file"
                )
            if gold and gold not in allowed:
                raise Invalid(f"audit row {i}: unknown audited destination")
            seen.add(key)
            if gold:
                if key in out and out[key] != gold:
                    raise Invalid(
                        f"audit row {i}: conflicting nonblank decisions across audit exports"
                    )
                out[key] = gold  # blank follow-up rows never erase prior evidence
    return out, sorted(set(digests))


def inputs(plan, staff, tickets, incumbent, candidate):
    r, rd = roster(tickets, staff)
    allowed = set(plan["routes"])
    a, ad = results(incumbent, r, plan["incumbent"], allowed)
    b, bd = results(candidate, r, plan["candidate"], allowed)
    return r, a, b, dict(tickets=rd, incumbent=ad, candidate=bd)


def read_plan(path):
    return check_policy(parse_json(read_limited(path, 32768)))


def prepared(plan, staff, sd, r, a, b, source):
    return {
        "kind": "switchproof.routing-lock",
        "schema_version": 3,
        "plan": plan,
        "staffing": staff,
        "inputs": dict(source, staffing=sd, policy=sha(dump(plan))),
        "tally": {
            "attempts": len(r),
            "incumbent_receipts": len(a),
            "candidate_receipts": len(b),
        },
    }


def read_prep(plan_path, staff_path, tickets, incumbent, candidate):
    plan = read_plan(plan_path)
    staff, sd = staff_table(staff_path)
    r, a, b, source = inputs(plan, staff_entries(staff), tickets, incumbent, candidate)
    return prepared(plan, staff, sd, r, a, b, source)


def create_lock(plan_path, staff_path, tickets, incumbent, candidate):
    return dump(read_prep(plan_path, staff_path, tickets, incumbent, candidate))


def verified(raw, expected):
    literal_digest(expected, "routing lock")
    if len(raw) > 262144 or sha(raw) != expected:
        raise Invalid("lock differs from the externally recorded plan digest")
    lock = parse_json(raw)
    keys(
        lock,
        ("kind", "schema_version", "plan", "staffing", "inputs", "tally"),
        "routing lock",
    )
    if (
        lock["kind"] != "switchproof.routing-lock"
        or type(lock["schema_version"]) is not int
        or lock["schema_version"] != 3
    ):
        raise Invalid("unknown ticket routing lock format")
    check_policy(lock["plan"])
    staff = staff_entries(lock["staffing"])
    keys(
        lock["inputs"],
        ("tickets", "incumbent", "candidate", "staffing", "policy"),
        "frozen input digests",
    )
    for d in lock["inputs"].values():
        literal_digest(d, "prepared inputs")
    if sha(dump(lock["plan"])) != lock["inputs"]["policy"]:
        raise Invalid("policy digest differs inside this lock")
    tally = lock["tally"]
    keys(
        tally,
        ("attempts", "incumbent_receipts", "candidate_receipts"),
        "capture counts",
    )
    n = strict_int(tally["attempts"], "attempts", MAX_ROWS, 1)
    for k in ("incumbent_receipts", "candidate_receipts"):
        strict_int(tally[k], k, n)
    return lock, staff


def cost_limits(plan):
    c = plan["cost"]
    return {
        "wrong": c["wrong_route"],
        "review": c["review"],
        "baseline_fee": 0.0,
        "challenger_fee": 0.0,
    }


def to_csv(header, rows):
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue().encode()


def classify_review(loads, gates, audited):
    if any(x["candidate_excess_minutes"] > 0 for x in loads):
        return "STOP_CAPACITY"
    if any(
        g["status"] == "fail" and g["metric"] == "unavailable_candidate_per_100"
        for g in gates
    ):
        return "STOP_RESULTS"
    if any(
        g["status"] == "fail" and g["metric"] in ("wrong_per_100", "extra_cost_per_100")
        for g in gates
    ):
        return "STOP_QUALITY"
    if not audited or any(g["status"] != "pass" for g in gates):
        return "AUDIT"
    return "PILOT_REVIEW"


def _bounds(plan, scope, stats, n_scopes):
    p = plan["risk"]
    cost = cost_limits(plan)
    max_c = 100 * max(cost["wrong"], cost["review"])
    span = [(0, 100), (-max_c, max_c), (0, 100), (0, 100), (0, 100)]
    caps = [
        p["wrong_per_100"],
        p["extra_cost_per_100"],
        p["missing_label_per_100"],
        p["missing_result_per_100"],
        p["missing_result_per_100"],
    ]
    penalty = log(4 * len(GATES) * n_scopes / (1 - p["confidence"]))
    for j, k in enumerate(GATES):
        a, b = stats[2 * j : 2 * j + 2]
        n = a.n
        lo, hi = span[j]
        cap = caps[j]
        ll = max(lo, a.mean - a.radius(hi - lo, penalty)) if n >= 2 else lo
        hh = min(hi, b.mean + b.radius(hi - lo, penalty)) if n >= 2 else hi
        status = (
            "thin"
            if n < p["minimum_groups"]
            else ("fail" if ll > cap else "pass" if hh <= cap else "uncertain")
        )
        yield dict(
            scope=scope,
            metric=k,
            groups=n,
            low=ll,
            high=hh,
            cap=cap,
            observed_low=a.mean if n else None,
            observed_high=b.mean if n else None,
            status=status,
        )


def assess_rows(plan, staff, r, aa, bb, truth):
    c = cost_limits(plan)
    physical = {k: [0, 0, 0, 0, 0] for k in staff}
    scopes = [None, *sorted({g for _, g in staff})]
    unique = len({item.group for item in r.values()}) == len(r)
    stats = {s: [Moments() for _ in range(10)] for s in scopes}
    grouped = {s: {} for s in scopes} if not unique else None
    changed_errors = Counter()
    states = Counter()
    known_wrong = Counter()
    unknown_auto = Counter()
    todo = []
    paired = []
    for k, ticket in r.items():
        a, b = aa.get(k, MISSING), bb.get(k, MISSING)
        y = truth.get(k)
        ar, br = a.target is None, b.target is None
        ua, ub = a.mode in ("error", "absent"), b.mode in ("error", "absent")
        group = physical[(ticket.block, ticket.team)]
        group[0] += 1
        group[1] += ar
        group[2] += br
        group[3] += ua
        group[4] += ub
        states.update([("baseline", a.mode), ("candidate", b.mode)])
        for m, route in (("baseline", a), ("candidate", b)):
            if route.target is not None:
                if y is None:
                    unknown_auto[m] += 1
                elif route.target != y:
                    known_wrong[m] += 1
        wl, wh, cl, ch = loss_range(a.target, b.target, y, c)
        v = (
            wl,
            wh,
            cl,
            ch,
            float(y is None),
            float(y is None),
            float(ua),
            float(ua),
            float(ub),
            float(ub),
        )
        for scope in (None, ticket.team):
            if unique:
                for m, obs in zip(stats[scope], v):
                    m.add(100 * obs)
            else:
                g = grouped[scope].setdefault(ticket.group, [0.0] * 11)
                for j, obs in enumerate(v):
                    g[j] += obs
                g[10] += 1
        if y is None:
            # Can shrink paired/candidate error uncertainty; does not reveal model output to adjudicator.
            priority = max(0.0, ch - cl) + c["wrong"] * (wh - wl)
            todo.append((-priority, k))
        elif not br and b.target != y and (ar or a.target == y):
            changed_errors[(ticket.team, y, b.target)] += 1
            paired.append(
                (k, ticket.block, ticket.team, y, a.mode, a.target or "", b.target)
            )
    if grouped is not None:
        for scope, v in grouped.items():
            for g in v.values():
                for j, s in enumerate(stats[scope]):
                    s.add(100 * g[j] / g[10])
    gates = [g for s in scopes for g in _bounds(plan, s, stats[s], len(scopes))]
    loads = []
    for (block, team), (avail, one) in sorted(staff.items()):
        n, a, b, missing_a, missing_b = physical[(block, team)]
        loads.append(
            {
                "block": block,
                "team": team,
                "attempts": n,
                "net_minutes": avail,
                "minutes_each": one,
                "baseline_reviews": a,
                "candidate_reviews": b,
                "baseline_minutes": a * one,
                "candidate_minutes": b * one,
                "baseline_unavailable": missing_a,
                "candidate_unavailable": missing_b,
                "candidate_excess_minutes": max(0, b * one - avail),
                "baseline_excess_minutes": max(0, a * one - avail),
                "candidate_review_slots": avail // one,
            }
        )
    out = {
        "decision": classify_review(loads, gates, len(truth)),
        "support": {
            "attempts": len(r),
            "source_groups": stats[None][0].n,
            "audited": len(truth),
            "unknown": len(r) - len(truth),
        },
        "gates": gates,
        "load": loads,
        "model_actions": {
            model: {
                key: states[(model, key)]
                for key in ("auto", "review", "error", "absent")
            }
            for model in ("baseline", "candidate")
        },
        "wrong_counts": {
            m: {
                "confirmed": known_wrong[m],
                "possible_max": known_wrong[m] + unknown_auto[m],
            }
            for m in ("baseline", "candidate")
        },
        "new_wrong_patterns": [
            dict(team=s, expected=y, candidate=b, tickets=n)
            for (s, y, b), n in sorted(
                changed_errors.items(), key=lambda kv: (-kv[1], kv[0])
            )[:12]
        ],
        "new_known_wrong_count": sum(changed_errors.values()),
    }
    # Plan-stable policy comparison; worksheets are kept separate from share-safe reports.
    return (
        rounded(out),
        to_csv(AUDIT, ((k, "") for _, k in sorted(todo))),
        to_csv(
            (
                "ticket_id",
                "block",
                "review_team",
                "audited_route",
                "incumbent_decision",
                "incumbent_route",
                "candidate_wrong_route",
            ),
            sorted(paired),
        ),
    )


def assess(raw, expected, tickets, incumbent, candidate, labels=None):
    lock, staff = verified(raw, expected)
    p = lock["plan"]
    r, a, b, source = inputs(p, staff, tickets, incumbent, candidate)
    if any(v != lock["inputs"][k] for k, v in source.items()):
        raise Invalid("attempt roster or model exports changed after freeze")
    if lock["tally"] != {
        "attempts": len(r),
        "incumbent_receipts": len(a),
        "candidate_receipts": len(b),
    }:
        raise Invalid("frozen counts do not match the original inputs")
    y, yd = audits(labels, r, set(p["routes"]))
    out, audit, paired = assess_rows(p, staff, r, a, b, y)
    out.update(
        kind="switchproof.routing-decision",
        schema_version=3,
        plan=p,
        lock_sha256=expected,
        input_sha256=dict(lock["inputs"], audit=yd),
    )
    return out, audit, paired


def adapt_ticket_ids(ticket_headers, schedule, *, time_basis="ticket-creation"):
    """Assign shifts from a declared UTC projection, not from a vendor dump."""
    from bisect import bisect_right

    if not isinstance(time_basis, str) or time_basis not in TIME_FIELDS:
        raise Invalid("choose ticket-creation or workload-event time basis")
    fields = TIME_FIELDS[time_basis]
    legacy = time_basis == "ticket-creation"
    gen = read_table(schedule, SLOTS)
    sched_sha = next(gen)
    by_team = defaultdict(list)
    count = 0
    blocks = set()
    for _, (b, s, a, z) in gen:
        safe_text(b, "schedule block", 48)
        safe_text(s, "schedule review team", 48)
        canonical_time(a, "schedule start")
        canonical_time(z, "schedule end")
        if a >= z:
            raise Invalid("slot end must follow slot start")
        if (b, s) in blocks:
            raise Invalid(
                "use a distinct block name for each staffed slot in the same team"
            )
        blocks.add((b, s))
        by_team[s].append((a, z, b))
        count += 1
        if count > 480:
            raise Invalid("use up to 480 dated schedule entries")
    if not by_team:
        raise Invalid("schedule is empty")
    dates = {}
    for s, items in by_team.items():
        items.sort()
        if any(items[j - 1][1] > r[0] for j, r in enumerate(items) if j > 0):
            raise Invalid("intake schedule overlaps inside a review team")
        dates[s] = [a for a, _, _ in items]
    header = csv_head(ticket_headers)
    if header not in (fields, (*fields, "Review team")):
        raise Invalid(
            f"{time_basis} requires sanitized ID,{fields[1]}[,Review team]; no final Group or customer details"
        )
    if header == fields and len(by_team) != 1:
        raise Invalid(
            "with concurrent teams supply the explicit operator-assigned Review team column; time alone cannot identify a fallback desk"
        )
    gen = read_table(ticket_headers, header)
    ticket_sha = next(gen)
    seen = set()
    data = []
    for i, record in gen:
        key, stamp = record[:2]
        s = record[2] if len(record) == 3 else next(iter(by_team))
        safe_text(key, "opaque ticket ID")
        canonical_time(
            stamp,
            "Created at (convert account timezone to UTC)"
            if legacy
            else "Workload event UTC (use the agreed event, not ticket creation)",
        )
        if key in seen:
            raise Invalid(f"ticket row {i}: duplicate ID")
        seen.add(key)
        if s not in by_team:
            raise Invalid(f"ticket row {i}: review team has no planned schedule")
        j = bisect_right(dates[s], stamp) - 1
        if j < 0 or stamp >= by_team[s][j][1]:
            raise Invalid(
                f"ticket row {i}: no declared {'intake' if legacy else 'workload'} slot for this team and UTC timestamp"
            )
        _, _, b = by_team[s][j]
        data.append((key, key, b, s))
    if not data:
        raise Invalid("no attempts to adapt")
    g = to_csv(ROSTER, sorted(data))
    if len(g) > MAX_BYTES:
        raise Invalid("adapted roster exceeds maximum output size")
    adapter = {
        "schema_version": 3,
        "source_scope": "explicit operator-projected ID, UTC, review team",
        "inputs": {"ids": ticket_sha, "schedule": sched_sha},
        "tickets": len(data),
        "roster_sha256": sha(g),
        "note": "No truth or fallback destination is inferred from an exported Group. Review one-ticket grouping before freezing.",
    }
    if not legacy:
        adapter.update(
            source_scope="operator-projected workload event UTC and fallback desk",
            time_basis=time_basis,
            timestamp_field=fields[1],
            note="Use the same event definition for both policies. Timestamp provenance is operator-supplied, not verified. Review one-ticket grouping before freezing.",
        )
    return {"tickets.csv": g, "adapter.json": dump(adapter)}
