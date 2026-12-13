"""A locally append-only docket. Integrity requires an independently recorded chain head."""

from __future__ import annotations
from dataclasses import dataclass
import os
import re
import tempfile
from .bundle import rounded, save_new
from .contracts import (
    Invalid,
    MAX_ROWS,
    dump,
    keys,
    load_study,
    HEX_DIGEST as DIGEST,
    literal_digest,
    number,
    parse_json,
    read_limited,
    safe_text,
    sha,
)
from .engine import choose
from .shadow import (
    GATES,
    checked_plan,
    import_attempts,
    import_labels,
    fingerprint,
    capture_preview,
    mix_for,
    wall_check,
    window_summary,
)

ROOT = "launch.lock.json"
EVENT_LIMIT = 16 * 1024 * 1024
TOTAL_DOCKET_CASES = 400_000
EVENT_FILE = re.compile(r"([0-9]{4})\.json\Z")
ORIGINS = {
    "shadow": "Declared shadow evidence",
    "replay": "Historical or simulated replay",
    "synthetic": "Generated test evidence",
}
USER_SIGNS = ("accept-for-canary", "hold", "request-new-evidence")
GATE_STATES = ("pass", "fail", "uncertain", "thin")
ACTIONS = ("wrong", "review", "correct")
PREVIEW_KEYS = (
    "attempts",
    "groups",
    "slice_rows",
    "challenger_service_failures",
    "reference_mix",
    "seen_mix",
    "mix_tv",
    "mix_warning",
    "novel_scopes",
    "baseline_service_per_100",
    "challenger_service_per_100",
)
METRIC_KEYS = (
    "scope",
    "guardrail",
    "groups",
    "cap",
    "sample_low",
    "sample_high",
    "low",
    "high",
    "state",
)


def leaf(path, size):
    if not path.is_file() or path.is_symlink():
        raise Invalid(f"{path.name}: expected a regular file")
    return read_limited(path, size)


def hash_list(values, kind, seen=None):
    if not isinstance(values, list) or not 1 <= len(values) <= MAX_ROWS:
        raise Invalid(f"{kind}: invalid fingerprint list")
    prev = ""
    for v in values:
        literal_digest(v, kind)
        if v <= prev:
            raise Invalid(f"{kind}: fingerprints must be unique and ordered")
        if seen is not None and v in seen:
            raise Invalid(
                f"{kind}: repeated case or group, including the calibration set"
            )
        prev = v
    if seen is not None:
        seen.update(values)


def int_count(v, low, high, where):
    if type(v) is not int or not low <= v <= high:
        raise Invalid(f"{where}: invalid integer count")
    return v


def validate_mix(obj):
    if not isinstance(obj, dict) or not 1 <= len(obj) <= 128:
        raise Invalid("invalid traffic mix")
    for s, f in obj.items():
        safe_text(s, "traffic scope", 48)
        number(f, "scope frequency", 0, 1)
    if abs(sum(obj.values()) - 1) > 1e-6:
        raise Invalid("traffic mix must sum to one")


def form_lock(plan_blob, calibration):
    launch = checked_plan(parse_json(plan_blob))
    rows, digest = load_study(calibration, only="calibration")
    if {r.segment for r in rows} - set(launch["policy"]["required_slices"]):
        raise Invalid(
            "calibration contains an undeclared scope; freeze the intended scope explicitly"
        )
    win, _ = choose(rows, launch["policy"])
    # No evaluation rows ever enter the threshold-selection step.
    return dump(
        {
            "kind": "switchproof.docket-lock",
            "version": 2,
            "launch": launch,
            "calibration": {
                "input_sha256": digest,
                "threshold": win["threshold"],
                "viable": win["eligible"],
                "support": win["sufficient"],
                "mix": rounded(mix_for(rows)),
                "groups": sorted({fingerprint("group", row.group) for row in rows}),
                "cases": sorted({fingerprint("case", row.case) for row in rows}),
            },
        }
    )


def create(plan_path, calibration, output):
    plan_blob = leaf(plan_path, 32768)
    plan = checked_plan(parse_json(plan_blob))
    wall_check(plan, plan["windows"][0]["start"], before=True)
    locked = form_lock(plan_blob, calibration)
    save_new(output, {ROOT: locked})
    return sha(locked)


