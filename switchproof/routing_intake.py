"""Label-free check of the same inputs used to freeze an attempted routing study."""

from collections import Counter, defaultdict
from . import routing
from .contracts import Invalid, dump, sha

SOURCE_NAMES = {
    "policy": "Policy",
    "staffing": "Staffed minutes",
    "tickets": "Attempted tickets",
    "incumbent": "Incumbent results",
    "candidate": "Candidate results",
}
ACTIONS = {
    "policy": "Correct the agreed version names, queues or limits in the policy.",
    "staffing": "Ask Ops for one row of net available and per-review minutes per desk and block.",
    "tickets": "Repair the independent attempt roster, not the intersection of model exports.",
    "incumbent": "Ask the incumbent owner to repair this export; do not drop attempted tickets.",
    "candidate": "Ask the candidate owner to repair this export; do not drop attempted tickets.",
}


def diagnostic(error):
    # Some lower-level errors identify a local path or quote invalid JSON keys.
    # Intake output must not disclose those, even accidentally in a copied log.
    if isinstance(error, OSError):
        return "Could not read this file. Check its path and read access."
    if not isinstance(error, Invalid):
        return "This file has malformed data. Check the expected columns or fields."
    detail = str(error)
    if detail.startswith(("duplicate JSON key", "invalid UTF-8 JSON")):
        return "Use valid UTF-8 policy JSON without duplicate fields."
    if "-byte input limit" in detail:
        return "This file exceeds its size limit."
    return detail.replace(
        "differs from frozen policy", "differs from the selected policy"
    )


def preflight(policy, staffing, tickets, incumbent, candidate):
    sources = {}

    def check(role, parser, *args, pending=()):
        try:
            outcome = parser(*args)
        except (ValueError, OSError, OverflowError) as error:
            sources[role] = {
                "state": "invalid",
                "detail": diagnostic(error),
                "action": ACTIONS[role],
            }
            return None
        sources[role] = (
            {"state": "partial", "pending": list(pending)}
            if pending
            else {"state": "checked"}
        )
        return outcome

    plan = check("policy", routing.read_plan, policy)
    staff = check("staffing", routing.staff_table, staffing)
    attempts = check(
        "tickets", routing.roster, tickets, None, pending=() if staff else ("staffing",)
    )
    if staff and attempts:
        lookup = routing.staff_entries(staff[0])
        try:
            for row, item in enumerate(attempts[0].values(), 2):
                routing.require_staff_slot(item, lookup, row)
        except Invalid as error:
            sources["tickets"] = {
                "state": "invalid",
                "detail": diagnostic(error),
                "action": "Reconcile the roster's fallback desk/block with Ops’ staffed minutes. Keep the attempted roster intact.",
            }
    predictions = []
    blocked = tuple(
        k for k, has in (("tickets", attempts), ("policy", plan)) if has is None
    )
    for role, path in (("incumbent", incumbent), ("candidate", candidate)):
        predictions.append(
            check(
                role,
                routing.results,
                path,
                attempts[0] if attempts else None,
                plan[role] if plan else None,
                set(plan["routes"]) if plan else None,
                pending=blocked,
            )
        )
    answer = {
        "kind": "switchproof.routing-intake-check",
        "schema_version": 1,
        "status": "FIX_INPUTS",
        "sources": sources,
    }
    if all(s["state"] == "checked" for s in sources.values()):
        r, rd = attempts
        a, ad = predictions[0]
        b, bd = predictions[1]
        rows, sd = staff
        # A preview hash is check-only. It writes nothing, reads no truth and
        # is accepted only after the independent freeze validates those bytes.
        lock = routing.prepared(
            plan,
            rows,
            sd,
            r,
            a,
            b,
            {
                "tickets": rd,
                "incumbent": ad,
                "candidate": bd,
            },
        )
        answer.update(
            status="READY_TO_FREEZE",
            draft_lock_sha256=sha(dump(lock)),
            coverage=coverage(r, a, b),
        )
    return answer


