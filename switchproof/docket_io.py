"""Portable packet for a reader: only validated JSON receipt files enter the Studio."""

from __future__ import annotations
from importlib.resources import files
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, BadZipFile
import zlib
from .contracts import Invalid, dump, sha, parse_json
from .docket import (
    ROOT,
    EVENT_LIMIT,
    EVENT_FILE,
    close_window,
    create,
    load,
    replay,
    seal_capture,
    sign,
    leaf,
)
from .docket_view import packet, summary

READER_BYTES = 42 * 1024 * 1024
STUDY = ("clean", "adverse")
SAFE_ASSETS = (
    "calibration.csv.gz",
    "shadow-a.attempts.csv.gz",
    "shadow-a.labels.csv.gz",
    "shadow-b.attempts.csv.gz",
    "shadow-b.labels.csv.gz",
)
NOTICE = (
    "This UCI replay uses actual classifier predictions. Clocks, service failures, missing labels and masked inputs are simulated. "
    "The 1,797 feature arrays come from 13 held-out writers without per-writer IDs. Intervals assume independent source groups; "
    "this is not writer-level validation or release evidence for a real system."
)


def bundled_reference(state):
    asset = files("switchproof").joinpath("sample", "optdigits")
    ref = parse_json(asset.joinpath("reference.json").read_bytes())
    known = ref["expanded_csv_sha256"]
    if state.calibration["input_sha256"] != known["clean"]["calibration"]:
        return None, None
    remaining = list(known.values())
    for event in state.events:
        record = event["record"]
        window = event["window"]
        if event["step"] == "review":
            continue
        remaining = [
            k
            for k in remaining
            if k.get(window + ".attempts") == record["telemetry_sha256"]
        ]
        if event["step"] == "close":
            remaining = [
                k
                for k in remaining
                if k.get(window + ".labels") == record["labels_sha256"]
            ]
    credit = (
        asset.joinpath("NOTICE.md").read_text(encoding="utf-8")
        + "\n"
        + asset.joinpath("LICENSE-CC-BY-4.0.txt").read_text(encoding="utf-8")
    )
    note = (
        NOTICE
        if remaining and state.launch["evidence_origin"] == "replay"
        else (
            "Calibration uses UCI Optdigits; later exports are not attested as the packaged replay. "
            "This report does not verify the origin of other supplied data."
        )
    )
    return note, credit


def archive(folder, state, attribution=None):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        for name in (ROOT, *(f"{i:04d}.json" for i in range(1, len(state.events) + 1))):
            i = ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            i.compress_type = ZIP_DEFLATED
            blob = leaf(folder / name, EVENT_LIMIT)
            expected = state.anchor if name == ROOT else state.hashes[int(name[:4]) - 1]
            if sha(blob) != expected:
                raise Invalid(
                    "docket changed after verification; reopen at the pinned head"
                )
            z.writestr(i, blob)
        if attribution is not None:
            i = ZipInfo("DATA-NOTICE.txt", (2020, 1, 1, 0, 0, 0))
            i.compress_type = ZIP_DEFLATED
            z.writestr(i, attribution.encode())
    return buf.getvalue()


def archive_summary(blob, anchor, head):
    try:
        with TemporaryDirectory() as temp, ZipFile(BytesIO(blob)) as z:
            p = Path(temp)
            info = z.infolist()
            if (
                not 1 <= len(info) <= 18
                or sum(f.file_size for f in info) > READER_BYTES
            ):
                raise Invalid(
                    "archive exceeds the Studio reader limit; use CLI report for this docket"
                )
            names = set()
            attribution = None
            for obj in info:
                name = obj.filename
                if (
                    name in names
                    or (
                        name not in (ROOT, "DATA-NOTICE.txt")
                        and not EVENT_FILE.fullmatch(name)
                    )
                    or obj.flag_bits & 1
                    or obj.file_size > EVENT_LIMIT
                ):
                    raise Invalid(
                        "archive must contain only unique, unlocked, bounded docket receipt files"
                    )
                names.add(name)
                with z.open(obj) as r:
                    data = r.read(EVENT_LIMIT + 1)
                    if len(data) != obj.file_size or len(data) > EVENT_LIMIT:
                        raise Invalid("incomplete archive receipt")
                if name == "DATA-NOTICE.txt":
                    if len(data) > 32768:
                        raise Invalid("data notice exceeds its text limit")
                    attribution = data.decode("utf-8")
                else:
                    (p / name).write_bytes(data)
            state = load(p, anchor, head)
            origin, default = bundled_reference(state)
            return summary(
                state, head_matched=True, provenance=origin
            ), attribution or default
    except (
        BadZipFile,
        zlib.error,
        NotImplementedError,
        RuntimeError,
        EOFError,
        UnicodeError,
    ) as e:
        raise Invalid("unreadable docket ZIP") from e


def assets(scenario, folder):
    if scenario not in STUDY:
        raise Invalid("choose clean or adverse")
    r = files("switchproof").joinpath("sample", "optdigits")
    folder.mkdir(exist_ok=True, parents=True)
    for name in SAFE_ASSETS:
        (folder / name).write_bytes(r.joinpath(scenario, name).read_bytes())
    for name in ("plan.json", "reference.json", "NOTICE.md"):
        (folder / name).write_bytes(r.joinpath(name).read_bytes())
    (folder / "LICENSE-CC-BY-4.0.txt").write_bytes(
        r.joinpath("LICENSE-CC-BY-4.0.txt").read_bytes()
    )
    return folder


def fixture(scenario):
    with TemporaryDirectory() as temp:
        p = Path(temp)
        data = assets(scenario, p / "inputs")
        folder = p / "docket"
        anchor = create(data / "plan.json", data / "calibration.csv.gz", folder)
        h = anchor
        for name in ("shadow-a", "shadow-b"):
            att = data / (name + ".attempts.csv.gz")
            labels = data / (name + ".labels.csv.gz")
            h = seal_capture(folder, anchor, h, name, att)
            h = close_window(folder, anchor, h, name, att, labels)
        state = load(folder, anchor, h)
        if scenario == "clean" and state.verdict == "READY_FOR_CANARY":
            h = sign(folder, anchor, h, "accept-for-canary", "optical-replay-clean")
        elif scenario == "adverse" and state.verdict == "HOLD":
            h = sign(folder, anchor, h, "hold", "optical-replay-adverse")
        state = replay(load(folder, anchor, h), data)
        doc = summary(state, replayed=True, head_matched=True, provenance=NOTICE)
        attribution = (
            (data / "NOTICE.md").read_text(encoding="utf-8")
            + "\n"
            + (data / "LICENSE-CC-BY-4.0.txt").read_text(encoding="utf-8")
        )
        return doc, packet(doc, attribution) | {
            "docket.zip": archive(folder, state, attribution),
            "pins.json": dump({"anchor": anchor, "head": h}),
            "source-reference.json": (data / "reference.json").read_bytes(),
        }
