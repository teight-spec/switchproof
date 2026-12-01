"""Build a complete pair table from the requested-attempt roster and two result logs."""

from __future__ import annotations
import csv
import io
from .contracts import MAX_BYTES, Invalid, dump, safe_text, sha
from .shadow import ATTEMPT_FIELDS, canonical_time, read_table, result

ROSTER = ("case_id", "group_id", "slice", "at")
RESULT = ("case_id", "revision", "status", "elapsed_ms", "label", "score")


def roster(path, window):
    gen = read_table(path, ROSTER)
    digest = next(gen)
    rows = {}
    times = set()
    scopes = set()
    for i, (case, key, seg, at) in gen:
        safe_text(case, f"roster row {i} case")
        safe_text(key, f"roster row {i} group")
        safe_text(seg, f"roster row {i} scope", 48)
        if case in rows:
            raise Invalid(f"roster row {i}: duplicate case ID")
        scopes.add(seg)
        if len(scopes) > 128:
            raise Invalid("at most 128 cohort labels")
        if at not in times:
            canonical_time(at, "roster timestamp")
            times.add(at)
        if not window["start"] <= at < window["end"]:
            raise Invalid(f"roster row {i}: outside frozen window")
        rows[case] = (case, key, seg, at)
    if not rows:
        raise Invalid("roster may not be empty")
    return rows, digest


def responses(path, revision, ids):
    gen = read_table(path, RESULT)
    digest = next(gen)
    out = {}
    for i, (case, seen_rev, status, ms, label, score) in gen:
        if seen_rev != revision:
            raise Invalid(f"result row {i}: model revision changed")
        if case not in ids:
            raise Invalid(f"result row {i}: case not present in the roster")
        if case in out:
            raise Invalid(
                f"result row {i}: duplicate result; resolve retries before importing"
            )
        if status == "missing":
            raise Invalid(f"result row {i}: missing is reserved for no result record")
        result(status, ms, label, score, i)
        out[case] = (status, ms, label, score)
    return out, digest


def assemble(plan, window, roster_path, base_path, cand_path):
    rows, roster_sha = roster(roster_path, window)
    baseline = plan["baseline_revision"]
    candidate = plan["challenger_revision"]
    aa, a_sha = responses(base_path, baseline, rows)
    bb, b_sha = responses(cand_path, candidate, rows)
    missing = ("missing", "", "", "")
    out = io.StringIO(newline="")
    c = csv.writer(out, lineterminator="\n")
    c.writerow(ATTEMPT_FIELDS)
    for key, row in sorted(rows.items()):
        c.writerow(
            (*row, baseline, candidate, *aa.get(key, missing), *bb.get(key, missing))
        )
    blob = out.getvalue().encode()
    if len(blob) > MAX_BYTES:
        raise Invalid("assembled paired table exceeds 32 MiB")
    receipt = {
        "version": 2,
        "window": window["name"],
        "roster_attempts": len(rows),
        "baseline_missing": len(rows) - len(aa),
        "challenger_missing": len(rows) - len(bb),
        "inputs": {
            "roster_expanded": roster_sha,
            "baseline_expanded": a_sha,
            "challenger_expanded": b_sha,
        },
        "paired_csv_sha256": sha(blob),
        "warning": "Missing receipts are unobserved, not measured timeouts. Verify that your roster includes all intended shadow attempts.",
    }
    return {window["name"] + ".attempts.csv": blob, "assembly.json": dump(receipt)}
