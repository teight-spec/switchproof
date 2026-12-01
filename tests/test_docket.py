"""Defensive behavior and the actual two-window decision lifecycle."""

import concurrent.futures
import csv
from dataclasses import replace
import io
import itertools
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from switchproof import docket
from switchproof.contracts import Invalid, dump
from switchproof.docket_io import archive_summary, assets, fixture
from switchproof.docket_view import render, summary
from switchproof.shadow import (
    ATTEMPT_FIELDS,
    LABEL_FIELDS,
    Attempt,
    ModelResult,
    checked_plan,
    import_attempts,
    import_labels,
    loss_range,
    window_summary,
    Moments,
)
from switchproof.engine import interval

ROOT = Path(__file__).resolve().parents[1]


def write(p, header, rows):
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


class DocketLifecycle(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.src = assets("clean", self.root / "data")
        self.dir = self.root / "docket"
        self.p = self.src / "plan.json"
        self.cal = self.src / "calibration.csv.gz"
        self.anchor = docket.create(self.p, self.cal, self.dir)
        self.head = self.anchor

    def a(self, w="shadow-a"):
        return self.src / (w + ".attempts.csv.gz")

    def labels(self, w="shadow-a"):
        return self.src / (w + ".labels.csv.gz")

    def load(self):
        return docket.load(self.dir, self.anchor, self.head)

    def capture(self, w="shadow-a"):
        self.head = docket.seal_capture(self.dir, self.anchor, self.head, w, self.a(w))
        return self.head

    def close(self, w="shadow-a"):
        self.head = docket.close_window(
            self.dir, self.anchor, self.head, w, self.a(w), self.labels(w)
        )
        return self.head

    def run_windows(self):
        self.capture()
        self.close()
        self.capture("shadow-b")
        self.close("shadow-b")

    def test_frozen_point_binding(self):
        s = self.load()
        self.assertEqual(s.verdict, "WAITING")
        self.assertEqual(s.calibration["threshold"], 0.3)
        next_path = self.root / "duplicate"
        x = docket.create(self.p, self.cal, next_path)
        self.assertEqual(self.anchor, x)
        bad = self.root / "eval.csv"
        from switchproof.contracts import FIELDS

        write(
            bad,
            FIELDS,
            [("evaluation", "case-a", "group-a", "dense-ink", "1", "1", 1, "1", 1)],
        )
        with self.assertRaisesRegex(Invalid, "calibration-only"):
            docket.create(self.p, bad, self.root / "wrong")

    def test_close_rejects_window_or_order(self):
        with self.assertRaisesRegex(Invalid, "next step"):
            self.close()
        with self.assertRaisesRegex(Invalid, "next scheduled window"):
            self.capture("shadow-b")
        self.assertEqual(len(self.load().events), 0)

    def test_capture_is_label_free(self):
        self.capture()
        s = self.load()
        r = s.events[0]["record"]
        self.assertEqual(s.verdict, "WAITING")
        self.assertEqual(r["preview"]["attempts"], 958)
        self.assertNotIn("truth", json.dumps(r))
        self.assertNotIn("observed_labels", r["preview"])

    def test_closure_uses_late_truth_bound(self):
        self.src = assets("adverse", self.root / "stress")
        self.run_windows()
        s = self.load()
        self.assertEqual(s.verdict, "HOLD")
        m = s.events[3]["record"]["metrics"]
        self.assertEqual(
            (m["attempts"], m["observed_labels"], m["late_labels"]), (839, 560, 168)
        )
        g = next(
            x
            for x in m["gates"]
            if x["scope"] is None and x["guardrail"] == "late_or_failed_per_100"
        )
        self.assertEqual(g["state"], "fail")
        self.assertGreater(g["low"], 8)
        self.assertLess(g["low"], g["high"])
        err = next(
            x
            for x in m["gates"]
            if x["scope"] is None and x["guardrail"] == "wrong_per_100"
        )
        self.assertLess(err["sample_low"], err["sample_high"])
        with self.assertRaisesRegex(Invalid, "manual acceptance"):
            docket.sign(self.dir, self.anchor, self.head, "accept-for-canary", "no")

    def test_ready_is_not_yet_manual_decision(self):
        self.run_windows()
        s = self.load()
        self.assertEqual(s.verdict, "READY_FOR_CANARY")
        self.assertIsNone(s.disposition)
        self.assertTrue(
            all(
                row["state"] == "pass"
                for ev in s.events
                if ev["step"] == "close"
                for row in ev["record"]["metrics"]["gates"]
            )
        )
        self.head = docket.sign(
            self.dir, self.anchor, self.head, "accept-for-canary", "REF-204"
        )
        self.assertEqual(self.load().disposition["owner_role"], s.launch["owner_role"])
        self.assertIn("no traffic changed", render(summary(self.load())).lower())
        with self.assertRaisesRegex(Invalid, "closed"):
            self.capture()

    def test_manual_hold_can_end_an_incomplete_docket(self):
        self.head = docket.sign(
            self.dir, self.anchor, self.head, "hold", "fixture-hold"
        )
        self.assertEqual(self.load().verdict, "WAITING")
        self.assertEqual(self.load().disposition["disposition"], "hold")
        report = render(summary(self.load()))
        self.assertIn("<h1>Do not promote.</h1>", report)
        self.assertIn("Evidence state · WAITING", report)
        with self.assertRaisesRegex(Invalid, "closed"):
            self.capture()

    def test_which_export_changed(self):
        self.capture()
        old = self.a()
        import gzip

        txt = gzip.decompress(old.read_bytes()).replace(b",ok,4,", b",ok,5,", 1)
        changed = self.root / "changed.csv"
        changed.write_bytes(txt)
        with self.assertRaisesRegex(Invalid, "telemetry changed"):
            docket.close_window(
                self.dir, self.anchor, self.head, "shadow-a", changed, self.labels()
            )
        self.assertEqual(len(self.load().events), 1)

    def test_disjoint_case_and_group_reuse_rejected(self):
        self.capture()
        self.close()
        plan = self.load().launch
        previous = next(
            iter(import_attempts(self.a(), plan, plan["windows"][0])[0].values())
        )
        for key, case, group in (
            ("case", previous.case, "fresh-g"),
            ("group", "fresh-c", previous.group),
        ):
            with self.subTest(key=key):
                row = (
                    case,
                    group,
                    "dense-ink",
                    "2000-01-03T00:00:00Z",
                    "centroid-v1",
                    "neighbors5-v1",
                    "ok",
                    5,
                    "2",
                    1,
                    "ok",
                    5,
                    "2",
                    1,
                )
                f = self.root / f"{key}.csv"
                write(f, ATTEMPT_FIELDS, [row])
                with self.assertRaisesRegex(Invalid, "repeated case or group"):
                    docket.seal_capture(self.dir, self.anchor, self.head, "shadow-b", f)

    def test_anchor_and_head_from_outside_the_ledger(self):
        old = self.head
        self.capture()
        self.close()
        with self.assertRaisesRegex(Invalid, "pinned anchor"):
            docket.load(self.dir, "1" * 64, self.head)
        with self.assertRaisesRegex(Invalid, "docket head differs"):
            docket.load(self.dir, self.anchor, old)
        (self.dir / "0002.json").unlink()
        with self.assertRaisesRegex(Invalid, "truncated"):
            self.load()

    def test_chain_rejects_middle_mutation(self):
        self.capture()
        self.close()
        leaf = self.dir / "0001.json"
        leaf.write_bytes(leaf.read_bytes() + b" ")
        with self.assertRaisesRegex(Invalid, "previous validated event"):
            self.load()

    def test_replay_distinguishes_internal_integrity_from_original_inputs(self):
        self.run_windows()
        s = self.load()
        self.assertEqual(docket.replay(s, self.src).head, self.head)
        p = self.labels("shadow-b")
        import gzip

        raw = gzip.decompress(p.read_bytes())
        p.write_bytes(gzip.compress(raw.replace(b",1,", b",2,", 1)))
        with self.assertRaisesRegex(Invalid, "did not reproduce"):
            docket.replay(self.load(), self.src)

    def test_append_race_is_exclusive(self):
        def op():
            try:
                return docket.seal_capture(
                    self.dir, self.anchor, self.head, "shadow-a", self.a()
                )
            except Invalid:
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as p:
            results = list(p.map(lambda _: op(), range(2)))
        self.assertEqual(sum(x is not None for x in results), 1)
        self.head = next(x for x in results if x)
        self.assertEqual(len(self.load().events), 1)

    def test_unseen_scope_cannot_be_authorized(self):
        s = self.load().launch
        import gzip

        for w in ("shadow-a", "shadow-b"):
            original = self.a(w)
            raw = gzip.decompress(original.read_bytes())
            original.write_bytes(
                gzip.compress(
                    raw.replace(
                        b",light-ink,", b",new-ink,", 20 if w == "shadow-b" else 0
                    )
                )
            )
            self.capture(w)
            self.close(w)
        self.assertEqual(len(s["policy"]["required_slices"]), 2)
        self.assertEqual(self.load().verdict, "MORE_EVIDENCE")

    def test_evidence_zip_meets_original_receipt_and_retains_license(self):
        doc, pack = fixture("adverse")
        data, notice = archive_summary(pack["docket.zip"], doc["anchor"], doc["head"])
        self.assertTrue(data["head_matched"])
        self.assertFalse(data["replayed"])
        self.assertIn("Creative Commons", notice)
        self.assertIn("11.34", pack["review.html"].decode())
        self.assertNotIn("case_keys", pack["summary.json"].decode())
        self.assertNotIn("group_keys", pack["summary.json"].decode())
        self.assertIn("不要推广", pack["review.zh.html"].decode())

    def test_reader_only_accepts_receipt_archive(self):
        bytesio = io.BytesIO()
        with ZipFile(bytesio, "w") as z:
            z.writestr("meeting-notes.txt", "not a receipt")
        with self.assertRaisesRegex(Invalid, "only unique"):
            archive_summary(bytesio.getvalue(), self.anchor, self.head)

    def test_scheduling_requires_two_distinct_windows(self):
        obj = json.loads(self.p.read_bytes())
        obj["windows"][1]["start"] = obj["windows"][0]["start"]
        with self.assertRaisesRegex(Invalid, "non-overlapping"):
            checked_plan(obj)

    def test_future_shadow_times_required_for_new_not_replay(self):
        p = json.loads(self.p.read_bytes())
        p["evidence_origin"] = "shadow"
        tmp = self.root / "shadow.json"
        tmp.write_bytes(dump(p))
        with self.assertRaisesRegex(Invalid, "follow the frozen UTC schedule"):
            docket.create(tmp, self.cal, self.root / "real")

    def test_prospective_schedule_guards_capture_before_label_peek(self):
        p = json.loads(self.p.read_bytes())
        p["evidence_origin"] = "shadow"
        p["windows"][0]["cutoff"] = "2000-01-03T12:00:00Z"
        with self.assertRaisesRegex(Invalid, "previous cutoff"):
            checked_plan(p)
        p["windows"][0]["cutoff"] = p["windows"][0]["end"]
        with self.assertRaisesRegex(Invalid, "capture interval"):
            checked_plan(p)

    def test_unknown_or_predated_labels_refused(self):
        s = self.load()
        att, _ = import_attempts(self.a(), s.launch, s.launch["windows"][0])
        key = next(iter(att))
        for case, when in (
            ("unrelated", "2000-01-01T11:00:00Z"),
            (key, "1999-01-01T11:00:00Z"),
        ):
            p = self.root / "unmatched.csv"
            write(p, LABEL_FIELDS, [(case, "1", when)])
            with self.assertRaises(Invalid):
                import_labels(p, att, s.launch["windows"][0]["cutoff"])

    def test_duplicate_labels_refused_and_cutoff_inclusive(self):
        s = self.load()
        window = s.launch["windows"][0]
        att, _ = import_attempts(self.a(), s.launch, window)
        case = next(iter(att))
        test = self.root / "exact.csv"
        row = (case, "1", window["cutoff"])
        write(test, LABEL_FIELDS, [row])
        lab, late, _ = import_labels(test, att, window["cutoff"])
        self.assertEqual(lab, {case: "1"})
        self.assertEqual(late, 0)
        write(test, LABEL_FIELDS, [row, row])
        with self.assertRaisesRegex(Invalid, "duplicate"):
            import_labels(test, att, window["cutoff"])

    def test_validated_attempt_contract(self):
        s = self.load()
        window = s.launch["windows"][0]
        for edit, why in (
            ({5: "unknown"}, "version"),
            ({3: window["end"]}, "outside"),
            ({11: "NaN"}, "outside"),
            ({10: "timeout"}, "empty"),
        ):
            with self.subTest(why=why):
                row = [
                    "x",
                    "g",
                    "dense-ink",
                    window["start"],
                    "centroid-v1",
                    "neighbors5-v1",
                    "ok",
                    4,
                    "1",
                    0.8,
                    "ok",
                    4,
                    "1",
                    0.9,
                ]
                for column, x in edit.items():
                    row[column] = x
                path = self.root / "bad.csv"
                write(path, ATTEMPT_FIELDS, [row])
                with self.assertRaisesRegex(Invalid, why):
                    import_attempts(path, s.launch, window)


class Correctness(unittest.TestCase):
    def test_unknown_loss_range_is_tight_for_all_label_permutations(self):
        costs = {"wrong": 7, "review": 2.5, "baseline_fee": 0.2, "challenger_fee": 0.35}
        for a, b in itertools.product((None, "A", "B"), repeat=2):
            got = loss_range(a, b, None, costs)
            rows = [loss_range(a, b, case, costs) for case in ("A", "B", "other")]
            want = (
                min(r[0] for r in rows),
                max(r[1] for r in rows),
                min(r[2] for r in rows),
                max(r[3] for r in rows),
            )
            for actual, expected in zip(got, want):
                self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(loss_range("A", "A", None, costs)[2], 0.15)
        self.assertEqual(loss_range("A", "A", None, costs)[0:2], (0, 1))

    def test_streamed_bound_matches_reference_on_known_data(self):
        from math import log

        items = [0, 0, 3, 19, 100, 4] * 20
        q = Moments()
        for v in items:
            q.add(v)
        t = log(4000)
        lo, hi = interval(items, 0, 100, t)
        r = q.radius(100, t)
        self.assertAlmostEqual(max(0, q.mean - r), lo)
        self.assertAlmostEqual(min(100, q.mean + r), hi)

    def test_cluster_weight_and_route_fallback(self):
        p = json.loads((ROOT / "studies/optdigits/plan.json").read_text())
        a = Attempt(
            "one",
            "solo",
            "dense-ink",
            p["windows"][0]["start"],
            ModelResult("ok", 2, "1", 0.8),
            ModelResult("timeout", 24, "", 0),
        )
        b = replace(a, group="repeated", challenger=ModelResult("ok", 2, "1", 0.8))
        all_attempts = {
            "one": a,
            **{str(i): replace(b, case=str(i)) for i in range(100)},
        }
        m = window_summary(all_attempts, {}, 0, p, 0.3)
        g = next(
            x
            for x in m["gates"]
            if x["scope"] is None and x["guardrail"] == "late_or_failed_per_100"
        )
        self.assertEqual((g["groups"], g["sample_high"]), (2, 50))
