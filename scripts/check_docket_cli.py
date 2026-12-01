"""Artifact acceptance across platforms, including both licensed reference outcomes."""

from __future__ import annotations
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile


def test(artifact):
    exe = (sys.executable, "-I", str(artifact.resolve()), "docket")

    def run(*args, exit=0):
        r = subprocess.run(
            [*exe, *map(str, args)], encoding="utf-8", capture_output=True
        )
        if r.returncode != exit:
            raise RuntimeError(
                f"{args[0]} expected {exit}, got {r.returncode}: {r.stderr}"
            )
        return r.stdout.strip()

    with tempfile.TemporaryDirectory() as tmp:
        here = Path(tmp)
        for scenario, expected in (("clean", "READY_FOR_CANARY"), ("adverse", "HOLD")):
            inputs = here / f"{scenario}-inputs"
            path = here / f"{scenario}-ledger"
            report = here / f"{scenario}-report"
            run("inputs", "--scenario", scenario, "--out", inputs)
            anchor = run(
                "new",
                "--plan",
                inputs / "plan.json",
                "--calibration",
                inputs / "calibration.csv.gz",
                "--out",
                path,
            )
            head = anchor

            def visit(step, *args, exit=0):
                return run(
                    step, path, "--anchor", anchor, "--head", head, *args, exit=exit
                )

            for win in ("shadow-a", "shadow-b"):
                a = inputs / f"{win}.attempts.csv.gz"
                y = inputs / f"{win}.labels.csv.gz"
                head = visit("capture", "--window", win, "--attempts", a)
                head = visit("close", "--window", win, "--attempts", a, "--labels", y)
            pre = json.loads(visit("verify", "--exports", inputs))
            assert (
                pre["replayed"]
                and pre["verified_receipts"] == 4
                and pre["evidence_state"] == expected
            )
            if scenario == "adverse":
                visit(
                    "record",
                    "--result",
                    "accept-for-canary",
                    "--reference",
                    "refuse-unsafe-study",
                    exit=1,
                )
                head = visit("record", "--result", "hold", "--reference", "sample-hold")
            else:
                head = visit(
                    "record",
                    "--result",
                    "accept-for-canary",
                    "--reference",
                    "sample-accepted",
                )
            visit("report", "--exports", inputs, "--out", report)
            d = json.loads((report / "summary.json").read_text(encoding="utf-8"))
            assert (
                d["evidence_origin"] == "replay"
                and sum(w["metrics"]["attempts"] for w in d["windows"]) == 1797
            )
            assert d["windows"][1]["metrics"]["observed_labels"] == (
                560 if scenario == "adverse" else 839
            )
            assert d["disposition"]["disposition"] == (
                "hold" if scenario == "adverse" else "accept-for-canary"
            )
            z = here / (scenario + ".zip")
            visit("archive", "--out", z)
            with ZipFile(z) as zipfile:
                assert set(zipfile.namelist()) == {
                    "launch.lock.json",
                    "0001.json",
                    "0002.json",
                    "0003.json",
                    "0004.json",
                    "0005.json",
                    "DATA-NOTICE.txt",
                }
            data = here / f"{scenario}-pack"
            run("example", "--scenario", scenario, "--out", data)
            packed = json.loads((data / "summary.json").read_text(encoding="utf-8"))
            assert packed["verdict"] == expected and "Creative Commons" in (
                data / "DATA-NOTICE.txt"
            ).read_text(encoding="utf-8")
    print(
        "Accepted clean, blocked adverse, verified and replayed both dockets from an isolated artifact."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifact", type=Path)
    test(p.parse_args().artifact)
