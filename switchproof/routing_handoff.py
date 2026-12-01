"""Inspect a share-only route claim without source rows, file extraction or HTML execution."""

from __future__ import annotations
from base64 import b64decode
from html.parser import HTMLParser
from math import ulp
from . import routing
from .bundle import rounded
from .contracts import (
    Invalid,
    MAX_ROWS,
    keys,
    number,
    parse_json,
    read_limited,
    safe_text,
    sha,
)
from .routing_io import BRIEF_MAX, checked_brief_bytes
from .routing_view import call


PAYLOAD = ("bundle", "expect")
ARMS = ("baseline", "candidate")
MODES = ("auto", "review", "error", "absent")
COVERAGE = ("attempts", "audited", "unknown", "source_groups")
GATE_KEYS = (
    "scope",
    "metric",
    "groups",
    "status",
    "low",
    "high",
    "observed_low",
    "observed_high",
    "cap",
)
LOAD_KEYS = (
    "block",
    "team",
    "attempts",
    "net_minutes",
    "minutes_each",
    "candidate_review_slots",
    *(
        f"{k}_{v}"
        for k in ARMS
        for v in ("reviews", "minutes", "excess_minutes", "unavailable")
    ),
)
CAP_KEYS = {
    "wrong_per_100": "wrong_per_100",
    "extra_cost_per_100": "extra_cost_per_100",
    "missing_label_per_100": "missing_label_per_100",
    "unavailable_incumbent_per_100": "missing_result_per_100",
    "unavailable_candidate_per_100": "missing_result_per_100",
}


def local(en, zh):
    return {"en": en, "zh-CN": zh}


class Text(HTMLParser):
    def __init__(self, rendered):
        super().__init__()
        self.parts = []
        self.feed(rendered)
        self.close()

    def handle_data(self, d):
        self.parts.append(d)

    def value(self):
        return "".join(self.parts)


def count(v, label, hi=MAX_ROWS, lo=0):
    if type(v) is not int:
        raise Invalid(f"{label} must be an integer")
    return routing.strict_int(v, label, hi, lo)