def coverage(r, a, b):
    """Every attempted row participates, regardless of either export's filtering."""
    pair = Counter()
    modes_a, modes_b = Counter(), Counter()
    shifts = defaultdict(lambda: [0, 0, 0])
    usable = 0
    groups = Counter()
    for key, ticket in r.items():
        groups[ticket.group] += 1
        x = a.get(key, routing.MISSING).mode
        y = b.get(key, routing.MISSING).mode
        pair[x != "absent", y != "absent"] += 1
        modes_a[x] += 1
        modes_b[y] += 1
        x_ok = x not in ("absent", "error")
        y_ok = y not in ("absent", "error")
        usable += x_ok and y_ok
        shift = shifts[(ticket.block, ticket.team)]
        shift[0] += 1
        shift[1] += not x_ok
        shift[2] += not y_ok
    largest = None
    if shifts:
        key = min(shifts, key=lambda s: (-shifts[s][2], s))
        attempted, inc_missing, cand_missing = shifts[key]
        if cand_missing:
            largest = {
                "block": key[0],
                "review_team": key[1],
                "attempted": attempted,
                "incumbent_unavailable": inc_missing,
                "candidate_unavailable": cand_missing,
            }
    return {
        "attempted": len(r),
        "roster_groups": {
            "declared": len(groups),
            "with_multiple_tickets": sum(n > 1 for n in groups.values()),
            "largest_ticket_count": max(groups.values(), default=0),
        },
        "receipt_overlap": {
            "both": pair[True, True],
            "incumbent_only": pair[True, False],
            "candidate_only": pair[False, True],
            "neither": pair[False, False],
        },
        "both_usable": usable,
        "arms": {
            arm: {mode: counts[mode] for mode in ("auto", "review", "error", "absent")}
            for arm, counts in (("incumbent", modes_a), ("candidate", modes_b))
        },
        "largest_candidate_gap": largest,
    }


def _format_source_issue(name, item):
    state = item["state"]
    if state == "invalid":
        return f"{name}: {item['detail']} {item['action']}"
    if state == "partial":
        deps = ", ".join(SOURCE_NAMES[k] for k in item["pending"])
        return f"{name}: format read; cannot fully check until {deps} is fixed."
    return f"{name}: checked."


def _plain_fix_inputs(doc):
    lines = ["Fix these exports before freezing. No labels were read."]
    lines.extend(
        _format_source_issue(name, doc["sources"][key])
        for key, name in SOURCE_NAMES.items()
    )
    return "\n".join(lines)


def _plain_ready_summary(doc):
    c = doc["coverage"]
    p = c["receipt_overlap"]
    g = c["roster_groups"]
    lines = [
        "File checks passed. Nothing frozen; no labels read; not a release decision.",
        "Staffing follows the supplied blocks. Check the agreed workload event; ticket creation is intake only.",
        f"{c['attempted']:,} attempts · receipt rows: {p['both']:,} both, "
        f"{p['incumbent_only']:,} incumbent only, {p['candidate_only']:,} candidate only, {p['neither']:,} neither.",
        f"Usable decisions from both: {c['both_usable']:,}. An explicit error is a receipt but not usable.",
        f"{g['declared']:,} declared groups; {g['with_multiple_tickets']:,} with multiple tickets; "
        f"largest has {g['largest_ticket_count']:,} tickets. "
        "Check that related tickets share a group; these input counts do not establish independence.",
    ]
    for k, m in c["arms"].items():
        lines.append(
            f"{SOURCE_NAMES[k]}: {m['auto']:,} automatic, {m['review']:,} review, "
            f"{m['error']:,} explicit errors, {m['absent']:,} no receipts."
        )
    q = c["largest_candidate_gap"]
    if q:
        lines.append(
            f"Most candidate unavailable: {q['review_team']} / {q['block']}, "
            f"{q['candidate_unavailable']:,}/{q['attempted']:,} (incumbent {q['incumbent_unavailable']:,}). "
            "Inspect collection for that shift before opening the audit."
        )
    if not c["both_usable"]:
        lines.append(
            "No comparable results. Request both exports on the same original roster; don't inner join."
        )
    return "\n".join(lines)


def plain_text(doc):
    if doc["status"] == "FIX_INPUTS":
        return _plain_fix_inputs(doc)
    return _plain_ready_summary(doc)
