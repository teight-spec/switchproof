"""Strict on-disk contracts. An invalid study never receives a verdict."""

from __future__ import annotations
import csv
import gzip
import hashlib
import io
import json
import math
import re
import zlib
from dataclasses import dataclass

MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 100_000
HEX_DIGEST = re.compile(r"[0-9a-f]{64}\Z")
FIELDS = (
    "split",
    "case_id",
    "group_id",
    "slice",
    "truth",
    "baseline",
    "baseline_score",
    "challenger",
    "challenger_score",
)
METRICS = ("delta_cost_per_100", "error_per_100", "review_per_100")


class Invalid(ValueError):
    pass


@dataclass(frozen=True)
class Row:
    split: str
    case: str
    group: str
    segment: str
    truth: str
    a: str
    a_score: float
    b: str
    b_score: float


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def literal_digest(value, where):
    if not isinstance(value, str) or not HEX_DIGEST.fullmatch(value):
        raise Invalid(
            f"{where}: supply the SHA-256 pinned independently (64 lowercase hex characters)"
        )
    return value


def to_csv(header, rows):
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue().encode()


def write_exclusive(path, blob):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(blob)


def dump(obj):
    return (
        json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode()


def keys(obj, expected, what):
    if not isinstance(obj, dict) or set(obj) != set(expected):
        raise Invalid(f"{what}: expected exactly {', '.join(expected)}")


def number(x, name, lo, hi):
    if type(x) not in (float, int) or not lo <= x <= hi or not math.isfinite(x):
        raise Invalid(f"{name} must be a finite number between {lo} and {hi}")
    return float(x)


def safe_text(v, where, limit=100):
    if (
        not isinstance(v, str)
        or not 1 <= len(v) <= limit
        or v != v.strip()
        or not v.isprintable()
        or v[0] in "=+@-"
        or any(not (c.isalnum() or c in " _.:/()-'") for c in v)
    ):
        raise Invalid(
            f"{where}: use a short printable name or opaque ID with no formula or control characters"
        )
    return v


def read_limited(path, limit):
    with path.open("rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise Invalid(f"{path.name} exceeds the {limit:,}-byte input limit")
    return data


def parse_json(raw):
    def pairs(kvs):
        d = {}
        for k, v in kvs:
            if k in d:
                raise Invalid(f"duplicate JSON key: {k!r}")
            d[k] = v
        return d

    def fail(v):
        raise Invalid("nonfinite number in JSON")

    try:
        return json.loads(
            raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=fail
        )
    except (UnicodeError, json.JSONDecodeError, RecursionError) as e:
        raise Invalid(f"invalid UTF-8 JSON: {e}") from e


def policy_from(raw):
    p = parse_json(raw)
    keys(
        p,
        (
            "schema_version",
            "study",
            "baseline",
            "challenger",
            "baseline_threshold",
            "threshold_grid",
            "required_slices",
            "confidence",
            "minimum_groups",
            "limits",
            "costs",
        ),
        "policy",
    )
    if type(p["schema_version"]) is not int or p["schema_version"] != 1:
        raise Invalid("unsupported policy schema_version")
    for k in ("study", "baseline", "challenger"):
        safe_text(p[k], k, 80)
    if p["baseline"] == p["challenger"]:
        raise Invalid("give the baseline and challenger distinct names")
    number(p["baseline_threshold"], "baseline_threshold", 0, 1)
    number(p["confidence"], "confidence", 0.5, 0.9999)
    if type(p["minimum_groups"]) is not int or not 2 <= p["minimum_groups"] <= MAX_ROWS:
        raise Invalid("minimum_groups must be an integer between 2 and 100000")
    grid = p["threshold_grid"]
    if not isinstance(grid, list) or not 1 <= len(grid) <= 31:
        raise Invalid("threshold_grid must have 1 to 31 points")
    for x in grid:
        number(x, "threshold_grid", 0, 1)
    if sorted(set(grid)) != grid:
        raise Invalid("threshold_grid must be strictly increasing")
    slices = p["required_slices"]
    if not isinstance(slices, list) or len(slices) > 12:
        raise Invalid("required_slices must be a list of up to 12 distinct names")
    for name in slices:
        safe_text(name, "required_slices", 48)
    if len(set(slices)) != len(slices):
        raise Invalid("duplicate required slice")
    keys(p["limits"], METRICS, "limits")
    for k in METRICS:
        number(
            p["limits"][k],
            k,
            -1e9 if k == METRICS[0] else 0,
            1e9 if k == METRICS[0] else 100,
        )
    c = p["costs"]
    keys(c, ("unit", "review", "wrong", "baseline_fee", "challenger_fee"), "costs")
    safe_text(c["unit"], "cost unit", 40)
    for k in ("review", "wrong", "baseline_fee", "challenger_fee"):
        number(c[k], k, 0, 1e6)
    if not c["wrong"] > 0:
        raise Invalid("wrong cost must be positive")
    return p


def load_study(path, only=None):
    try:
        if path.suffix == ".gz":
            with gzip.open(path, "rb") as f:
                raw = f.read(MAX_BYTES + 1)
        else:
            raw = read_limited(path, MAX_BYTES)
        if len(raw) > MAX_BYTES:
            raise Invalid("expanded study exceeds 32 MiB")
        reader = csv.reader(
            io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True
        )
        if tuple(next(reader, ())) != FIELDS:
            raise Invalid(f"CSV header must be {','.join(FIELDS)}")
        cases = set()
        group_splits = {}
        rows = []
        splits = set()
        slices_seen = set()
        for n, line in enumerate(reader, 2):
            if len(rows) >= MAX_ROWS:
                raise Invalid("study exceeds 100,000 rows")
            if len(line) != len(FIELDS):
                raise Invalid(f"CSV row {n}: expected {len(FIELDS)} columns")
            part, cid, g, s, y, a, acs, b, bcs = line
            if part not in {"calibration", "evaluation"}:
                raise Invalid(f"CSV row {n}: invalid split")
            if only and part != only:
                raise Invalid(f"expected {only}-only input; found another partition")
            for label, v in (
                ("case ID", cid),
                ("group ID", g),
                ("slice", s),
                ("truth", y),
                ("baseline", a),
                ("challenger", b),
            ):
                safe_text(v, f"CSV row {n} {label}", 48 if label == "slice" else 100)
            slices_seen.add(s)
            if len(slices_seen) > 128:
                raise Invalid("at most 128 slice names are supported per study")
            if cid in cases:
                raise Invalid(f"CSV row {n}: duplicate case ID")
            if group_splits.setdefault(g, part) != part:
                raise Invalid(
                    f"CSV row {n}: group crosses calibration/evaluation; possible leakage"
                )
            try:
                scores = (float(acs), float(bcs))
            except ValueError as e:
                raise Invalid(f"CSV row {n}: invalid confidence score") from e
            for x in scores:
                number(x, f"CSV row {n} score", 0, 1)
            rows.append(Row(part, cid, g, s, y, a, scores[0], b, scores[1]))
            cases.add(cid)
            splits.add(part)
        if only and splits != {only}:
            raise Invalid(f"expected nonempty {only}-only data")
        if not only and len(splits) != 2:
            raise Invalid("study must include both calibration and evaluation splits")
        return rows, sha(raw)
    except (UnicodeError, csv.Error, EOFError, gzip.BadGzipFile, zlib.error) as e:
        raise Invalid(f"invalid UTF-8 CSV or gzip stream: {e}") from e
