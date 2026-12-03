"""Independent invariant checks on the frozen reference study, not a generic score target."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

# Immutable v1.0.0 data-artifact and canonical-input digests.
EXPECTED_INPUT_CSV = "0fc1a45f06e433918d1c3850df56b91885fa5beb4f886253ad1bedd027ff21ae"
EXPECTED_POLICY = "bc3b8b2d7b18b6586fe06cd8ce0e87efb9d35304959fa233bb7cfb53d7e3fe6a"
EXPECTED_DATA_FILES = {
    "DATA-NOTICE.txt": "badfca121e59077b0850702ede2bda310c4519b0241cc4a26ba97234450019a9",
    "changes.csv": "9e475bf903682bd488b4ccf55f9cadf9267e4ac1894eb189845dc9258761095b",
    "decision.json": "093fbabb8a77b21a1bdc9d77573ee754c71a6108b1cc5689583e264325d66625",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(packet: Path) -> None:
    manifest = json.loads((packet / "manifest.json").read_text(encoding="utf-8"))
    r = json.loads((packet / "decision.json").read_text(encoding="utf-8"))
    manifest_files = manifest.get("files", {})
    all_files_match = (
        set(manifest_files)
        == {
            "DATA-NOTICE.txt",
            "changes.csv",
            "decision.json",
            "decision.zh.html",
            "report.html",
        }
        and all(
            (packet / name).is_file() and sha256(packet / name) == digest
            for name, digest in manifest_files.items()
        )
    )
    condition = {
        "manifest self-consistency": all_files_match,
        "v1.0.0 data artifact byte compatibility": all(
            manifest_files.get(name) == digest
            for name, digest in EXPECTED_DATA_FILES.items()
        ),
        "canonical policy checksum": manifest.get("inputs", {}).get("canonical_policy")
        == EXPECTED_POLICY,
        "paired input checksum": r["input_sha256"]["expanded_csv"] == EXPECTED_INPUT_CSV,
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
