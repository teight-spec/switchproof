import csv
import gzip
import json
import os
import tempfile
import unittest
from pathlib import Path
from switchproof.contracts import FIELDS, Invalid, dump, load_study, policy_from
from switchproof.bundle import compute, save_new, verify
from switchproof.__main__ import main

SAMPLE = Path(__file__).resolve().parents[1] / "switchproof/sample"
P = json.loads((SAMPLE / "policy.json").read_text())


class Contracts(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)

    def sample(self, extras=None, header=FIELDS):
        rows = [
            ["calibration", "A", "g0", "zh-CN", "yes", "yes", "0.9", "no", "0.5"],
            ["evaluation", "B", "g1", "zh-CN", "yes", "yes", "0.9", "no", "0.5"],
        ]
        if extras:
            extras(rows)
        f = self.d / "data.csv"
        with f.open("w", encoding="utf-8", newline="") as out:
            w = csv.writer(out)
            w.writerow(header)
            w.writerows(rows)
        return f

    def test_expanded_csv_digest_identical_across_compression(self):
        f = self.sample()
        g = f.with_suffix(".gz")
        g.write_bytes(gzip.compress(f.read_bytes()))
        self.assertEqual(load_study(f), load_study(g))

    def test_header_validation(self):
        with self.assertRaisesRegex(Invalid, "header"):
            load_study(self.sample(header=reversed(FIELDS)))

    def test_duplicate_case(self):
        with self.assertRaisesRegex(Invalid, "duplicate case"):
            load_study(self.sample(lambda r: r[1].__setitem__(1, "A")))

    def test_cross_split_source_leakage(self):
        with self.assertRaisesRegex(Invalid, "leakage"):
            load_study(self.sample(lambda r: r[1].__setitem__(2, "g0")))

    def test_formula_like_labels_rejected(self):
        with self.assertRaises(Invalid):
            load_study(self.sample(lambda r: r[0].__setitem__(4, "=SUM(A1)")))

    def test_unicode_labels_work(self):
        out, _ = load_study(self.sample(lambda r: r[0].__setitem__(4, "查看订单")))
        self.assertEqual(out[0].truth, "查看订单")

    def test_unknown_extra_column_rejected(self):
        with self.assertRaisesRegex(Invalid, "columns"):
            load_study(self.sample(lambda r: r[0].append("extra")))

    def test_unbounded_score_rejected(self):
        for val in ("-0.1", "1.1", "NaN", "inf", "1e300"):
            with self.subTest(val=val), self.assertRaises(Invalid):
                load_study(self.sample(lambda r: r[0].__setitem__(8, val)))

    def test_missing_split(self):
        with self.assertRaisesRegex(Invalid, "both"):
            load_study(self.sample(lambda r: r.pop()))

    def test_broken_gzip(self):
        f = self.d / "x.gz"
        f.write_bytes(b"not compressed")
        with self.assertRaises(Invalid):
            load_study(f)

    def test_duplicate_keys(self):
        with self.assertRaisesRegex(Invalid, "duplicate"):
            policy_from(b'{"a":1,"a":2}')

    def test_wrong_types_boolean_threshold_invalid(self):
        p = dict(P, baseline_threshold=True)
        with self.assertRaises(Invalid):
            policy_from(dump(p))

    def test_duplicate_and_unsorted_grid(self):
        for grid in ([0.6, 0.5], [0.6, 0.6], [0.3] * 32, []):
            with self.subTest(grid=grid), self.assertRaises(Invalid):
                policy_from(dump(dict(P, threshold_grid=grid)))

    def test_reserved_output_overwrite_refused(self):
        target = self.d / "saved"
        save_new(target, {"a": b"left alone"})
        with self.assertRaises(Invalid):
            save_new(target, {"a": b"new"})
        self.assertEqual((target / "a").read_bytes(), b"left alone")

    def test_no_partial_on_invalid(self):
        pol = self.d / "bad.json"
        pol.write_text("{}")
        self.assertEqual(
            main(
                [
                    "run",
                    "--policy",
                    str(pol),
                    "--data",
                    str(self.sample()),
                    "--out",
                    str(self.d / "bad"),
                ]
            ),
            1,
        )
        self.assertFalse((self.d / "bad").exists())

    def test_traceable_frozen_reference(self):
        data = SAMPLE / "paired.csv.gz"
        pol = SAMPLE / "policy.json"
        r, files = compute(pol, data)
        target = self.d / "out"
        save_new(target, files)
        self.assertEqual(r["decision"], "MORE_EVIDENCE")
        self.assertEqual(r["split_counts"]["evaluation"]["groups"], 2605)
        self.assertEqual(r["split_counts"]["evaluation"]["rows"], 7815)
        self.assertAlmostEqual(r["summaries"][0]["cand_wrong"], 4.107485605, 7)
        g = r["gates"][0]
        self.assertLess(g["point"], 0)
        self.assertLess(g["low"], 3)
        self.assertGreater(g["high"], 3)
        self.assertLess(r["sensitivity"][0]["delta_per_100"], 0)
        self.assertGreater(r["sensitivity"][-1]["delta_per_100"], 0)
        self.assertEqual(
            r["input_sha256"]["expanded_csv"],
            json.loads((SAMPLE / "provenance.json").read_text())["paired_csv_sha256"],
        )
        self.assertEqual(verify(target, pol, data)["decision"], r["decision"])
        self.assertNotIn(b"https://", files["report.html"])
        self.assertIn("证据还不够。", files["decision.zh.html"].decode())

    def test_detects_tampered_file_and_symlink(self):
        _, files = compute(SAMPLE / "policy.json", self.sample())
        target = self.d / "out"
        save_new(target, files)
        path = target / "changes.csv"
        path.write_bytes(path.read_bytes() + b"altered")
        with self.assertRaisesRegex(Invalid, "checksum"):
            verify(target)
        if os.name != "nt":
            path.unlink()
            path.symlink_to(self.sample())
            with self.assertRaisesRegex(Invalid, "regular"):
                verify(target)

    def test_replay_rejects_different_source(self):
        f = self.sample()
        pfile = self.d / "p.json"
        pfile.write_bytes(dump(P))
        _, files = compute(pfile, f)
        out = self.d / "out"
        save_new(out, files)
        pfile.write_bytes(dump(dict(P, study="Changed")))
        with self.assertRaisesRegex(Invalid, "replay"):
            verify(out, pfile, f)

    def test_calibration_count_separate(self):
        r, _ = compute(SAMPLE / "policy.json", self.sample())
        self.assertEqual(r["split_counts"]["calibration"], {"groups": 1, "rows": 1})
        self.assertEqual(r["decision"], "MORE_EVIDENCE")

    def test_irrelevant_policy_keys_rejected(self):
        with self.assertRaisesRegex(Invalid, "exactly"):
            policy_from(dump(dict(P, explanation="stray")))

    def test_limits_nonfinite_or_huge_rejected(self):
        for x in ("NaN", "Infinity", "1e999", "9" * 325):
            raw = (
                (SAMPLE / "policy.json")
                .read_bytes()
                .replace(
                    b'"baseline_threshold": 0.5', b'"baseline_threshold": ' + x.encode()
                )
            )
            with self.subTest(x=x), self.assertRaises(Invalid):
                policy_from(raw)
