"""Black-box, release-artifact acceptance: two files, two phases, one immutable lock."""

import argparse
from pathlib import Path
import subprocess
import tempfile
import sys


def check(artifact):
    exe = [sys.executable, "-I", str(artifact.resolve())]

    def run(*args, code=0):
        r = subprocess.run(
            exe + list(map(str, args)), text=True, encoding="utf-8", capture_output=True
        )
        if r.returncode != code:
            raise RuntimeError(
                f"unexpected exit {r.returncode}, wanted {code}: {r.stderr}"
            )
        return r.stdout.strip()

    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        inputs = t / "study"
        lock = t / "release.lock"
        out = t / "confirmed"
        run("init", inputs, "--split")
        import json

        pol = inputs / "policy.json"
        obj = json.loads(pol.read_text(encoding="utf-8"))
        obj["study"] = "跨语言切换"
        pol.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

        h = run(
            "lock",
            "--policy",
            inputs / "policy.json",
            "--data",
            inputs / "calibration.csv",
            "--out",
            lock,
        )
        run(
            "confirm",
            "--lock",
            lock,
            "--expect",
            h,
            "--data",
            inputs / "evaluation.csv",
            "--out",
            out,
            "--ci",
            code=3,
        )
        run(
            "verify",
            out,
            "--lock",
            lock,
            "--expect",
            h,
            "--data",
            inputs / "evaluation.csv",
        )
        run(
            "confirm",
            "--lock",
            lock,
            "--expect",
            "0" * 64,
            "--data",
            inputs / "evaluation.csv",
            "--out",
            t / "invalid",
            code=1,
        )
        if (t / "invalid").exists():
            raise RuntimeError("bad lock produced a packet")
    print(
        "Sealed release protocol passed on isolated packaged Python: froze threshold, held release, replayed, rejected a changed lock."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artifact", type=Path)
    check(p.parse_args().artifact)
