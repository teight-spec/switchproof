"""Independent invariant checks on the frozen reference study, not a generic score target."""

from __future__ import annotations
import argparse
import json
import math
from pathlib import Path


def check(packet):
    r = json.loads((packet / "decision.json").read_text(encoding="utf-8"))
    expected = "0fc1a45f06e433918d1c3850df56b91885fa5beb4f886253ad1bedd027ff21ae"
    condition = {
        "paired input checksum": r["input_sha256"]["expanded_csv"] == expected,
        "locked eval groups": r["split_counts"]["evaluation"]
        == {"groups": 2605, "rows": 7815},
        "separate calibration": r["split_counts"]["calibration"]
        == {"groups": 1816, "rows": 5448},
        "threshold chosen on calibration": r["thresholds"]
        == {"baseline": 0.5, "challenger": 0.55},
        "honest decision": r["decision"] == "MORE_EVIDENCE",
        "all named groups retained": len(r["gates"]) == 12,
        "paired direction reversal under cost sensitivity": r["sensitivity"][0][
            "delta_per_100"
        ]
        < 0
        < r["sensitivity"][-1]["delta_per_100"],
        "raw accuracy": math.isclose(
            r["unthresholded_row_accuracy"]["challenger"], 0.805502239, abs_tol=1e-8
        ),
    }
    failed = [k for k, v in condition.items() if not v]
    if failed:
        raise SystemExit("Mismatch: " + ", ".join(failed))
    print(
        "Frozen reference verified: 2,605 independent evaluation groups, 7,815 rows, MORE_EVIDENCE."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("packet", type=Path)
    check(p.parse_args().packet)