def verdict(launch, cal, events):
    closed = [x for x in events if x["step"] == "close"]
    if (cal["support"] and not cal["viable"]) or any(
        g["state"] == "fail" for x in closed for g in x["record"]["metrics"]["gates"]
    ):
        return "HOLD"
    if len(closed) < len(launch["windows"]):
        return "WAITING"
    if not cal["viable"] or any(
        g["state"] != "pass" for x in closed for g in x["record"]["metrics"]["gates"]
    ):
        return "MORE_EVIDENCE"
    if any(
        e["record"]["preview"]["novel_scopes"] for e in events if e["step"] == "capture"
    ):
        return "MORE_EVIDENCE"
    return "READY_FOR_CANARY"


@dataclass
class Ledger:
    launch: dict
    calibration: dict
    anchor: str
    head: str
    events: list
    hashes: list
    seen_cases: set
    seen_groups: set

    @property
    def disposition(self):
        return (
            self.events[-1]["record"]
            if self.events and self.events[-1]["step"] == "review"
            else None
        )

    @property
    def verdict(self):
        return verdict(self.launch, self.calibration, self.events)

    def next_capture(self, step):
        if self.disposition:
            raise Invalid("docket is closed by a recorded disposition")
        phase = len(self.events)
        if phase >= 2 * len(self.launch["windows"]):
            raise Invalid("all planned evidence windows are already closed")
        expected = "capture" if phase % 2 == 0 else "close"
        if expected != step:
            raise Invalid(f"next step is {expected}, not {step}")
        return self.launch["windows"][phase // 2]


def verify_capture(rec, ledger):
    keys(rec, ("telemetry_sha256", "preview", "case_keys", "group_keys"), "capture")
    literal_digest(rec["telemetry_sha256"], "telemetry")
    if (
        isinstance(rec["case_keys"], list)
        and len(ledger.seen_cases) + len(rec["case_keys"]) > TOTAL_DOCKET_CASES
    ):
        raise Invalid(
            "docket exceeds 400,000 cases across all windows plus calibration"
        )
    hash_list(rec["case_keys"], "case IDs", ledger.seen_cases)
    hash_list(rec["group_keys"], "group IDs", ledger.seen_groups)
    p = rec["preview"]
    keys(p, PREVIEW_KEYS, "capture preview")
    n = int_count(p["attempts"], 1, MAX_ROWS, "attempts")
    g = int_count(p["groups"], 1, n, "independent groups")
    if (n, g) != (len(rec["case_keys"]), len(rec["group_keys"])):
        raise Invalid("preview counts disagree with the captured receipt")
    if not isinstance(p["slice_rows"], dict) or not 1 <= len(p["slice_rows"]) <= 128:
        raise Invalid("invalid slice rows")
    for s, nn in p["slice_rows"].items():
        safe_text(s, "attempt scope", 48)
        int_count(nn, 1, n, "slice rows")
    if sum(p["slice_rows"].values()) != n:
        raise Invalid("slice rows do not cover all attempts")
    if p["novel_scopes"] != sorted(
        set(p["slice_rows"]) - set(ledger.launch["policy"]["required_slices"])
    ):
        raise Invalid("unexpected novel-scope summary")
    for k in ("reference_mix", "seen_mix"):
        validate_mix(p[k])
    if p["reference_mix"] != ledger.calibration["mix"] or set(p["seen_mix"]) != set(
        p["slice_rows"]
    ):
        raise Invalid("capture mix and frozen calibration disagree")
    number(p["mix_tv"], "total variation", 0, 1)
    if type(p["mix_warning"]) is not bool:
        raise Invalid("invalid mix warning")
    for k in ("baseline_service_per_100", "challenger_service_per_100"):
        number(p[k], k, 0, 100)
    if not isinstance(p["challenger_service_failures"], dict) or set(
        p["challenger_service_failures"]
    ) - {"timeout", "error", "late", "missing"}:
        raise Invalid("invalid service detail")
    for count in p["challenger_service_failures"].values():
        int_count(count, 1, n, "service count")
    if sum(p["challenger_service_failures"].values()) > n:
        raise Invalid("service counts exceed attempts")


def _verify_closed_gate(gate, scope, guardrail, expected_cap, max_groups, min_groups):
    keys(gate, METRIC_KEYS, "metric")
    if (gate["scope"], gate["guardrail"], gate["cap"]) != (
        scope,
        guardrail,
        expected_cap,
    ):
        raise Invalid("metric does not match frozen release policy")
    q = int_count(gate["groups"], 0, max_groups, "gate groups")
    if scope is None and q != max_groups:
        raise Invalid("overall groups must match capture")
    left = number(gate["low"], "lower bound", -1e9, 1e9)
    right = number(gate["high"], "upper bound", left, 1e9)
    tolerance = 1e-8
    if q:
        a = number(
            gate["sample_low"],
            "observed lower",
            left - tolerance,
            right + tolerance,
        )
        number(
            gate["sample_high"], "observed upper", a - tolerance, right + tolerance
        )
    elif gate["sample_low"] is not None or gate["sample_high"] is not None:
        raise Invalid("an empty scope cannot have estimated outcomes")
    state = gate["state"]
    if state not in GATE_STATES or (q < min_groups) != (state == "thin"):
        raise Invalid("invalid supported gate state")
    cap = gate["cap"]
    inconsistent = (
        (state == "fail" and left < cap - tolerance)
        or (state == "pass" and right > cap + tolerance)
        or (
            state == "uncertain"
            and (left > cap + tolerance or right < cap - tolerance)
        )
    )
    if inconsistent:
        raise Invalid("gate status inconsistent with its bounds")


def _verify_paired_movements(movements, observed):
    if not isinstance(movements, list) or len(movements) > 9:
        raise Invalid("invalid transition table")
    combinations = set()
    matched = 0
    for x in movements:
        keys(x, ("baseline", "challenger", "rows"), "known transition")
        a, b = x["baseline"], x["challenger"]
        if a not in ACTIONS or b not in ACTIONS or (a, b) in combinations:
            raise Invalid("invalid paired transition")
        combinations.add((a, b))
        matched += int_count(x["rows"], 1, observed, "paired count")
    if matched != observed:
        raise Invalid("paired table must account for every labelled attempt")


def _verify_wrong_patterns(patterns, observed):
    if not isinstance(patterns, list) or len(patterns) > 8:
        raise Invalid("invalid known failure summary")
    for x in patterns:
        keys(x, ("scope", "expected", "routed_to", "before", "rows"), "known failure")
        for k in ("scope", "expected", "routed_to"):
            safe_text(x[k], k)
        if x["before"] not in ("review", "correct"):
            raise Invalid("planned output only includes new wrong automatic actions")
        int_count(x["rows"], 1, observed, "new mistakes")


def verify_close(rec, ledger):
    keys(
        rec,
        ("telemetry_sha256", "labels_sha256", "capture_sha256", "metrics"),
        "close receipt",
    )
    prior = ledger.events[-1]["record"]
    if (
        rec["capture_sha256"] != ledger.head
        or rec["telemetry_sha256"] != prior["telemetry_sha256"]
    ):
        raise Invalid("close receipt must match its frozen capture")
    literal_digest(rec["labels_sha256"], "label export")
    m = rec["metrics"]
    keys(
        m,
        (
            "attempts",
            "observed_labels",
            "late_labels",
            "gates",
            "known_paired_movements",
            "new_wrong_patterns",
        ),
        "closed evidence",
    )
    n = prior["preview"]["attempts"]
    int_count(m["attempts"], n, n, "attempts")
    observed = int_count(m["observed_labels"], 0, n, "labels by cutoff")
    int_count(m["late_labels"], 0, n - observed, "late labels")
    p = ledger.launch["policy"]
    expected = [(s, k) for s in (None, *p["required_slices"]) for k in GATES]
    gates = m["gates"]
    if not isinstance(gates, list) or len(gates) != len(expected):
        raise Invalid("unexpected number of planned gates")
    caps = (
        p["limits"]["error_per_100"],
        p["limits"]["review_per_100"],
        p["limits"]["delta_cost_per_100"],
        ledger.launch["service_breach_per_100"],
        ledger.launch["label_missing_per_100"],
    )
    max_groups = prior["preview"]["groups"]
    for i, (gate, (scope, k)) in enumerate(zip(gates, expected)):
        _verify_closed_gate(
            gate, scope, k, caps[i % len(GATES)], max_groups, p["minimum_groups"]
        )
    _verify_paired_movements(m["known_paired_movements"], observed)
    _verify_wrong_patterns(m["new_wrong_patterns"], observed)


def verify_review(rec, ledger):
    keys(
        rec,
        ("disposition", "owner_role", "reference", "prior_verdict"),
        "manual disposition",
    )
    if rec["disposition"] not in USER_SIGNS:
        raise Invalid("unknown manual disposition")
    if (
        rec["owner_role"] != ledger.launch["owner_role"]
        or rec["prior_verdict"] != ledger.verdict
    ):
        raise Invalid("manual record does not match frozen role and prior evidence")
    safe_text(rec["reference"], "decision reference", 80)
    if (
        rec["disposition"] == "accept-for-canary"
        and ledger.verdict != "READY_FOR_CANARY"
    ):
        raise Invalid("manual acceptance requires every planned guardrail to clear")


WINDOW_STEP_VERIFIERS = {
    "capture": verify_capture,
    "close": verify_close,
}


def _load_root_lock(folder, anchor):
    if not folder.is_dir() or folder.is_symlink():
        raise Invalid("docket should be a regular directory")
    core = leaf(folder / ROOT, EVENT_LIMIT)
    if sha(core) != anchor:
        raise Invalid("docket plan does not match the pinned anchor")
    obj = parse_json(core)
    keys(obj, ("kind", "version", "launch", "calibration"), "frozen docket")
    if (
        obj["kind"] != "switchproof.docket-lock"
        or type(obj["version"]) is not int
        or obj["version"] != 2
    ):
        raise Invalid("unsupported docket format")
    plan = checked_plan(obj["launch"])
    c = obj["calibration"]
    keys(
        c,
        ("input_sha256", "threshold", "viable", "support", "mix", "groups", "cases"),
        "frozen calibration",
    )
    literal_digest(c["input_sha256"], "calibration export")
    number(c["threshold"], "frozen threshold", 0, 1)
    if (
        c["threshold"] not in plan["policy"]["threshold_grid"]
        or type(c["viable"]) is not bool
        or type(c["support"]) is not bool
        or (c["viable"] and not c["support"])
    ):
        raise Invalid("invalid frozen operating point")
    validate_mix(c["mix"])
    hash_list(c["groups"], "calibration groups")
    hash_list(c["cases"], "calibration cases")
    if len(c["groups"]) > len(c["cases"]):
        raise Invalid("invalid calibration group count")
    return Ledger(plan, c, anchor, anchor, [], [], set(c["cases"]), set(c["groups"]))


def _collect_event_files(folder, max_windows):
    eventfiles = []
    for child in folder.iterdir():
        if child.name in (ROOT, ".DS_Store"):
            continue
        if not EVENT_FILE.fullmatch(child.name):
            raise Invalid("unexpected docket file; keep exports outside the ledger")
        eventfiles.append(child)
    if len(eventfiles) > 2 * max_windows + 1:
        raise Invalid("too many receipts for the frozen schedule")
    return sorted(eventfiles)


def _apply_event_file(ledger, seq, path):
    if path.name != f"{seq:04d}.json" or ledger.disposition:
        raise Invalid("missing/out-of-order event or append after disposition")
    raw = leaf(path, EVENT_LIMIT)
    event = parse_json(raw)
    keys(
        event,
        ("kind", "version", "seq", "anchor", "parent", "step", "window", "record"),
        "event",
    )
    if (
        event["kind"] != "switchproof.docket-event"
        or event["version"] != 2
        or type(event["seq"]) is not int
        or event["seq"] != seq
        or (event["anchor"], event["parent"]) != (ledger.anchor, ledger.head)
    ):
        raise Invalid(
            f"{path.name}: receipt does not follow the previous validated event"
        )
    step = event["step"]
    if step == "review":
        if event["window"] is not None:
            raise Invalid("review must not be attached to an individual window")
        verify_review(event["record"], ledger)
    elif step in WINDOW_STEP_VERIFIERS:
        w = ledger.next_capture(step)
        if event["window"] != w["name"]:
            raise Invalid("unexpected window for the scheduled step")
        WINDOW_STEP_VERIFIERS[step](event["record"], ledger)
    else:
        raise Invalid("unknown docket event")
    ledger.head = sha(raw)
    ledger.hashes.append(ledger.head)
    ledger.events.append(event)


def load(folder, anchor, expected_head=None):
    literal_digest(anchor, "docket anchor")
    if expected_head is not None:
        literal_digest(expected_head, "expected docket head")
    ledger = _load_root_lock(folder, anchor)
    paths = _collect_event_files(folder, len(ledger.launch["windows"]))
    for i, path in enumerate(paths, 1):
        _apply_event_file(ledger, i, path)
    if expected_head is not None and ledger.head != expected_head:
        raise Invalid(
            "docket head differs: modified, truncated, or the operator has a stale receipt"
        )
    return ledger


def envelope(ledger, step, name, body):
    return dump(
        {
            "kind": "switchproof.docket-event",
            "version": 2,
            "seq": len(ledger.events) + 1,
            "anchor": ledger.anchor,
            "parent": ledger.head,
            "step": step,
            "window": name,
            "record": body,
        }
    )


def publish(folder, ledger, step, name, body):
    """Link the completed temporary file as a new immutable receipt; no overwrite."""
    blob = envelope(ledger, step, name, body)
    if len(blob) > EVENT_LIMIT:
        raise Invalid("receipt exceeds fixed size limit")
    leafname = folder / f"{len(ledger.events) + 1:04d}.json"
    fd, temp = tempfile.mkstemp(prefix=".switchproof-receipt-", dir=folder.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(blob)
            out.flush()
            os.fsync(out.fileno())
        try:
            os.link(temp, leafname)
        except FileExistsError as e:
            raise Invalid(
                "another writer appended this step; reopen with the newest confirmed head"
            ) from e
        except OSError as e:
            raise Invalid(
                "docket appends require a local filesystem with hard-link support"
            ) from e
    finally:
        os.unlink(temp)
    return sha(blob)


def capture_record(plan, cal, window, path):
    rows, digest = import_attempts(path, plan, window)
    return {
        "telemetry_sha256": digest,
        "preview": rounded(capture_preview(rows, plan, cal["threshold"], cal["mix"])),
        "case_keys": sorted({fingerprint("case", r.case) for r in rows.values()}),
        "group_keys": sorted({fingerprint("group", r.group) for r in rows.values()}),
    }


def check_window(s, step, name):
    w = s.next_capture(step)
    if w["name"] != name:
        raise Invalid(f"next scheduled window is {w['name']}")
    return w


def seal_capture(folder, anchor, head, name, telemetry):
    s = load(folder, anchor, head)
    w = check_window(s, "capture", name)
    wall_check(s.launch, w["end"])
    wall_check(s.launch, w["cutoff"], before=True)
    rec = capture_record(s.launch, s.calibration, w, telemetry)
    verify_capture(rec, s)
    wall_check(s.launch, w["cutoff"], before=True)
    return publish(folder, s, "capture", name, rec)


def closed_record(plan, cal, window, path, labels, captured, prior_hash):
    rows, digest = import_attempts(path, plan, window)
    if digest != captured["telemetry_sha256"]:
        raise Invalid(
            "telemetry changed after capture; supply the exact attempted-traffic export"
        )
    labelmap, late, label_hash = import_labels(labels, rows, window["cutoff"])
    metrics = window_summary(rows, labelmap, late, plan, cal["threshold"])
    safe = rounded(metrics)
    for old, new in zip(metrics["gates"], safe["gates"]):
        new["cap"] = old["cap"]
    return {
        "telemetry_sha256": digest,
        "labels_sha256": label_hash,
        "capture_sha256": prior_hash,
        "metrics": safe,
    }


def close_window(folder, anchor, head, name, telemetry, labels):
    s = load(folder, anchor, head)
    w = check_window(s, "close", name)
    wall_check(s.launch, w["cutoff"])
    rec = closed_record(
        s.launch, s.calibration, w, telemetry, labels, s.events[-1]["record"], head
    )
    verify_close(rec, s)
    return publish(folder, s, "close", name, rec)


def sign(folder, anchor, head, disposition, reference):
    s = load(folder, anchor, head)
    if s.disposition:
        raise Invalid("manual disposition already recorded")
    rec = {
        "disposition": disposition,
        "owner_role": s.launch["owner_role"],
        "reference": reference,
        "prior_verdict": s.verdict,
    }
    verify_review(rec, s)
    return publish(folder, s, "review", None, rec)


def replay(s, folder):
    def source(stem):
        plain = folder / (stem + ".csv")
        compressed = folder / (stem + ".csv.gz")
        if plain.is_file() and compressed.is_file():
            raise Invalid(f"choose one encoding for {stem}")
        f = compressed if compressed.is_file() else plain
        if f.is_symlink() or not f.is_file():
            raise Invalid(f"missing regular replay export: {stem}.csv[.gz]")
        return f

    if sha(form_lock(dump(s.launch), source("calibration"))) != s.anchor:
        raise Invalid("calibration replay failed to reproduce the precommitted lock")
    lookup = {w["name"]: w for w in s.launch["windows"]}
    captures = {}
    for i, e in enumerate(s.events):
        step = e["step"]
        name = e["window"]
        if step == "review":
            continue
        p = source(name + ".attempts")
        if step == "capture":
            rebuilt = capture_record(s.launch, s.calibration, lookup[name], p)
            captures[name] = rebuilt
        else:
            rebuilt = closed_record(
                s.launch,
                s.calibration,
                lookup[name],
                p,
                source(name + ".labels"),
                captures[name],
                s.hashes[i - 1],
            )
        if dump(rebuilt) != dump(e["record"]):
            raise Invalid(f"{name} {step} did not reproduce exact recorded evidence")
    return s
