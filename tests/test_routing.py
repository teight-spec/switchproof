"""Support workload, governance, redacted imports, and both legitimate outcomes."""

from dataclasses import replace
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from switchproof.contracts import Invalid, dump, sha
from switchproof import routing
from switchproof.routing_io import materialize, scenario, make_packet, packet_exact


class RouteWorkflow(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.data = materialize(self.dir / "source")
        self.policy = self.data / "policy.json"
        self.staff = self.data / "staffing-normal.csv"
        self.sources = [
            self.data / x
            for x in ("tickets.csv.gz", "incumbent.csv.gz", "candidate.csv.gz")
        ]
        self.audit = self.data / "audits.csv.gz"

    def prepare(self):
        return routing.create_lock(self.policy, self.staff, *self.sources)

    def review(self, y=True):
        raw = self.prepare()
        return make_packet(raw, sha(raw), *self.sources, self.audit if y else None)

    def altered(self, path, replace1, replace2, name):
        raw = (
            gzip.decompress(path.read_bytes())
            if path.suffix == ".gz"
            else path.read_bytes()
        )
        self.assertIn(replace1, raw)
        p = self.dir / (name + ".csv")
        p.write_bytes(raw.replace(replace1, replace2, 1))
        return p

    def test_same_real_models_two_staffing_decisions(self):
        positive, _, _ = self.review()
        self.staff = self.data / "staffing-constrained.csv"
        negative, _, _ = self.review()
        self.assertEqual(
            (positive["decision"], negative["decision"]),
            ("PILOT_REVIEW", "STOP_CAPACITY"),
        )
        self.assertEqual(positive["gates"], negative["gates"])
        self.assertEqual(negative["model_actions"]["baseline"]["review"], 275)
        self.assertEqual(negative["model_actions"]["candidate"]["review"], 172)
        bottleneck = max(negative["load"], key=lambda x: x["candidate_excess_minutes"])
        self.assertEqual(
            (
                bottleneck["block"],
                bottleneck["team"],
                bottleneck["candidate_minutes"],
                bottleneck["net_minutes"],
            ),
            ("Peak", "specialists", 68, 60),
        )
        self.assertEqual(
            (
                bottleneck["candidate_excess_minutes"],
                bottleneck["baseline_excess_minutes"],
            ),
            (8, 36),
        )
        self.assertEqual(negative["support"]["attempts"], 1898)

    def test_missing_label_retains_all_attempts_and_widens_error(self):
        self.audit = self.data / "partial-audits.csv.gz"
        d, shared, intern = self.review()
        self.assertEqual(d["decision"], "AUDIT")
        self.assertEqual(
            (d["support"]["audited"], d["support"]["unknown"]), (1438, 460)
        )
        g = d["gates"][0]
        self.assertLess(g["observed_low"], g["observed_high"])
        self.assertEqual(len(intern["private-blind-audit.csv"].splitlines()), 461)
        self.assertEqual(
            set(intern["private-blind-audit.csv"].splitlines()[1].split(b",")[1:]),
            {b""},
        )
        for key, blob in shared.items():
            self.assertNotIn(b"case:000", blob, key)
        self.assertIn(b"blind worksheet", shared["review.html"])

    def test_no_audit_does_not_pass_after_all_staffing_fits(self):
        d, _, _ = self.review(False)
        self.assertEqual(d["decision"], "AUDIT")
        self.assertIsNone(d["input_sha256"]["audit"])
        self.assertEqual(d["support"]["audited"], 0)

    def test_freezing_does_not_read_labels(self):
        self.audit.write_bytes(b"invalid data")
        cap = self.prepare()
        self.assertNotIn(b"audited_route", cap)
        self.assertNotIn(b"truth", cap)
        with self.assertRaises(Invalid):
            routing.assess(cap, sha(cap), *self.sources, self.audit)

    def test_tampered_lock_and_inputs_explicitly_fail(self):
        raw = self.prepare()
        h = sha(raw)
        with self.assertRaisesRegex(Invalid, "externally recorded"):
            routing.assess(raw + b" ", h, *self.sources, self.audit)
        self.sources[2] = self.dir / "rewritten.csv"
        self.sources[2].write_bytes(
            gzip.decompress((self.data / "candidate.csv.gz").read_bytes()) + b""
        )
        self.assertEqual(
            routing.assess(raw, h, *self.sources, self.audit)[0]["decision"],
            "PILOT_REVIEW",
        )
        first, *records = self.sources[2].read_bytes().splitlines(keepends=True)
        self.sources[2].write_bytes(first + b"".join(reversed(records)))
        with self.assertRaisesRegex(Invalid, "changed after freeze"):
            routing.assess(raw, h, *self.sources, self.audit)

    def test_unknown_version_and_foreign_id_refused(self):
        p = self.sources[2]
        for f, t, msg in (
            (b"char-route-v2", b"foreign-v4", "version"),
            (b"case:000", b"other:000", "not in"),
        ):
            self.sources[2] = self.altered(p, f, t, "change-" + msg.replace(" ", "-"))
            with self.assertRaisesRegex(Invalid, msg):
                self.prepare()

    def test_missing_receipts_fall_back_without_disappearing(self):
        raw = gzip.decompress(self.sources[2].read_bytes()).splitlines(keepends=True)
        removed = raw[1].split(b",")[0]
        p = self.dir / "missing.csv"
        p.write_bytes(b"".join(raw[:1] + raw[2:]))
        self.sources[2] = p
        d, _, _ = self.review()
        self.assertEqual(d["model_actions"]["candidate"]["absent"], 1)
        self.assertEqual(d["support"]["attempts"], 1898)
        self.assertIn(removed + b",", gzip.decompress(self.sources[0].read_bytes()))
        self.assertEqual(sum(cell["candidate_unavailable"] for cell in d["load"]), 1)
        self.assertEqual(sum(cell["candidate_reviews"] for cell in d["load"]), 173)

    def test_privacy_and_schema_fail_closed(self):
        self.sources[0] = self.altered(
            self.sources[0], b"review_team\n", b"review_team,Subject\n", "not-sanitized"
        )
        with self.assertRaisesRegex(Invalid, "CSV header"):
            self.prepare()

    def test_reference_cannot_be_relabelled_for_a_historical_pass(self):
        p = json.loads(self.policy.read_bytes())
        p["origin"] = "historical"
        self.policy = self.dir / "claimed.json"
        self.policy.write_bytes(dump(p))
        d, shared, _ = self.review()
        self.assertEqual(d["evidence_origin"], "rehearsal")
        self.assertNotIn(b"Declared historical export", shared["review.html"])
        self.assertIn(b"Creative Commons", shared["DATA-NOTICE.txt"])

    def test_budget_guard_refuses_an_unstaffed_cell(self):
        original = self.staff.read_bytes().splitlines()
        reduced = [x for x in original if not x.startswith(b"Peak,specialists,")]
        self.assertEqual(len(original) - len(reduced), 1)
        dest = self.dir / "no-peak.csv"
        self.staff = dest
        for sep in (b"\n", b"\r\n"):
            with self.subTest(sep=sep):
                dest.write_bytes(sep.join(original) + sep)
                self.prepare()  # callers may still provide either line ending.
                dest.write_bytes(sep.join(reduced) + sep)
                with self.assertRaisesRegex(Invalid, "no planned staffing"):
                    self.prepare()

    def test_duplicate_audit_and_off_taxonomy_fail(self):
        y = self.dir / "incorrect.csv"
        source = gzip.decompress(self.audit.read_bytes()).splitlines(keepends=True)
        y.write_bytes(b"".join(source + source[1:2]))
        self.audit = y
        with self.assertRaisesRegex(Invalid, "duplicate"):
            self.review()
        r = source[1].split(b",")[0]
        y.write_bytes(source[0] + r + b",unknown-queue\n")
        with self.assertRaisesRegex(Invalid, "unknown audited"):
            self.review()

    def test_sanitized_adapter_can_feed_original_held_out_exports(self):
        out = routing.adapt_ticket_ids(
            self.data / "sanitized-export.csv", self.data / "intake-schedule.csv"
        )
        self.assertEqual(
            out["tickets.csv"], gzip.decompress(self.sources[0].read_bytes())
        )
        j = json.loads(out["adapter.json"])
        self.assertEqual(j["tickets"], 1898)
        self.assertEqual(j["roster_sha256"], sha(out["tickets.csv"]))

    def test_adapter_refuses_unconverted_vendor_time_and_full_export(self):
        for value in (
            b"ID,Created at\nq1,2026-01-01 00:15\n",
            b"ID,Created at,Group\nq1,2000-01-01T00:15:00Z,x\n",
        ):
            path = self.dir / "wrong-export.csv"
            path.write_bytes(value)
            with self.assertRaises(Invalid):
                routing.adapt_ticket_ids(path, self.data / "intake-schedule.csv")

    def test_workload_event_uses_half_open_block_and_explicit_fallback_desk(self):
        schedule = self.dir / "slots.csv"
        schedule.write_bytes(
            b"block,review_team,start_utc,end_utc\n"
            b"early,frontline,2026-06-01T08:00:00Z,2026-06-01T12:00:00Z\n"
            b"late,frontline,2026-06-01T12:00:00Z,2026-06-01T16:00:00Z\n"
            b"mid,specialists,2026-06-01T10:00:00Z,2026-06-01T15:00:00Z\n"
        )
        data = self.dir / "event.csv"
        data.write_bytes(b"ID,Workload event UTC\nx,2026-06-01T12:00:00Z\n")
        with self.assertRaisesRegex(Invalid, "time alone"):
            routing.adapt_ticket_ids(data, schedule, time_basis="workload-event")
        data.write_bytes(
            b"ID,Workload event UTC,Review team\n"
            b"x,2026-06-01T11:59:59Z,frontline\n"
            b"y,2026-06-01T12:00:00Z,frontline\n"
            b"z,2026-06-01T12:00:00Z,specialists\n"
        )
        output = routing.adapt_ticket_ids(data, schedule, time_basis="workload-event")
        self.assertEqual(
            output["tickets.csv"],
            b"ticket_id,group_id,block,review_team\nx,x,early,frontline\ny,y,late,frontline\nz,z,mid,specialists\n",
        )
        receipt = json.loads(output["adapter.json"])
        self.assertEqual(receipt["time_basis"], "workload-event")
        self.assertEqual(receipt["timestamp_field"], "Workload event UTC")
        self.assertEqual(receipt["inputs"]["schedule"], sha(schedule.read_bytes()))
        self.assertNotIn(b"2026-06-01", output["adapter.json"])

    def test_workload_event_refuses_gap_utc_inference_and_extra_fields(self):
        schedule = self.dir / "slots.csv"
        schedule.write_bytes(
            b"block,review_team,start_utc,end_utc\n"
            b"early,desk,2026-06-01T08:00:00Z,2026-06-01T12:00:00Z\n"
            b"late,desk,2026-06-01T13:00:00Z,2026-06-01T16:00:00Z\n"
        )
        source = self.dir / "event.csv"
        for msg, data in (
            (
                "no declared workload slot",
                b"ID,Workload event UTC\nx,2026-06-01T12:00:00Z\n",
            ),
            (
                "no declared workload slot",
                b"ID,Workload event UTC\nx,2026-06-01T16:00:00Z\n",
            ),
            (
                "Workload event UTC",
                b"ID,Workload event UTC\nx,2026-06-01T11:00:00+00:00\n",
            ),
            (
                "no final Group or customer details",
                b"ID,Workload event UTC,Subject\nx,2026-06-01T11:00:00Z,test\n",
            ),
            (
                "requires sanitized ID,Workload event UTC",
                b"ID,Created at,Workload event UTC\n",
            ),
        ):
            with self.subTest(detail=msg):
                source.write_bytes(data)
                with self.assertRaisesRegex(Invalid, msg):
                    routing.adapt_ticket_ids(
                        source, schedule, time_basis="workload-event"
                    )

    def test_packet_replay_binds_share_and_internal_files(self):
        _, public, private = self.review()
        received = self.dir / "packet"
        received.mkdir()
        for k, v in (public | private).items():
            (received / k).write_bytes(v)
        packet_exact(received, public, private)
        (received / "private-confirmed-errors.csv").write_bytes(b"not original")
        with self.assertRaisesRegex(Invalid, "errors.csv"):
            packet_exact(received, public, private)


class Mechanics(unittest.TestCase):
    def test_group_estimand_differs_from_physical_staffing(self):
        d, _, _ = scenario("normal")
        p = d["plan"]
        a = routing.Ticket("a", "same", "Peak", "special")
        roster = {str(i): replace(a, key=str(i)) for i in range(100)}
        roster["last"] = replace(a, key="last", group="separate")
        good = {k: routing.Route("auto", "cards") for k in roster}
        candidate = {k: routing.Route("review", None) for k in roster if k != "last"}
        candidate["last"] = routing.Route("auto", "cash")
        staff = {("Peak", "special"): (30, 4)}
        report, _, _ = routing.assess_rows(
            p, staff, roster, good, candidate, {k: "cards" for k in roster}
        )
        self.assertEqual(report["load"][0]["candidate_minutes"], 400)
        self.assertEqual(report["load"][0]["candidate_excess_minutes"], 370)
        self.assertEqual(report["gates"][0]["groups"], 2)
        self.assertEqual(report["gates"][0]["observed_low"], 50)

    def test_routing_view_explains_confidence_min_groups_and_folds_passing_teams(self):
        from switchproof import routing_view

        d, _, _ = scenario("incomplete")
        html_en = routing_view.render(d)
        html_zh = routing_view.render(d, chinese=True)
        min_g = f"{d['plan']['risk']['minimum_groups']:,}"
        conf_pct = f"{100 * d['plan']['risk']['confidence']:.1f}%"
        self.assertIn(conf_pct, html_en)
        self.assertIn(min_g, html_en)
        self.assertIn("Incumbent (tickets / total min)", html_en)
        self.assertIn(conf_pct, html_zh)
        self.assertIn(min_g, html_zh)

        # Synthesize 3+ teams (>15 gates) with one unresolved scope and two passing scopes
        extra_gates = list(d["gates"])
        for team in ("tier1-pass-a", "tier1-pass-b"):
            for m in routing.GATES:
                extra_gates.append(
                    {
                        "scope": team,
                        "metric": m,
                        "groups": 300,
                        "low": 0.0,
                        "high": 1.0,
                        "cap": 10.0,
                        "observed_low": 0.2,
                        "observed_high": 0.2,
                        "status": "pass",
                    }
                )
        multi_doc = {**d, "gates": extra_gates}
        folded_html = routing_view.render(multi_doc)
        self.assertIn("fully passing team scopes", folded_html)


class OperatorHandoff(unittest.TestCase):
    """A fresh team can finish someone else's preprocessed work, without importing raw tickets."""

    setUp = RouteWorkflow.setUp
    prepare = RouteWorkflow.prepare
    review = RouteWorkflow.review

    def test_concurrent_desks_require_explicit_assignment(self):
        source = self.data / "sanitized-export.csv"
        raw = source.read_bytes().splitlines()
        # Both desks in overlapping slots work with the explicit operator projection.
        plan = self.data / "intake-schedule.csv"
        self.assertEqual(
            routing.adapt_ticket_ids(source, plan)["tickets.csv"],
            gzip.decompress(self.sources[0].read_bytes()),
        )
        tiny = self.dir / "single-desk-projection.csv"
        tiny.write_bytes(b"ID,Created at\n" + raw[1].rsplit(b",", 1)[0] + b"\n")
        with self.assertRaisesRegex(Invalid, "time alone"):
            routing.adapt_ticket_ids(tiny, plan)
        dated = self.dir / "repeat.csv"
        payload = (
            plan.read_bytes()
            + b"Peak,specialists,2000-01-02T00:00:00Z,2000-01-02T01:00:00Z\n"
        )
        dated.write_bytes(payload)
        with self.assertRaisesRegex(Invalid, "distinct block"):
            routing.adapt_ticket_ids(source, dated)

    def test_successive_audits_merge_without_blank_wiping(self):
        raw = self.prepare()
        pin = sha(raw)
        main = self.data / "partial-audits.csv.gz"
        _, _, scripts = make_packet(raw, pin, *self.sources, main)
        ids = {
            x.split(b",")[0]
            for x in scripts["private-blind-audit.csv"].splitlines()[1:]
        }
        original = gzip.decompress(self.audit.read_bytes()).splitlines(keepends=True)
        first, tbody = original[0], original[1:]
        unknown_file = self.dir / "returned.csv"
        filled = [row for row in tbody if row.split(b",")[0] in ids]
        unknown_file.write_bytes(first + b"".join(filled))
        doc, _, _ = make_packet(raw, pin, *self.sources, [main, unknown_file])
        self.assertEqual(doc["support"]["audited"], 1898)
        self.assertEqual(doc["decision"], "PILOT_REVIEW")
        blank = self.dir / "blanks.csv"
        blank.write_bytes(scripts["private-blind-audit.csv"])
        self.assertEqual(
            make_packet(raw, pin, *self.sources, [main, unknown_file, blank])[0][
                "support"
            ]["audited"],
            1898,
        )
        key, label = filled[0].strip().split(b",")
        bad = self.dir / "conflict.csv"
        bad.write_bytes(
            first
            + key
            + b","
            + ("cash" if label != b"cash" else "cards").encode()
            + b"\n"
        )
        with self.assertRaisesRegex(Invalid, "conflicting"):
            make_packet(raw, pin, *self.sources, [self.audit, bad])

    def test_candidate_missing_cap_stops_instead_of_sending_to_label_audit(self):
        source = self.sources[2]
        head, *body = gzip.decompress(source.read_bytes()).splitlines(keepends=True)
        altered = self.dir / "candidate-fail.csv"
        altered.write_bytes(head + b"".join(body[800:]))
        self.sources[2] = altered
        d, shared, _ = self.review()
        self.assertEqual(d["decision"], "STOP_RESULTS")
        self.assertIn(b"Label adjudication cannot solve this", shared["review.html"])
        self.assertEqual(d["model_actions"]["candidate"]["absent"], 800)

    def test_check_shared_zip_works_without_internal_worksheets(self):
        from io import BytesIO
        from zipfile import ZipFile
        from switchproof.studio_package import zipped
        from switchproof.routing_io import check_brief

        _, share, private = self.review()
        path = self.dir / "shareable-brief.zip"
        blob = zipped(share)
        path.write_bytes(blob)
        self.assertEqual(check_brief(path, sha(blob)), sha(blob))
        with self.assertRaisesRegex(Invalid, "independently recorded digest"):
            check_brief(path, "0" * 64)
        path.write_bytes(zipped(share | private))
        with self.assertRaisesRegex(Invalid, "no internal sheets"):
            check_brief(path)
        buf = BytesIO()
        with ZipFile(buf, "w") as z:
            for name, content in share.items():
                z.writestr(name, content + (b"x" if name == "review.html" else b""))
        path.write_bytes(buf.getvalue())
        with self.assertRaisesRegex(Invalid, "changed"):
            check_brief(path)
