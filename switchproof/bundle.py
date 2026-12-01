"""Generate, verify and independently replay a deterministic release packet."""

from __future__ import annotations
import csv
import io
import shutil
import tempfile
from pathlib import Path
from importlib.resources import files as resources
from . import V1_RECEIPT_VERSION as __version__
from .contracts import (
    Invalid,
    dump,
    keys,
    load_study,
    parse_json,
    policy_from,
    read_limited,
    sha,
)
from .engine import analyze
from .report import render, render_zh

OUTPUTS = (
    "DATA-NOTICE.txt",
    "changes.csv",
    "decision.json",
    "decision.zh.html",
    "report.html",
)


def rounded(obj):
    if type(obj) is float:
        x = round(obj, 9)
        return 0.0 if x == 0 else x
    if isinstance(obj, list):
        return [rounded(i) for i in obj]
    if isinstance(obj, dict):
        return {k: rounded(v) for k, v in obj.items()}
    return obj


def compute(policy_path, data_path):
    p = policy_from(read_limited(policy_path, 32768))
    rows, source = load_study(data_path)
    return packet(p, rows, source)


def packet(p, rows, source, sealed=None, lock_sha=None):
    report, ledger = analyze(rows, p, sealed)
    report["protocol"] = "sealed_holdout" if sealed else "combined_input"

    report = rounded(report)
    # Preserve the declared input policy verbatim in numerical precision; rounded values are outputs.
    report["policy"] = p
    report.update(
        {
            "engine_version": __version__,
            "input_sha256": {"expanded_csv": source, "canonical_policy": sha(dump(p))},
        }
    )
    if sealed:
        report["input_sha256"]["calibration_csv"] = sealed["calibration_csv"]
        report["input_sha256"]["policy_lock"] = lock_sha
    content = io.StringIO(newline="")
    w = csv.writer(content, lineterminator="\n")
    w.writerow(
        (
            "case_id",
            "group_id",
            "slice",
            "truth",
            "baseline",
            "challenger",
            "baseline_action",
            "challenger_action",
            "baseline_score",
            "challenger_score",
            "extra_cost",
        )
    )
    w.writerows(ledger)
    sample = resources("switchproof").joinpath("sample")
    known_source = parse_json(sample.joinpath("provenance.json").read_bytes())[
        "paired_csv_sha256"
    ]
    known_eval = plain_sample_parts(sample.joinpath("paired.csv.gz").read_bytes())[
        "evaluation"
    ]
    if source == known_source or source == sha(known_eval):
        notice = (
            sample.joinpath("NOTICE.md").read_text(encoding="utf-8")
            + "\n"
            + sample.joinpath("LICENSE-CC-BY-4.0.txt").read_text(encoding="utf-8")
        )
        report["data_attribution"] = (
            "Derived from Amazon MASSIVE 1.0 / SLURP; CC BY 4.0. See DATA-NOTICE.txt."
        )
    else:
        notice = (
            "Generated from supplied predictions. This packet contains labels and opaque IDs. "
            "No data license or right to redistribute is inferred. Check rights and privacy before sharing. "
            "If this is an edited subset of the bundled MASSIVE study, retain its CC BY 4.0 attribution.\n"
        )
        report["data_attribution"] = (
            "Supplied study; source and redistribution rights must be recorded by its owner."
        )
    files = {
        "DATA-NOTICE.txt": notice.encode(),
        "changes.csv": content.getvalue().encode(),
        "decision.json": dump(report),
        "report.html": render(report).encode(),
        "decision.zh.html": render_zh(report).encode(),
    }
    manifest = {
        "kind": "switchproof.receipt",
        "schema_version": 1,
        "engine_version": __version__,
        "files": {k: sha(v) for k, v in files.items()},
        "inputs": report["input_sha256"],
    }
    files["manifest.json"] = dump(manifest)
    return report, files


def save_new(out, files):
    out = Path(out)
    if out.exists() or out.is_symlink():
        raise Invalid("destination already exists; choose a new output directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=".switchproof-", dir=out.parent))
    try:
        for name, data in files.items():
            (staging / name).write_bytes(data)
        # Atomic publication of the complete packet; never replace an existing nonempty directory.
        if out.exists() or out.is_symlink():
            raise Invalid("destination appeared during evaluation")
        staging.rename(out)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def verify(out, policy_path=None, data_path=None, lock_path=None, expected=None):
    if not out.is_dir() or out.is_symlink():
        raise Invalid("bundle must be a real directory")
    expected_files = set(OUTPUTS) | {"manifest.json"}
    actual = {p.name for p in out.iterdir()}
    missing = expected_files - actual
    if actual - expected_files - {".DS_Store"}:
        raise Invalid(
            "packet includes an unverified extra file; verify or share a clean copy"
        )
    if missing:
        raise Invalid(f"bundle missing {', '.join(sorted(missing))}")
    for k in (*OUTPUTS, "manifest.json"):
        if not (out / k).is_file() or (out / k).is_symlink():
            raise Invalid(f"not a regular bundle file: {k}")
    manifest = parse_json(read_limited(out / "manifest.json", 32768))
    keys(
        manifest,
        ("kind", "schema_version", "engine_version", "files", "inputs"),
        "manifest",
    )
    if (
        manifest["kind"] != "switchproof.receipt"
        or type(manifest["schema_version"]) is not int
        or manifest["schema_version"] != 1
    ):
        raise Invalid("unexpected manifest format")
    names = manifest["files"]
    keys(names, OUTPUTS, "manifest files")
    input_keys = {"expanded_csv", "canonical_policy"}
    if isinstance(manifest["inputs"], dict) and "policy_lock" in manifest["inputs"]:
        input_keys |= {"calibration_csv", "policy_lock"}
    keys(manifest["inputs"], input_keys, "manifest inputs")
    for k in OUTPUTS:
        if sha(read_limited(out / k, 48 * 1024 * 1024)) != names[k]:
            raise Invalid(f"checksum mismatch: {k}")
    report = parse_json(read_limited(out / "decision.json", 4 * 1024 * 1024))
    if (
        not isinstance(report, dict)
        or report.get("input_sha256") != manifest["inputs"]
        or report.get("engine_version") != manifest["engine_version"]
    ):
        raise Invalid("decision and integrity receipt disagree")
    if any((policy_path, data_path, lock_path, expected)):
        if (
            not data_path
            or bool(policy_path) == bool(lock_path)
            or bool(lock_path) != bool(expected)
        ):
            raise Invalid(
                "replay needs --data and either --policy or both --lock and --expect"
            )
        if lock_path:
            from .sealing import confirm

            _, files = confirm(lock_path, expected, data_path)
        else:
            _, files = compute(policy_path, data_path)
        if files["manifest.json"] != (out / "manifest.json").read_bytes():
            raise Invalid("replay did not reproduce the exact packet")
    return report


def materialize_sample(path):
    import importlib.resources as resources

    root = resources.files("switchproof").joinpath("sample")
    for name in ("paired.csv.gz", "policy.json"):
        (path / name).write_bytes(root.joinpath(name).read_bytes())


def plain_sample_parts(compressed):
    # Only for our fixed, generated CSV; no quoted line breaks or delimiters in the split field.
    import gzip

    raw = gzip.decompress(compressed)
    header, *body = raw.splitlines(keepends=True)
    return {
        s: header
        + b"".join(line for line in body if line.startswith(s.encode() + b","))
        for s in ("calibration", "evaluation")
    }
