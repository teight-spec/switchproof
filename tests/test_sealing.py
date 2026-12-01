import csv
import io
import tempfile
import unittest
from pathlib import Path
from switchproof.bundle import compute, plain_sample_parts, save_new, verify
from switchproof.contracts import Invalid, sha
from switchproof.sealing import confirm, freeze

SAMPLE = Path(__file__).resolve().parents[1] / "switchproof/sample"


class Sealing(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.t = Path(self.temp.name)
        self.orig = SAMPLE / "paired.csv.gz"
        self.p = SAMPLE / "policy.json"
        self.dev = self.t / "cal.csv"
        self.ev = self.t / "eval.csv"
        self.lock = self.t / "frozen"
        parts = plain_sample_parts(self.orig.read_bytes())
        self.dev.write_bytes(parts["calibration"])
        self.ev.write_bytes(parts["evaluation"])

    def test_sealed_and_combined_decision_match_and_trace(self):
        sig = freeze(self.p, self.dev, self.lock)
        r, files = confirm(self.lock, sig, self.ev)
        sr, sf = compute(self.p, self.orig)
        self.assertEqual(r["protocol"], "sealed_holdout")
        self.assertEqual(r["gates"], sr["gates"])
        self.assertEqual(files["changes.csv"], sf["changes.csv"])
        self.assertEqual(r["input_sha256"]["policy_lock"], sig)
        self.assertIn("CC BY", r["data_attribution"])
        self.assertEqual(r["paired_failure_traces"], sr["paired_failure_traces"])
        self.assertTrue(r["paired_failure_traces"])
        out = self.t / "result"
        save_new(out, files)
        self.assertEqual(
            verify(out, data_path=self.ev, lock_path=self.lock, expected=sig)[
                "decision"
            ],
            r["decision"],
        )

    def test_calibration_must_never_accept_test_rows(self):
        with self.assertRaisesRegex(Invalid, "calibration-only"):
            freeze(self.p, self.orig, self.lock)
        self.assertFalse(self.lock.exists())

    def test_cannot_change_lock_file_after_precommit(self):
        sig = freeze(self.p, self.dev, self.lock)
        self.lock.write_bytes(self.lock.read_bytes() + b" ")
        with self.assertRaisesRegex(Invalid, "differs"):
            confirm(self.lock, sig, self.ev)

    def test_evaluation_refuses_calibration_rows(self):
        sig = freeze(self.p, self.dev, self.lock)
        with self.assertRaisesRegex(Invalid, "evaluation-only"):
            confirm(self.lock, sig, self.orig)

    def test_source_overlap_blocked_across_files(self):
        sig = freeze(self.p, self.dev, self.lock)
        base = next(csv.DictReader(io.StringIO(self.dev.read_text())))
        for key in ("case_id", "group_id"):
            with self.subTest(key=key):
                source = self.t / "overlap.csv"
                r = next(csv.DictReader(io.StringIO(self.ev.read_text())))
                r[key] = base[key]
                with source.open("w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(r))
                    w.writeheader()
                    w.writerow(r)
                with self.assertRaisesRegex(Invalid, "overlaps"):
                    confirm(self.lock, sig, source)

    def test_immutable_output_and_expected_hash_required(self):
        sig = freeze(self.p, self.dev, self.lock)
        self.assertEqual(sig, sha(self.lock.read_bytes()))
        with self.assertRaises(FileExistsError):
            freeze(self.p, self.dev, self.lock)
        with self.assertRaisesRegex(Invalid, "recorded"):
            confirm(self.lock, "", self.ev)

    def test_freeze_is_deterministic(self):
        sig = freeze(self.p, self.dev, self.lock)
        self.assertEqual(sig, freeze(self.p, self.dev, self.t / "again"))
