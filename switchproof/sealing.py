"""Two-phase protocol: no evaluation file accepted until an immutable lock exists."""

from __future__ import annotations
import re
from . import V1_RECEIPT_VERSION as __version__
from .bundle import packet
from .contracts import (
    MAX_ROWS,
    Invalid,
    dump,
    keys,
    load_study,
    parse_json,
    policy_from,
    read_limited,
    sha,
)
from .engine import choose

HEX = re.compile(r"[0-9a-f]{64}\Z")
CHOICE = (
    "threshold",
    "delta_cost_per_100",
    "max_operational_excess",
    "sufficient",
    "eligible",
)


def fingerprint(kind, v):
    return sha((kind + "\0" + v).encode())


def make_lock(policy_path, dev_path):
    p = policy_from(read_limited(policy_path, 32768))
    rows, input_sha = load_study(dev_path, only="calibration")
    win, grid = choose(rows, p)
    lock = {
        "kind": "switchproof.calibration-lock",
        "schema_version": 1,
        "engine_version": __version__,
        "policy": p,
        "calibration_csv": input_sha,
        "winner": win,
        "choices": grid,
        "group_keys": sorted({fingerprint("group", r.group) for r in rows}),
        "case_keys": sorted({fingerprint("case", r.case) for r in rows}),
    }
    return dump(lock)


def freeze(policy_path, dev_path, target):
    blob = make_lock(policy_path, dev_path)
    # Exclusive creation avoids rewriting a previous precommit receipt.
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as f:
        f.write(blob)
    return sha(blob)


def read_lock(path, expected):
    if not isinstance(expected, str) or not HEX.fullmatch(expected):
        raise Invalid(
            "--expect must be the 64-character SHA-256 recorded before the holdout"
        )
    raw = read_limited(path, 20 * 1024 * 1024)
    if sha(raw) != expected:
        raise Invalid("policy lock SHA-256 differs from the precommitted receipt")
    obj = parse_json(raw)
    keys(
        obj,
        (
            "kind",
            "schema_version",
            "engine_version",
            "policy",
            "calibration_csv",
            "winner",
            "choices",
            "group_keys",
            "case_keys",
        ),
        "policy lock",
    )
    if (
        obj["kind"] != "switchproof.calibration-lock"
        or type(obj["schema_version"]) is not int
        or obj["schema_version"] != 1
        or obj["engine_version"] != __version__
    ):
        raise Invalid(
            "incompatible calibration lock; use the original software version"
        )
    policy_from(dump(obj["policy"]))

    def dig(x):
        return isinstance(x, str) and bool(HEX.fullmatch(x))

    if not dig(obj["calibration_csv"]):
        raise Invalid("invalid calibration CSV fingerprint")
    for k in ("group_keys", "case_keys"):
        v = obj[k]
        if (
            not isinstance(v, list)
            or not 1 <= len(v) <= MAX_ROWS
            or not all(map(dig, v))
            or sorted(set(v)) != v
        ):
            raise Invalid("invalid calibration group/case fingerprints")
    if len(obj["group_keys"]) > len(obj["case_keys"]):
        raise Invalid("invalid calibration group count")
    grid = obj["choices"]
    if not isinstance(grid, list) or len(grid) != len(obj["policy"]["threshold_grid"]):
        raise Invalid("invalid frozen operating grid")
    for v, t in zip(grid, obj["policy"]["threshold_grid"]):
        keys(v, CHOICE, "frozen threshold")
        if (
            v["threshold"] != t
            or type(v["eligible"]) is not bool
            or type(v["sufficient"]) is not bool
            or type(v["delta_cost_per_100"]) not in (float, int)
            or type(v["max_operational_excess"]) not in (float, int)
        ):
            raise Invalid("invalid frozen threshold values")
    if obj["winner"] not in grid:
        raise Invalid("frozen operating point not found in declared grid")
    return obj


def confirm(lock_path, expected, evaluation_path):
    lock = read_lock(lock_path, expected)
    rows, source = load_study(evaluation_path, only="evaluation")
    groups = set(lock["group_keys"])
    cases = set(lock["case_keys"])
    for row in rows:
        if (
            fingerprint("group", row.group) in groups
            or fingerprint("case", row.case) in cases
        ):
            raise Invalid(
                "evaluation overlaps the sealed calibration study; replace the holdout"
            )
    return packet(lock["policy"], rows, source, sealed=lock, lock_sha=expected)
