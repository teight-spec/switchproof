"""Local synthetic scale check. Values are not model or production benchmarks."""

from __future__ import annotations
import argparse
import csv
import json
import platform
import sys
import tempfile
import time
from pathlib import Path

# Run from checked-out source without installing a package.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from switchproof import docket  # noqa: E402
from switchproof.docket_io import assets  # noqa: E402
from switchproof.shadow import ATTEMPT_FIELDS, LABEL_FIELDS  # noqa: E402


def prepare(folder, n):
    a = folder / "shadow-a.attempts.csv"
    y = folder / "shadow-a.labels.csv"
    with (
        a.open("w", newline="", encoding="ascii") as af,
        y.open("w", newline="", encoding="ascii") as yf,
    ):
        w = csv.writer(af, lineterminator="\n")
        label = csv.writer(yf, lineterminator="\n")
        w.writerow(ATTEMPT_FIELDS)
        label.writerow(LABEL_FIELDS)
        for i in range(n):
            case = f"synthetic:{i:06}"
            group = f"sim-group:{i:06}"
            seg = "dense-ink" if i % 2 else "light-ink"
            status = (
                ("timeout", 24, "", "")
                if i % 97 == 0
                else ("ok", 8 + i % 5, str(i % 10), 0.9)
            )
            w.writerow(
                (
                    case,
                    group,
                    seg,
                    "2000-01-01T00:03:00Z",
                    "centroid-v1",
                    "neighbors5-v1",
                    "ok",
                    3,
                    str((i + (i % 31 == 0)) % 10),
                    0.95,
                    *status,
                )
            )
            if i % 37:
                label.writerow((case, str(i % 10), "2000-01-01T02:00:00Z"))
    return a, y


def measure(n):
    durations = {}

    def observe(key, func, *a):
        start = time.perf_counter()
        out = func(*a)
        durations[key] = round(time.perf_counter() - start, 3)
        return out

    with tempfile.TemporaryDirectory() as t:
        folder = Path(t)
        source = folder / "inputs"
        source.mkdir()
        reference = assets("clean", folder / "calibration-source")
        (source / "plan.json").write_bytes((reference / "plan.json").read_bytes())
        (source / "calibration.csv.gz").write_bytes(
            (reference / "calibration.csv.gz").read_bytes()
        )
        path = folder / "docket"
        att, y = observe("generate_csv", prepare, source, n)
        anchor = observe(
            "freeze",
            docket.create,
            source / "plan.json",
            source / "calibration.csv.gz",
            path,
        )
        cap = observe(
            "capture", docket.seal_capture, path, anchor, anchor, "shadow-a", att
        )
        head = observe(
            "close", docket.close_window, path, anchor, cap, "shadow-a", att, y
        )
        state = observe("verify_chain", docket.load, path, anchor, head)
        observe("replay_originals", docket.replay, state, source)
        assert (
            len(state.events) == 2
            and state.events[-1]["record"]["metrics"]["attempts"] == n
        )
        assert state.verdict == "WAITING"  # second planned window has not been captured
        rss = None
        try:
            import resource

            rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if sys.platform != "darwin":
                rss *= 1024
        except ImportError:
            pass
        return {
            "kind": "synthetic operational capacity check; not model latency or production traffic",
            "os": platform.platform(),
            "python": platform.python_version(),
            "attempts": n,
            "unique_groups": n,
            "attempt_csv_bytes": att.stat().st_size,
            "ledger_bytes": sum(p.stat().st_size for p in path.iterdir()),
            "observed_seconds": durations,
            "peak_process_rss_mib": None if rss is None else round(rss / 1024**2, 1),
            "state": state.verdict,
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--attempts", type=int, default=100_000)
    n = p.parse_args().attempts
    if not 2 <= n <= 100_000:
        p.error("attempts must be 2–100,000")
    print(json.dumps(measure(n), indent=2))
