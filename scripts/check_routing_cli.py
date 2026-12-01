"""Packaged routing acceptance for each shipped OS, without any team data or API keys."""

import argparse
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256


def inspect(artifact):
    exe = (sys.executable, "-I", str(artifact.resolve()), "routing")

    def run(*args, exit=0):
        r = subprocess.run(
            [*exe, *map(str, args)], encoding="utf-8", capture_output=True
        )
        if r.returncode != exit:
            raise RuntimeError(
                f"{args[0]} expected {exit} but got {r.returncode}: {r.stderr}"
            )
        return r.stdout.strip()

    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        exports = root / "team sources"
        run("inputs", "--out", exports)
        adapted = root / "roster"
        run(
            "adapt",
            "--export",
            exports / "sanitized-export.csv",
            "--schedule",
            exports / "intake-schedule.csv",
            "--out",
            adapted,
        )
        tickets = adapted / "tickets.csv"
        assert tickets.read_bytes() == gzip.decompress(
            (exports / "tickets.csv.gz").read_bytes()
        )
        args = (
            "--tickets",
            tickets,
            "--incumbent",
            exports / "incumbent.csv.gz",
            "--candidate",
            exports / "candidate.csv.gz",
        )
        for scene, flag, staff, audit in (
            ("normal", "PILOT_REVIEW", "staffing-normal.csv", "audits.csv.gz"),
            (
                "constraint",
                "STOP_CAPACITY",
                "staffing-constrained.csv",
                "audits.csv.gz",
            ),
            ("sparse", "AUDIT", "staffing-normal.csv", "partial-audits.csv.gz"),
        ):
            lock = root / (scene + ".lock")
            p = root / (scene + "-packet")
            key = run(
                "prepare",
                *args,
                "--policy",
                exports / "policy.json",
                "--staffing",
                exports / staff,
                "--out",
                lock,
            )
            assert key == sha256(lock.read_bytes()).hexdigest()
            evidence = (
                "--lock",
                lock,
                "--expect",
                key,
                *args,
                "--audit",
                exports / audit,
            )
            run(
                "assess", *evidence, "--out", p, "--ci", exit=3
            )  # public sample refuses production readiness even on all-pass
            doc = json.loads((p / "decision.json").read_text(encoding="utf-8"))
            assert (
                doc["decision"] == flag
                and doc["evidence_origin"] == "rehearsal"
                and doc["support"]["attempts"] == 1898
            )
            assert "Creative Commons" in (p / "DATA-NOTICE.txt").read_text(
                encoding="utf-8"
            )
            run("verify", *evidence, "--packet", p)
            share = p / "shareable-brief.zip"
            public_sha = sha256(share.read_bytes()).hexdigest()
            run("check-brief", share, "--expect", public_sha)
            assert (
                json.loads(run("inspect-brief", share, "--json", exit=3))[
                    "verification"
                ]
                == "internal_only"
            )
            run("inspect-brief", share, "--expect", key, exit=1)
            received = json.loads(
                run("inspect-brief", share, "--expect", public_sha, "--json")
            )
            assert (
                received["zip_sha256"] == public_sha
                and received["state"] == flag
                and received["evidence_origin"] == "rehearsal"
                and received["coverage"]["attempts"] == 1898
            )
            assert "only" in received["scope"]["en"]
            o = root / (scene + "-share-only")
            o.mkdir()
            with ZipFile(share) as z:
                assert all("private" not in m for m in z.namelist())
                for name in z.namelist():
                    (o / name).write_bytes(z.read(name))
            run("verify", *evidence, "--packet", o, "--share-only")
    print(
        "Packaged v3 acceptance passed: concurrent intake, freeze, full and partial review, staffing stop, exact replay and public-only handoff."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifact", type=Path)
    inspect(p.parse_args().artifact)
