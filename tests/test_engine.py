import unittest
from pathlib import Path
from switchproof.contracts import Row, policy_from
from switchproof.engine import analyze, group_rates, interval, planning_n
from math import log

POLICY = Path(__file__).resolve().parents[1] / "switchproof/sample/policy.json"


def policy():
    p = policy_from(POLICY.read_bytes())
    p.update(
        required_slices=[],
        minimum_groups=8,
        threshold_grid=[0.5],
        baseline_threshold=0.5,
    )
    p["limits"] = {"delta_cost_per_100": 5, "error_per_100": 10, "review_per_100": 20}
    return p


def corpus(n=1200, mode="safe", seg="all"):
    out = []
    for split in ("calibration", "evaluation"):
        for i in range(n):
            a, b = ("bad", "ok") if mode == "safe" else ("ok", "bad")
            out.append(
                Row(split, f"{split}:{i}", f"{split}:{i}", seg, "ok", a, 0.9, b, 0.9)
            )
    return out


class Engine(unittest.TestCase):
    def test_canary_when_all_bounds_clear(self):
        r, ledger = analyze(corpus(), policy())
        self.assertEqual(r["decision"], "CANARY")
        self.assertTrue(all(x["status"] == "pass" for x in r["gates"]))
        self.assertEqual(len(ledger), 1200)

    def test_hold_for_clear_regression(self):
        r, _ = analyze(corpus(mode="fail"), policy())
        self.assertEqual(r["decision"], "HOLD")
        self.assertTrue(any(x["status"] == "fail" for x in r["gates"]))

    def test_missing_required_slice_is_not_dropped(self):
        p = policy()
        p["required_slices"] = ["absent"]
        r, _ = analyze(corpus(), p)
        self.assertEqual(r["decision"], "MORE_EVIDENCE")
        self.assertEqual(
            [x["status"] for x in r["gates"] if x["scope"] == "absent"], ["thin"] * 3
        )

    def test_strong_failure_dominates_missing_slice(self):
        p = policy()
        p["required_slices"] = ["absent"]
        self.assertEqual(analyze(corpus(mode="fail"), p)[0]["decision"], "HOLD")

    def test_unknown_when_equal_cost_near_cap(self):
        rr = corpus(100, mode="safe")
        p = policy()
        p["limits"]["delta_cost_per_100"] = -600
        self.assertEqual(analyze(rr, p)[0]["decision"], "MORE_EVIDENCE")

    def test_cluster_weight_not_row_weight(self):
        rows = [
            Row("evaluation", str(i), "long", "en", "x", "x", 1, "q", 1)
            for i in range(100)
        ]
        rows.append(Row("evaluation", "solo", "short", "en", "x", "x", 1, "x", 1))
        vs = group_rates(rows, 0, 0)
        self.assertEqual(sum(v[2] for v in vs) / len(vs), 0.5)

    def test_interval_not_spurious_zero_on_identical_observations(self):
        lo, hi = interval((0,) * 100, 0, 100, log(100))
        self.assertEqual(lo, 0)
        self.assertGreater(hi, 5)
        self.assertLess(hi, 20)

    def test_exact_threshold_is_auto(self):
        v = group_rates(
            [Row("evaluation", "a", "g", "en", "x", "x", 0.5, "x", 0.49)], 0.5, 0.5
        )
        self.assertEqual(v[0], (0, 0, 0, 1))

    def test_threshold_never_sees_eval(self):
        p = policy()
        p["threshold_grid"] = [0, 0.5, 0.95]
        mixed = corpus()
        dev = [x for x in mixed if x.split == "calibration"]
        testbad = [x for x in corpus(mode="fail") if x.split == "evaluation"]
        a = analyze(mixed, p)[0]
        b = analyze(dev + testbad, p)[0]
        self.assertEqual(a["thresholds"], b["thresholds"])
        self.assertEqual(a["calibration_grid"], b["calibration_grid"])
        self.assertNotEqual(a["decision"], b["decision"])

    def test_lack_of_calibration_feasibility_blocks_heldout_optimism(self):
        p = policy()
        dev = [x for x in corpus(mode="fail") if x.split == "calibration"]
        ev = [x for x in corpus() if x.split == "evaluation"]
        r = analyze(dev + ev, p)[0]
        self.assertEqual(r["decision"], "HOLD")
        self.assertTrue(r["calibration_reason"])

    def test_bounded_no_data_intervals(self):
        self.assertEqual(interval([], 0, 12, 7), (0, 12))
        self.assertEqual(interval([1], 0, 12, 7), (0, 12))

    def test_planning_not_guarantee_near_boundary(self):
        self.assertIsNone(planning_n([2] * 99, 0, 10, 2, 5, 10))

    def test_cost_uses_fees_for_reviewed_cases_too(self):
        rows = [
            Row(a, f"{a}{i}", f"{a}{i}", "en", "x", "x", 0.1, "x", 0.1)
            for a in ("calibration", "evaluation")
            for i in range(10)
        ]
        p = policy()
        p["costs"]["challenger_fee"] = 1.2
        report, _ = analyze(rows, p)
        self.assertAlmostEqual(report["gates"][0]["point"], 120)
