import unittest
from pathlib import Path
from switchproof.contracts import Row, policy_from
from switchproof.engine import analyze, choose
from switchproof.studio import CONTENT_TYPES

POLICY = Path(__file__).resolve().parents[1] / "switchproof/sample/policy.json"


def _policy():
    p = policy_from(POLICY.read_bytes())
    p.update(
        required_slices=[],
        minimum_groups=8,
        threshold_grid=[0.3, 0.5, 0.7],
        baseline_threshold=0.5,
    )
    p["limits"] = {"delta_cost_per_100": 5, "error_per_100": 10, "review_per_100": 20}
    return p


class EmptySplitAndContentTypeTests(unittest.TestCase):
    def test_choose_handles_empty_calibration_split(self):
        p = _policy()
        winner, choices = choose([], p)
        self.assertEqual(len(choices), 3)
        self.assertFalse(winner["sufficient"])
        self.assertFalse(winner["eligible"])
        self.assertIsNone(winner["delta_cost_per_100"])

    def test_analyze_handles_empty_calibration_and_evaluation_splits(self):
        p = _policy()
        # Empty evaluation split
        cal_only = [
            Row("calibration", f"c:{i}", f"g:{i}", "all", "ok", "bad", 0.9, "ok", 0.9)
            for i in range(12)
        ]
        res, ledger = analyze(cal_only, p)
        self.assertEqual(res["decision"], "MORE_EVIDENCE")
        self.assertEqual(ledger, [])
        self.assertTrue(all(item["delta_per_100"] is None for item in res["sensitivity"]))

        # Completely empty rows (both calibration and evaluation empty)
        res_empty, ledger_empty = analyze([], p)
        self.assertEqual(res_empty["decision"], "MORE_EVIDENCE")
        self.assertEqual(ledger_empty, [])
        self.assertTrue(all(item["delta_per_100"] is None for item in res_empty["sensitivity"]))

    def test_report_renders_empty_evaluation_and_empty_study_without_keyerror(self):
        from switchproof import report

        p = _policy()
        cal_only = [
            Row("calibration", f"c:{i}", f"g:{i}", "all", "ok", "bad", 0.9, "ok", 0.9)
            for i in range(12)
        ]
        for rows in (cal_only, []):
            res, _ = analyze(rows, p)
            en_html = report.render(res)
            zh_html = report.render_zh(res)
            self.assertIn("<!doctype html>", en_html)
            self.assertIn('"emptyEval": true', en_html)
            self.assertIn("<!doctype html>", zh_html)
            self.assertIn("下一步建议：", zh_html)

    def test_content_types_fallback_lookup(self):
        self.assertEqual(
            CONTENT_TYPES.get(Path("custom.bin").suffix, "application/octet-stream"),
            "application/octet-stream",
        )


if __name__ == "__main__":
    unittest.main()
