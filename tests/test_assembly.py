import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from switchproof.assembly import ROSTER, RESULT, assemble
from switchproof.contracts import Invalid, sha
from switchproof.shadow import import_attempts, capture_preview, window_summary

ROOT = Path(__file__).resolve().parents[1]


class Assembly(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.plan = json.loads((ROOT / "studies/optdigits/plan.json").read_text())
        self.window = self.plan["windows"][0]
        self.roster = self.write(
            "roster",
            ROSTER,
            [
                ("r1", "g1", "dense-ink", self.window["start"]),
                ("r2", "g2", "light-ink", self.window["start"]),
            ],
        )
        self.baseline = self.write(
            "baseline",
            RESULT,
            [
                ("r1", "centroid-v1", "ok", 7, "1", 0.9),
                ("r2", "centroid-v1", "ok", 7, "2", 0.9),
            ],
        )
        self.candidate = self.write(
            "candidate", RESULT, [("r1", "neighbors5-v1", "ok", 6, "1", 0.9)]
        )

    def write(self, name, header, rows):
        p = self.folder / (name + ".csv")
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
        return p

    def pack(self):
        return assemble(
            self.plan, self.window, self.roster, self.baseline, self.candidate
        )

    def test_full_denominator_with_no_fabricated_latency(self):
        pack = self.pack()
        a = pack["shadow-a.attempts.csv"]
        p = self.folder / "paired.csv"
        p.write_bytes(a)
        rows, dig = import_attempts(p, self.plan, self.window)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows["r2"].challenger.status, "missing")
        self.assertIsNone(rows["r2"].challenger.ms)
        metrics = window_summary(rows, {"r1": "1", "r2": "2"}, 0, self.plan, 0.3)
        svc = next(
            g
            for g in metrics["gates"]
            if g["scope"] is None and g["guardrail"] == "late_or_failed_per_100"
        )
        self.assertEqual(svc["sample_high"], 50)
        p = capture_preview(rows, self.plan, 0.3, {"dense-ink": 0.5, "light-ink": 0.5})
        self.assertEqual(p["challenger_service_failures"], {"missing": 1})
        r = json.loads(pack["assembly.json"])
        self.assertEqual(r["roster_attempts"], 2)
        self.assertEqual(r["challenger_missing"], 1)
        self.assertEqual(r["paired_csv_sha256"], sha(a))
        self.assertEqual(dig, sha(a))

    def test_foreign_duplicate_and_mixed_versions_fail(self):
        for rows, w in (
            ([("r3", "neighbors5-v1", "ok", 6, "1", 0.9)], "not present"),
            ([("r1", "unexpected", "ok", 6, "1", 0.9)], "revision"),
            ([("r1", "neighbors5-v1", "ok", 6, "1", 0.9)] * 2, "duplicate result"),
        ):
            with self.subTest(why=w), self.assertRaisesRegex(Invalid, w):
                self.candidate = self.write("candidate", RESULT, rows)
                self.pack()

    def test_stable_case_order(self):
        candidates = []
        for row in csv.DictReader(
            io.StringIO(self.pack()["shadow-a.attempts.csv"].decode())
        ):
            candidates.append(row["case_id"])
        self.assertEqual(candidates, sorted(candidates))

    def test_empty_model_export_retains_roster(self):
        self.candidate = self.write("candidate", RESULT, [])
        self.assertEqual(
            json.loads(self.pack()["assembly.json"])["challenger_missing"], 2
        )
