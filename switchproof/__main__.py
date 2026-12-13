from __future__ import annotations
import argparse
import sys
import tempfile
from pathlib import Path
from . import __version__
from .bundle import compute, materialize_sample, save_new, verify
from .contracts import Invalid
from .sealing import freeze, confirm
from . import docket_cli, routing_cli


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(1, f"{self.prog}: {message}\n")


EXIT_CODES = {"HOLD": 2, "MORE_EVIDENCE": 3, "CANARY": 0}


def _build_parser():
    parser = ArgumentParser(
        prog="switchproof",
        description="Decide whether to replace a classifier, with paired evidence.",
    )
    parser.add_argument(
        "--version", action="version", version=f"Switchproof {__version__}"
    )
    jobs = parser.add_subparsers(dest="job", required=True)
    for cmd, help_text in (
        ("run", "evaluate your own paired predictions"),
        ("example", "evaluate the bundled real multilingual study"),
    ):
        t = jobs.add_parser(cmd, help=help_text)
        if cmd == "run":
            t.add_argument("--policy", required=True, type=Path)
            t.add_argument("--data", required=True, type=Path)
        t.add_argument(
            "--out",
            required=True,
            type=Path,
            help="new directory for the decision packet",
        )
        t.add_argument(
            "--ci",
            action="store_true",
            help="exit 2 for HOLD, 3 for MORE_EVIDENCE, 0 for CANARY",
        )
    t = jobs.add_parser(
        "lock", help="freeze policy and operating point using calibration-only data"
    )
    t.add_argument("--policy", required=True, type=Path)
    t.add_argument("--data", required=True, type=Path)
    t.add_argument("--out", required=True, type=Path)
    t = jobs.add_parser(
        "confirm", help="open an evaluation-only holdout against a precommitted lock"
    )
    t.add_argument("--lock", required=True, type=Path)
    t.add_argument("--expect", required=True)
    t.add_argument("--data", required=True, type=Path)
    t.add_argument("--out", required=True, type=Path)
    t.add_argument("--ci", action="store_true")
    t = jobs.add_parser("verify", help="check integrity; optionally replay from source")
    t.add_argument("bundle", type=Path)
    t.add_argument("--lock", type=Path)
    t.add_argument("--expect")
    t.add_argument("--policy", type=Path)
    t.add_argument("--data", type=Path)
    t = jobs.add_parser("init", help="export a real example CSV and a policy to edit")
    t.add_argument("directory", type=Path)
    t.add_argument(
        "--split",
        action="store_true",
        help="write separate calibration and evaluation CSV files",
    )
    jobs.add_parser(
        "studio",
        help="open a private local browser workspace; no uploads leave this computer",
    )
    docket_cli.register(jobs)
    routing_cli.register(jobs)
    return parser


def _job_studio(_args):
    from .studio import serve

    return serve()


def _job_lock(args):
    print(freeze(args.policy, args.data, args.out))
    return 0


def _job_verify(args):
    r = verify(args.bundle, args.policy, args.data, args.lock, args.expect)
    prefix = "Replayed and verified" if args.data else "Integrity verified"
    print(f"{prefix}: {r.get('decision', 'unknown')}")
    return 0


def _job_init(args):
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        materialize_sample(t)
        data = {p.name: p.read_bytes() for p in t.iterdir()}
        if args.split:
            from .bundle import plain_sample_parts

            parts = plain_sample_parts(data.pop("paired.csv.gz"))
            data.update({k + ".csv": v for k, v in parts.items()})
        save_new(args.directory, data)
    print(f"Study files written: {args.directory}")
    return 0


def _finish_v1_packet(args, r, files):
    save_new(args.out, files)
    groups = r["split_counts"]["evaluation"]["groups"]
    print(
        f"{r['decision']} · {r['policy']['study']} · {groups:,} independent evaluation groups"
    )
    print(f"Read: {args.out / 'report.html'}")
    return EXIT_CODES[r["decision"]] if args.ci else 0


def _job_confirm(args):
    r, files = confirm(args.lock, args.expect, args.data)
    return _finish_v1_packet(args, r, files)


def _job_run(args):
    r, files = compute(args.policy, args.data)
    return _finish_v1_packet(args, r, files)


def _job_example(args):
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        materialize_sample(t)
        r, files = compute(t / "policy.json", t / "paired.csv.gz")
    return _finish_v1_packet(args, r, files)


JOBS = {
    "routing": routing_cli.dispatch,
    "docket": docket_cli.dispatch,
    "studio": _job_studio,
    "lock": _job_lock,
    "verify": _job_verify,
    "init": _job_init,
    "confirm": _job_confirm,
    "run": _job_run,
    "example": _job_example,
}


def main(argv=None):
    args = _build_parser().parse_args(argv)
    try:
        return JOBS[args.job](args)
    except (Invalid, OSError, ValueError, OverflowError) as e:
        print(f"switchproof: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Stopped.", file=sys.stderr)
        return 130


def entrypoint():
    # Pipe/file output is a stable UTF-8 interface, including on legacy Windows locales.
    for stream in (sys.stdout, sys.stderr):
        if not stream.isatty() and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    return main()


if __name__ == "__main__":
    sys.exit(entrypoint())
