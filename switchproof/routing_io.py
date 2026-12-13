"""Routing evidence assets and explicitly separated share/private packets."""

from __future__ import annotations
import base64
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, BadZipFile
import zlib
from tempfile import TemporaryDirectory
from . import routing
from .contracts import Invalid, keys, parse_json, read_limited, sha
from .routing_view import report
from .routing_intake import preflight

ASSET = "banking_routing"
SCENARIOS = ("normal", "constrained", "incomplete")
BODY_INPUTS = ("tickets", "incumbent", "candidate")
NOTICE = (
    "BANKING77-trained models on held-out public intent data. Review desks, timestamps, "
    "net staffing and omitted labels are rehearsed conditions, not live helpdesk logs or cost savings."
)
NATIVE = (
    "tickets.csv.gz",
    "incumbent.csv.gz",
    "candidate.csv.gz",
    "audits.csv.gz",
    "partial-audits.csv.gz",
    "sanitized-export.csv",
    "intake-schedule.csv",
    "policy.json",
    "staffing-normal.csv",
    "staffing-constrained.csv",
    "taxonomy.json",
    "provenance.json",
    "NOTICE.md",
    "LICENSE-CC-BY-4.0.txt",
)


def asset_dir():
    return files("switchproof").joinpath("sample", ASSET)


def materialize(folder):
    folder.mkdir(parents=True, exist_ok=True)
    a = asset_dir()
    for name in NATIVE:
        (folder / name).write_bytes(a.joinpath(name).read_bytes())
    return folder


def stated_origin(o):
    reference = parse_json(asset_dir().joinpath("provenance.json").read_bytes())
    expected = reference["derived_expanded_sha256"]
    found = [
        k for k, v in o["input_sha256"].items() if k in BODY_INPUTS and v == expected[k]
    ]
    if not found:
        return "", None
    note = (
        NOTICE
        if len(found) == len(BODY_INPUTS) and o["plan"]["origin"] == "rehearsal"
        else "Some inputs match packaged BANKING77-derived outputs. Other inputs are not attested as part of that rehearsal."
    )
    credit = (
        asset_dir().joinpath("NOTICE.md").read_text(encoding="utf-8")
        + "\n"
        + asset_dir().joinpath("LICENSE-CC-BY-4.0.txt").read_text(encoding="utf-8")
    )
    return credit, note


def make_packet(raw, expected, tickets, inc, candidate, labels, additional=None):
    o, audit, failures = routing.assess(raw, expected, tickets, inc, candidate, labels)
    credit, origin = stated_origin(o)
    o["provenance"] = origin
    o["evidence_origin"] = (
        "rehearsal" if origin or o["plan"]["origin"] == "rehearsal" else "historical"
    )
    if additional:
        credit += ("\n\n" if credit else "") + additional
    if not credit:
        credit = "The authors did not infer a data license. This brief contains aggregates and input hashes; check source permissions before redistributing. Worklists are internal."
    shared = report(o, credit)
    private = {
        "private-blind-audit.csv": audit,
        "private-confirmed-errors.csv": failures,
    }
    return o, shared, private


def scenario(name):
    if name not in SCENARIOS:
        raise Invalid("unknown source rehearsal")
    with TemporaryDirectory() as tmp:
        p = materialize(Path(tmp))
        files = [p / (x + ".csv.gz") for x in BODY_INPUTS]
        staffing = p / (
            "staffing-constrained.csv"
            if name == "constrained"
            else "staffing-normal.csv"
        )
        labels = p / (
            "partial-audits.csv.gz" if name == "incomplete" else "audits.csv.gz"
        )
        raw = routing.create_lock(p / "policy.json", staffing, *files)
        return make_packet(raw, sha(raw), *files, labels)


def save_uploaded(doc, key, folder):
    blob = base64.b64decode(doc[key], validate=True)
    gz = blob[:2] == b"\x1f\x8b"
    path = folder / (key + (".csv.gz" if gz else ".csv"))
    path.write_bytes(blob)
    return path, len(blob)


@contextmanager
def browser_intake(payload):
    keys(payload, ("policy", "staffing", *BODY_INPUTS), "routing intake")
    if any(not isinstance(v, str) for v in payload.values()):
        raise Invalid("expected ordinary policy text and local CSVs")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        total = 0
        policy = payload["policy"].encode()
        if len(policy) > 32768:
            raise Invalid("routing policy exceeds 32 KiB")
        ordered = []
        for key in ("staffing", *BODY_INPUTS):
            p, n = save_uploaded(payload, key, root)
            ordered.append(p)
            total += n
        if total > 7 * 1024 * 1024:
            raise Invalid(
                "intake exceeds the Studio's 7 MiB combined file limit; use the CLI"
            )
        pol = root / "policy.json"
        pol.write_bytes(policy)
        yield pol, *ordered