def verify_loaded_counts(report, cover, acts):
    rows = report["load"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 480:
        raise Invalid("expected a bounded report shift table")
    used = set()
    for row in rows:
        keys(row, LOAD_KEYS, "reported shift")
        block = safe_text(row["block"], "reported shift", 48)
        team = safe_text(row["team"], "reported desk", 48)
        if (block, team) in used:
            raise Invalid("duplicate reported desk/shift")
        used.add((block, team))
        n = count(row["attempts"], "shift attempts", cover["attempts"])
        net = count(row["net_minutes"], "net minutes")
        per = count(row["minutes_each"], "minutes per review", 480, 1)
        if count(row["candidate_review_slots"], "review slots") != net // per:
            raise Invalid("reported review slots disagree with the shift budgets")
        for arm in ARMS:
            r = count(row[f"{arm}_reviews"], "shift reviews", n)
            count(row[f"{arm}_unavailable"], "shift unavailable", r)
            m = count(row[f"{arm}_minutes"], "shift review minutes", n * per)
            excess = count(row[f"{arm}_excess_minutes"], "shift gap", m)
            if m != r * per or excess != max(0, m - net):
                raise Invalid("reported shift arithmetic disagrees")
    if sum(r["attempts"] for r in rows) != cover["attempts"]:
        raise Invalid("shift counts do not cover the reported attempts")
    for arm in ARMS:
        b = acts[arm]
        if (
            sum(r[f"{arm}_reviews"] for r in rows)
            != b["review"] + b["absent"] + b["error"]
            or sum(r[f"{arm}_unavailable"] for r in rows) != b["absent"] + b["error"]
        ):
            raise Invalid("shift totals do not match the reported actions")
    return {t for _, t in used}


def check_gate(gate, limits):
    lo, hi, cap = (
        number(gate[k], "constraint bounds", -1e8, 1e8) for k in ("low", "high", "cap")
    )
    if lo > hi or cap != rounded(limits[CAP_KEYS[gate["metric"]]]):
        raise Invalid("reported constraint disagrees with the copied policy")
    status = gate["status"]
    if (status == "thin") != (gate["groups"] < limits["minimum_groups"]):
        raise Invalid("reported gate status disagrees with minimum support")
    # The original step classifies unrounded bounds. Its written numbers are
    # rounded to 9 decimal places; preserve legitimate near-cap ambiguity.
    tolerance = max(1e-9, 2 * ulp(cap))
    if (
        (status == "fail" and lo < cap - tolerance)
        or (status == "pass" and hi > cap + tolerance)
        or (status == "uncertain" and (lo > cap + tolerance or hi < cap - tolerance))
    ):
        raise Invalid("reported gate status disagrees with its written interval")


def check_claim(report):
    # Validation of the claimed facts shown in the compact review. Not a
    # substitute for replay of the original rosters, staffing and model outputs.
    if (
        not isinstance(report, dict)
        or report.get("kind") != "switchproof.routing-decision"
        or type(report.get("schema_version")) is not int
        or report["schema_version"] != 3
        or report.get("decision") not in routing.STATE
        or report.get("evidence_origin") not in ("historical", "rehearsal")
    ):
        raise Invalid("not a supported routing decision")
    p = routing.check_policy(report["plan"])
    if (p["origin"] == "rehearsal" or report.get("provenance")) and report[
        "evidence_origin"
    ] != "rehearsal":
        raise Invalid("rehearsal cannot claim historical evidence")
    cover = report["support"]
    keys(cover, COVERAGE, "reported audit coverage")
    n = count(cover["attempts"], "attempts", lo=1)
    for k in COVERAGE[1:]:
        count(cover[k], k, n)
    if cover["audited"] + cover["unknown"] != n or not cover["source_groups"]:
        raise Invalid("audit coverage does not match the attempted cases")
    acts = report["model_actions"]
    keys(acts, ARMS, "reported arms")
    for values in acts.values():
        keys(values, MODES, "reported actions")
        if sum(count(x, "actions", n) for x in values.values()) != n:
            raise Invalid("action counts do not match the attempted cases")
    teams = verify_loaded_counts(report, cover, acts)
    if len(teams) > 12:
        raise Invalid("more than twelve review teams")
    needed = {(s, m) for s in {None, *teams} for m in routing.GATES}
    gates = report["gates"]
    if not isinstance(gates, list) or len(gates) != len(needed):
        raise Invalid("missing or extra reported constraints")
    by_scope = {None: cover["source_groups"]}
    for g in gates:
        keys(g, GATE_KEYS, "reported constraint")
        k = (g["scope"], g["metric"])
        if k not in needed or g["status"] not in ("pass", "fail", "thin", "uncertain"):
            raise Invalid("unexpected or duplicate reported constraint")
        needed.remove(k)
        count(g["groups"], "constraint groups", cover["source_groups"])
        if by_scope.setdefault(g["scope"], g["groups"]) != g["groups"]:
            raise Invalid("inconsistent group counts within a reported scope")
        check_gate(g, p["risk"])
    if (
        routing.classify_review(report["load"], gates, cover["audited"])
        != report["decision"]
    ):
        raise Invalid("recorded decision contradicts the supplied constraints")
    return report


def recipient_next(d, i):
    title, text = call(d, i)
    if d["evidence_origin"] == "rehearsal" and d["decision"] == "PILOT_REVIEW":
        return {
            "title": (
                "This rehearsal reports that it cleared its checks.",
                "报告显示本次回放满足设定的门槛。",
            )[i],
            "next": (
                "Do not use the example to start a real pilot. A real change needs fresh matched attempts, separately audited outcomes and the actual staffed minutes.",
                "不要用样例启动真实试跑。实际变更需要重新收集两边都尝试过的工单、独立审定和真实的净人审时间。",
            )[i],
        }
    if d["decision"] == "PILOT_REVIEW":
        text = (
            "The producer reports that the evidence and staffing gates cleared. Ask Support Ops to document the monitored pilot and stop conditions in the actual change ticket. This readout neither approves it nor sends traffic.",
            "发起方报告证据与班表门槛均已满足。请客服运营负责人在变更单里记录小流量试跑、监测和停止条件。这份简报不批准上线，也不会发送流量。",
        )[i]
    if (
        d["decision"] == "AUDIT"
        and d["support"]["unknown"]
        and not any(
            g["metric"] == "unavailable_incumbent_per_100" and g["status"] == "fail"
            for g in d["gates"]
        )
    ):
        n = d["support"]["unknown"]
        text = (
            f"Ask the producer to assign the private worksheet to an independent auditor. {n:,} attempted tickets lack an audited destination. The worksheet is not in this ZIP; do not send ticket IDs or use the current queue as truth.",
            f"请发起人把私有盲审表交给独立审定人。仍有 {n:,} 张工单没有独立审定。这个 ZIP 不含盲审表；不要传工单标识，也不要把当前分组当真值。",
        )[i]
    return {"title": title, "next": Text(text).value()}


def inspect_received(blob, expect=None):
    if expect is not None and not isinstance(expect, str):
        raise Invalid("Supply the complete ZIP SHA-256 from your change ticket.")
    expected = (expect or "").strip().lower()
    if expected:
        routing.literal_digest(expected, "complete ZIP digest")
        if sha(blob) != expected:
            raise Invalid(
                "ZIP digest does not match. Get the ZIP SHA-256 from the change ticket, not the frozen-input lock digest."
            )
    try:
        digest, files = checked_brief_bytes(blob, expected or None)
    except (ValueError, OverflowError) as err:
        raise Invalid(
            "Use the shareable routing ZIP with its five intact report files. Do not use a private packet or an extracted file."
        ) from err
    if not expected:
        return {
            "verification": "internal_only",
            "notice": local(
                "The package's own checksums match. Get its separately recorded ZIP digest before using this finding.",
                "包内校验一致。先从变更单取得单独记录的 ZIP 摘要，再采用其中的结论。",
            ),
        }
    try:
        d = check_claim(parse_json(files["decision.json"]))
    except (ValueError, KeyError, TypeError, OverflowError) as err:
        raise Invalid(
            "This matching ZIP does not contain a valid routing decision. Ask its producer to regenerate the shareable brief."
        ) from err
    p = d["plan"]
    rehearsal = d["evidence_origin"] == "rehearsal"
    return {
        "verification": "digest_matches",
        "evidence_origin": d["evidence_origin"],
        "notice": local(
            "ZIP bytes match the supplied digest. No sender identity, result replay, or approval was verified.",
            "ZIP 与提供的摘要匹配。这没有验证发送人、重算结论或批准上线。",
        ),
        "timing_notice": local(
            "Minutes use the supplied shift assignments. This brief does not identify the original timestamps; ticket creation alone is intake, not review workload timing.",
            "分钟数按提供的班次计算。简报不能证明原始时间依据；工单创建时间只代表进入，不代表人审负载时间。",
        ),
        "zip_sha256": digest,
        "study": p["study"],
        "owner": p["owner_role"],
        "incumbent": p["incumbent"]["version"],
        "candidate": p["candidate"]["version"],
        "scope": local(
            "Rehearsal only · never clearance for live traffic",
            "仅为回放 · 不能作为实际放行依据",
        )
        if rehearsal
        else local(
            "Declared historical review · decision support only",
            "申报的历史评审 · 仅供决策参考",
        ),
        "state": d["decision"],
        "finding": {loc: recipient_next(d, i) for i, loc in enumerate(("en", "zh-CN"))},
        "coverage": {k: d["support"][k] for k in ("attempts", "audited", "unknown")},
    }


def browser_inspect(request):
    keys(request, PAYLOAD, "received brief request")
    bundle, expect = request["bundle"], request["expect"]
    if not isinstance(bundle, str) or not isinstance(expect, str) or len(expect) > 128:
        raise Invalid("Choose a shareable ZIP and enter its separate receipt.")
    try:
        raw = b64decode(bundle, validate=True)
    except (ValueError, UnicodeError) as err:
        raise Invalid("Could not read that local ZIP.") from err
    if len(raw) > 7 * 1024 * 1024:
        raise Invalid(
            "Studio accepts shareable ZIPs up to 7 MiB. Use the CLI for larger briefs."
        )
    return inspect_received(raw, expect)


def inspect_path(path, expect):
    return inspect_received(read_limited(path, BRIEF_MAX), expect)


def print_claim(d, lang):
    if d["verification"] == "internal_only":
        return d["notice"][lang]
    view, c = d["finding"][lang], d["coverage"]
    arm = d["incumbent"] + " → " + d["candidate"]
    role = local("Owner", "负责人")[lang]
    cover = local(
        f"{c['audited']:,} audited; {c['unknown']:,} unknown of {c['attempts']:,} attempted tickets.",
        f"共 {c['attempts']:,} 张工单：{c['audited']:,} 张已审定，{c['unknown']:,} 张未知。",
    )[lang]
    return "\n".join(
        (
            d["notice"][lang],
            d["scope"][lang],
            view["title"],
            view["next"],
            d["timing_notice"][lang],
            f"{role}: {d['owner']} · {arm}",
            cover,
        )
    )
