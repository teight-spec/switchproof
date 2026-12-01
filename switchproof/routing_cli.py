"""Operations/ML handoff for a predeclared ticket routing comparison."""

from __future__ import annotations
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from .bundle import save_new
from .contracts import dump, read_limited, sha
from .routing import create_lock, adapt_ticket_ids, TIME_FIELDS
from .routing_intake import plain_text, preflight
from .routing_handoff import inspect_path, print_claim
from .routing_io import (
    SCENARIOS,
    materialize,
    scenario,
    make_packet,
    packet_exact,
    check_brief,
)
from .studio_package import zipped


def register(jobs):
    r = jobs.add_parser(
        "routing",
        help="assess a ticket router against audited outcomes and actual review-shift budgets",
    )
    sub = r.add_subparsers(dest="routing_job", required=True)
    a = sub.add_parser(
        "adapt",
        help="assign review shifts from a declared UTC projection",
    )
    for k in ("export", "schedule", "out"):
        a.add_argument("--" + k, type=Path, required=True)
    a.add_argument(
        "--time-basis",
        choices=tuple(TIME_FIELDS),
        default="ticket-creation",
        help="workload-event uses the agreed review workload event; ticket-creation is an intake-only proxy",
    )
    a = sub.add_parser(
        "check-brief", help="verify a share-only ZIP without ticket files"
    )
    a.add_argument("zip", type=Path)
    a.add_argument(
        "--expect", help="independently recorded SHA-256 of the complete brief ZIP"
    )
    a = sub.add_parser(
        "inspect-brief",
        help="read a received shareable routing brief with its separately recorded ZIP digest",
    )
    a.add_argument("zip", type=Path)
    a.add_argument(
        "--expect", help="full ZIP SHA-256 from the change ticket, not the freeze lock"
    )
    a.add_argument("--lang", choices=("en", "zh-CN"), default="en")
    a.add_argument("--json", action="store_true")
    a = sub.add_parser(
        "inputs", help="export public rehearsal fixtures and narrow example headers"
    )
    a.add_argument("--out", type=Path, required=True)
    a = sub.add_parser("example", help="run a complete offline reference rehearsal")
    a.add_argument("--scenario", choices=SCENARIOS, default="constrained")
    a.add_argument("--out", type=Path, required=True)
    a = sub.add_parser(
        "preflight",
        help="check inputs and receipt overlap without freezing or reading audits",
    )
    for k in ("policy", "staffing", "tickets", "incumbent", "candidate"):
        a.add_argument("--" + k, type=Path, required=True)
    a.add_argument(
        "--json",
        action="store_true",
        help="emit a machine-readable diagnostic, not a decision",
    )
    for job, help in (
        (
            "prepare",
            "freeze a policy, staffing budget and attempted prediction exports",
        ),
        ("assess", "read independently audited labels against a frozen input set"),
        ("verify", "replay a review with the original lock and data"),
    ):
        a = sub.add_parser(job, help=help)
        for k in ("tickets", "incumbent", "candidate"):
            a.add_argument("--" + k, type=Path, required=True)
        if job == "prepare":
            for k in ("policy", "staffing", "out"):
                a.add_argument("--" + k, type=Path, required=True)
        else:
            a.add_argument("--lock", type=Path, required=True)
            a.add_argument("--expect", required=True)
            a.add_argument(
                "--audit",
                type=Path,
                action="append",
                help="repeat to merge label sheets; blank rows never overwrite",
            )
            a.add_argument("--attribution", type=Path)
            a.add_argument(
                "--out" if job == "assess" else "--packet", type=Path, required=True
            )
            if job == "verify":
                a.add_argument(
                    "--share-only",
                    action="store_true",
                    help="compare only public files with exact replay",
                )
            if job == "assess":
                a.add_argument(
                    "--ci",
                    action="store_true",
                    help="0 only for historical pilot-review eligibility, 2 stop, 3 insufficient or rehearsed; never deploys",
                )


def dispatch(a):
    job = a.routing_job
    if job == "inspect-brief":
        d = inspect_path(a.zip, a.expect)
        if a.json:
            print(dump(d).decode(), end="")
        else:
            print(print_claim(d, a.lang))
        return 3 if d["verification"] == "internal_only" else 0
    if job == "check-brief":
        h = check_brief(a.zip, a.expect)
        print(
            h
            + " · "
            + (
                "matched the supplied brief digest"
                if a.expect
                else "internal checksums only; provenance not verified"
            )
        )
        return 0
    if job == "adapt":
        save_new(a.out, adapt_ticket_ids(a.export, a.schedule, time_basis=a.time_basis))
        if a.time_basis == "ticket-creation":
            print(
                "Timing warning: Created at is intake only, not a routing or review workload timestamp. "
                "For staffing evidence use --time-basis workload-event with the agreed event in UTC.",
                file=sys.stderr,
            )
        print(a.out / "tickets.csv")
        return 0
    if job == "inputs":
        with TemporaryDirectory() as temp:
            p = materialize(Path(temp))
            save_new(a.out, {f.name: f.read_bytes() for f in p.iterdir()})
        print(a.out)
        return 0
    if job == "example":
        doc, shared, private = scenario(a.scenario)
        save_new(a.out, shared | private | {"shareable-brief.zip": zipped(shared)})
        print(f"{doc['decision']} · rehearsal only. Read: {a.out / 'review.html'}")
        return 0
    if job == "preflight":
        review = preflight(a.policy, a.staffing, a.tickets, a.incumbent, a.candidate)
        if a.json:
            print(dump(review).decode(), end="")
        else:
            print(plain_text(review))
        return 0 if review["status"] == "READY_TO_FREEZE" else 1
    if job == "prepare":
        raw = create_lock(a.policy, a.staffing, a.tickets, a.incumbent, a.candidate)
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with a.out.open("xb") as f:
            f.write(raw)
        print(sha(raw))
        return 0
    raw = read_limited(a.lock, 262144)
    credit = (
        read_limited(a.attribution, 8192).decode("utf-8") if a.attribution else None
    )
    doc, shared, private = make_packet(
        raw, a.expect, a.tickets, a.incumbent, a.candidate, a.audit, credit
    )
    if job == "verify":
        packet_exact(a.packet, shared, None if a.share_only else private)
        print(
            f"Replayed exact routing brief and internal worksheets: {doc['decision']}"
        )
        return 0
    brief = zipped(shared)
    save_new(a.out, shared | private | {"shareable-brief.zip": brief})
    print(doc["decision"] + " · " + str(a.out / "review.html"))
    print(f"Shareable ZIP SHA-256: {sha(brief)}")
    if not a.ci:
        return 0
    if doc["evidence_origin"] == "rehearsal":
        return 3
    return {
        "STOP_CAPACITY": 2,
        "STOP_QUALITY": 2,
        "STOP_RESULTS": 2,
        "AUDIT": 3,
        "PILOT_REVIEW": 0,
    }[doc["decision"]]