def browser_prep(payload):
    with browser_intake(payload) as paths:
        return routing.create_lock(*paths)


def browser_preflight(payload):
    with browser_intake(payload) as paths:
        return preflight(*paths)


def browser_resume(payload):
    keys(payload, ("lock", "expect", *BODY_INPUTS), "resume review")
    if any(not isinstance(v, str) for v in payload.values()):
        raise Invalid("invalid resume inputs")
    blob = payload["lock"].encode()
    state, staff = routing.verified(blob, payload["expect"])
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        paths = []
        sizes = 0
        for k in BODY_INPUTS:
            p, n = save_uploaded(payload, k, root)
            paths.append(p)
            sizes += n
        if sizes > 7 * 1024 * 1024:
            raise Invalid("review inputs exceed 7 MiB; use CLI")
        r, a, b, source = routing.inputs(state["plan"], staff, *paths)
        if any(v != state["inputs"][k] for k, v in source.items()) or state[
            "tally"
        ] != {
            "attempts": len(r),
            "incumbent_receipts": len(a),
            "candidate_receipts": len(b),
        }:
            raise Invalid(
                "resume requires the exact attempted roster and model exports named in the lock"
            )
        return blob


def browser_assess(payload):
    keys(payload, ("lock", "expect", *BODY_INPUTS, "audit"), "routing review")
    audits = payload["audit"]
    if (
        any(not isinstance(payload[k], str) for k in ("lock", "expect", *BODY_INPUTS))
        or not isinstance(audits, list)
        or len(audits) > 8
        or not all(isinstance(v, str) for v in audits)
    ):
        raise Invalid("invalid review or audit file inputs")
    raw = payload["lock"].encode()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        sizes = 0
        ordered = []
        for key in BODY_INPUTS:
            path, n = save_uploaded(payload, key, root)
            sizes += n
            ordered.append(path)
        y = []
        for j, b in enumerate(audits):
            name = f"audit-{j}"
            path, n = save_uploaded({name: b}, name, root)
            sizes += n
            y.append(path)
        if sizes > 7 * 1024 * 1024:
            raise Invalid(
                "review exceeds the Studio's 7 MiB combined file limit; use the CLI"
            )
        return make_packet(raw, payload["expect"], *ordered, y)


BRIEF_FILES = (
    "review.html",
    "review.zh.html",
    "decision.json",
    "DATA-NOTICE.txt",
    "SHA256.json",
)


BRIEF_MAX = 8 * 1024 * 1024


BRIEF_MEMBER_MAX = 4 * 1024 * 1024


def _read_brief_zip_members(blob):
    with ZipFile(BytesIO(blob)) as zf:
        entries = zf.infolist()
        invalid_shape = (
            len(entries) != len(BRIEF_FILES)
            or {x.filename for x in entries} != set(BRIEF_FILES)
            or any(x.flag_bits & 1 or x.file_size > BRIEF_MEMBER_MAX for x in entries)
        )
        if invalid_shape:
            raise Invalid(
                "ZIP must contain only the expected shareable brief files; no internal sheets"
            )
        files = {}
        for entry in entries:
            with zf.open(entry) as handle:
                data = handle.read(BRIEF_MEMBER_MAX + 1)
            if len(data) != entry.file_size:
                raise Invalid("incomplete brief member")
            files[entry.filename] = data
        return files


def checked_brief_bytes(blob, expected=None, truth=None):
    if len(blob) > BRIEF_MAX:
        raise Invalid("shareable brief exceeds 8 MiB")
    d = sha(blob)
    if expected is not None:
        routing.literal_digest(expected, "brief ZIP")
        if d != expected:
            raise Invalid("brief ZIP differs from the independently recorded digest")
    try:
        files = _read_brief_zip_members(blob)
    except (BadZipFile, EOFError, RuntimeError, NotImplementedError, zlib.error) as e:
        raise Invalid("unreadable shareable brief ZIP") from e

    recorded = parse_json(files["SHA256.json"])
    if recorded != {k: sha(v) for k, v in files.items() if k != "SHA256.json"}:
        raise Invalid("brief member changed or has no receipt")
    if truth is not None and files != truth:
        raise Invalid("brief archive does not match exact replay")
    return d, files


def check_brief(path, expected=None, truth=None):
    return checked_brief_bytes(read_limited(path, BRIEF_MAX), expected, truth)[0]


def packet_exact(folder, shared, private=None):
    for name, blob in (shared | (private or {})).items():
        path = folder / name
        if (
            not path.is_file()
            or path.is_symlink()
            or read_limited(path, 32 * 1024 * 1024) != blob
        ):
            raise Invalid(f"report could not be exactly reproduced: {name}")
    if (folder / "shareable-brief.zip").exists():
        check_brief(folder / "shareable-brief.zip", truth=shared)
