"""Synthetic intake capacity measurement, without helpdesk or production routes."""

import argparse
import csv
import json
import platform
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from switchproof import routing  # noqa: E402
from switchproof.contracts import sha  # noqa: E402
from switchproof.routing_intake import preflight  # noqa: E402
from switchproof.routing_io import make_packet  # noqa: E402


def measure(n):
    steps = {}

    def observe(k, f, *a):
        begin = time.perf_counter()
        out = f(*a)
        steps[k] = round(time.perf_counter() - begin, 3)
        return out

    def generate(p):
        tickets = p / "tickets.csv"
        a = p / "incumbent.csv"
        b = p / "candidate.csv"
        labels = p / "audit.csv"
        with (
            tickets.open("w", newline="") as rt,
            a.open("w", newline="") as fa,
            b.open("w", newline="") as fb,
            labels.open("w", newline="") as fy,
        ):
            w, wa, wb, wy = [
                csv.writer(x, lineterminator="\n") for x in (rt, fa, fb, fy)
            ]
            w.writerow(routing.ROSTER)
            wa.writerow(routing.RESULT_ACTION)
            wb.writerow(routing.RESULT_SCORE)
            wy.writerow(routing.AUDIT)
            for i in range(n):
                k = f"generated:{i:06d}"
                s = "frontline" if i % 2 == 0 else "specialists"
                b0 = "Peak" if i % 3 == 0 else "Late"
                w.writerow((k, k, b0, s))
                wa.writerow((k, "word-route-v1", "auto", "cards"))
                if i % 37:
                    wb.writerow(
                        (k, "char-route-v2", "cards", 0.55 if i % 4 == 0 else 0.97)
                    )
                if i % 17:
                    wy.writerow((k, "cards" if i % 29 else "cash"))
        return tickets, a, b, labels

    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        policy = d / "policy.json"
        staff = d / "staffing.csv"
        shutil.copyfile(ROOT / "studies/banking-routing/policy.json", policy)
        staff.write_bytes(
            routing.to_csv(
                routing.STAFF,
                [
                    (block, team, 100000, 1)
                    for block in ("Peak", "Late")
                    for team in ("frontline", "specialists")
                ],
            )
        )
        paths = observe("write_generated_csvs", generate, d)
        preview = observe("intake_preflight", preflight, policy, staff, *paths[:3])
        raw = observe(
            "prepare_and_freeze", routing.create_lock, policy, staff, *paths[:3]
        )
        assert preview["draft_lock_sha256"] == sha(raw)
        info, shared, private = observe(
            "recheck_merge_score_render", make_packet, raw, sha(raw), *paths
        )
        peak = None
        try:
            import resource

            peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            if sys.platform != "darwin":
                peak *= 1024
            peak = round(peak / (1024**2), 1)
        except ImportError:
            pass
        return {
            "kind": "synthetic only; not load on a live helpdesk",
            "machine": platform.platform(),
            "python": platform.python_version(),
            "attempts": n,
            "source_groups": n,
            "audited": info["support"]["audited"],
            "candidate_absent": info["model_actions"]["candidate"]["absent"],
            "result": info["decision"],
            "csv_bytes": sum(x.stat().st_size for x in paths),
            "observed_seconds": steps,
            "peak_process_rss_mib": peak,
            "shared_bytes": sum(len(v) for v in shared.values()),
            "private_bytes": sum(len(v) for v in private.values()),
        }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--attempts", type=int, default=100000)
    a = p.parse_args()
    if not 2 <= a.attempts <= 100000:
        p.error("attempts must be 2–100,000")
    print(json.dumps(measure(a.attempts), indent=2))
