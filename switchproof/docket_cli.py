"""Actions for offline docket authoring and review."""

from pathlib import Path
from tempfile import TemporaryDirectory
from . import docket
from .assembly import assemble
from .contracts import dump, read_limited
from .bundle import save_new
from .docket_view import packet, summary
from .docket_io import assets, archive, fixture, STUDY, bundled_reference


def register(jobs):
    sub = jobs.add_parser(
        "docket", help="freeze, gather and review several fixed shadow windows"
    )
    steps = sub.add_subparsers(dest="docket_job", required=True)
    a = steps.add_parser(
        "new",
        help="freeze a plan and calibration; record the returned anchor independently",
    )
    a.add_argument("--plan", type=Path, required=True)
    a.add_argument("--calibration", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    for command, help in (
        ("capture", "record paired attempts without reading any truth"),
        (
            "assemble",
            "join a roster with both result exports, preserving absent receipts",
        ),
        ("close", "score the exact capture using labels as of the frozen cutoff"),
        ("record", "record a separate manual disposition and close the docket"),
        (
            "verify",
            "verify a pinned history and optionally replay from original inputs",
        ),
        (
            "report",
            "generate a standalone bilingual decision brief without the raw exports",
        ),
        (
            "archive",
            "produce a zip of the verified docket for the offline Studio reader",
        ),
    ):
        a = steps.add_parser(command, help=help)
        a.add_argument("folder", type=Path, help="docket directory")
        a.add_argument(
            "--anchor",
            required=True,
            help="SHA-256 of the initial lock, recorded at freeze",
        )
        a.add_argument(
            "--head",
            required=True,
            help="current independently recorded SHA-256; initially the anchor",
        )
        if command in ("capture", "close"):
            a.add_argument("--window", required=True)
            a.add_argument("--attempts", required=True, type=Path)
        if command == "assemble":
            a.add_argument("--window", required=True)
            for key in ("roster", "baseline", "challenger", "out"):
                a.add_argument("--" + key, type=Path, required=True)
        if command == "close":
            a.add_argument("--labels", required=True, type=Path)
        if command == "record":
            a.add_argument("--result", required=True, choices=docket.USER_SIGNS)
            a.add_argument(
                "--reference", required=True, help="short nonpersonal release record ID"
            )
        if command in ("verify", "report"):
            a.add_argument(
                "--exports",
                type=Path,
                help="original calibration, attempt, and label files for exact replay",
            )
        if command in ("report", "archive"):
            a.add_argument("--out", required=True, type=Path)
            a.add_argument(
                "--attribution",
                type=Path,
                help="retain the source/license notice for your own data",
            )
    for command, help in (
        (
            "example",
            "replay the actual bundled UCI comparator; simulated service conditions",
        ),
        ("inputs", "export a working plan and example data to adapt"),
    ):
        a = steps.add_parser(command, help=help)
        a.add_argument("--scenario", choices=STUDY, default="adverse")
        a.add_argument("--out", required=True, type=Path)


def dispatch(a):
    job = a.docket_job
    if job == "new":
        print(docket.create(a.plan, a.calibration, a.out))
        return 0
    if job == "example":
        doc, data = fixture(a.scenario)
        save_new(a.out, data)
        print(
            f"{doc['verdict']} · measured predictions, simulated serving scenario. Read: {a.out / 'review.html'}"
        )
        return 0
    if job == "inputs":
        with TemporaryDirectory() as tmp:
            p = assets(a.scenario, Path(tmp))
            save_new(a.out, {f.name: f.read_bytes() for f in p.iterdir()})
        print(a.out)
        return 0
    if job == "assemble":
        s = docket.load(a.folder, a.anchor, a.head)
        w = docket.check_window(s, "capture", a.window)
        save_new(a.out, assemble(s.launch, w, a.roster, a.baseline, a.challenger))
        print(a.out / (w["name"] + ".attempts.csv"))
        return 0
    if job == "capture":
        print(docket.seal_capture(a.folder, a.anchor, a.head, a.window, a.attempts))
        return 0
    if job == "close":
        print(
            docket.close_window(
                a.folder, a.anchor, a.head, a.window, a.attempts, a.labels
            )
        )
        return 0
    if job == "record":
        print(docket.sign(a.folder, a.anchor, a.head, a.result, a.reference))
        return 0
    state = docket.load(a.folder, a.anchor, a.head)
    origin, attribution = bundled_reference(state)
    more = getattr(a, "attribution", None)
    if more:
        declared = read_limited(more, 8192).decode("utf-8")
        attribution = (attribution + "\n\n" if attribution else "") + declared
    if job == "archive":
        blob = archive(a.folder, state, attribution)
        # Exclusive creation; an older reader copy is never overwritten.
        with a.out.open("xb") as out:
            out.write(blob)
        print(a.out)
        return 0
    checked = a.exports is not None
    if checked:
        docket.replay(state, a.exports)
    doc = summary(state, replayed=checked, head_matched=True, provenance=origin)
    if job == "report":
        save_new(a.out, packet(doc, attribution))
        print(f"{state.verdict} · {a.out / 'review.html'}")
    else:
        print(
            dump(
                {
                    "anchor": state.anchor,
                    "head": state.head,
                    "verified_receipts": len(state.events),
                    "replayed": checked,
                    "evidence_state": state.verdict,
                    "disposition": state.disposition,
                }
            ).decode(),
            end="",
        )
    return 0
