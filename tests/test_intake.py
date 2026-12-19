"""Intake validates the frozen schema but cannot open audit or certify evidence."""

import base64
import gzip
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from switchproof import routing
from switchproof.contracts import Invalid, dump, sha
from switchproof.routing_intake import preflight, plain_text
from switchproof.routing_io import browser_preflight, browser_prep, materialize


class IntakeTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = materialize(self.root / "rehearsal")
        self.paths = {
            k: self.source / f
            for k, f in zip(
                ("policy", "staffing", "tickets", "incumbent", "candidate"),
                (
                    "policy.json",
                    "staffing-normal.csv",
                    "tickets.csv.gz",
                    "incumbent.csv.gz",
                    "candidate.csv.gz",
                ),
            )
        }

    def change(self, role, content):
        p = self.root / ("opaque-path-MUST-NOT-BE-LOGGED-" + role)
        p.write_bytes(content)
        self.paths[role] = p

    def check(self):
        return preflight(**self.paths)

    def payload(self):
        return {
            k: p.read_text(encoding="utf-8")
            if k == "policy"
            else base64.b64encode(p.read_bytes()).decode()
            for k, p in self.paths.items()
        }

    def test_complete_browser_path_gzip_but_no_audit_dependency(self):
        # An unreadable audit cannot influence the first step.
        (self.source / "audits.csv.gz").write_bytes(b"wrong format")
        before = sorted(self.source.iterdir())
        outcome = self.check()
        self.assertEqual(outcome["status"], "READY_TO_FREEZE")
        self.assertEqual(outcome["coverage"]["receipt_overlap"]["both"], 1898)
        read = self.payload()
        self.assertEqual(browser_preflight(read), outcome)
        self.assertEqual(sha(browser_prep(read)), outcome["draft_lock_sha256"])
        with self.assertRaisesRegex(Invalid, "routing intake"):
            browser_preflight(dict(read, audit="forbidden at intake"))
        self.assertEqual(sorted(self.source.iterdir()), before)
        self.assertNotIn(b"case:00000", dump(outcome))
        self.assertNotIn("decision", outcome)

    def test_neither_per_arm_totals_nor_error_rows_prove_pair_availability(self):
        a, b = (
            ("incumbent", "word-route-v1", "opaque-1"),
            ("candidate", "char-route-v2", "opaque-2"),
        )
        self.change(
            "tickets",
            routing.to_csv(
                routing.ROSTER,
                (
                    ("opaque-1", "g1", "Peak", "frontline"),
                    ("opaque-2", "g2", "Peak", "frontline"),
                    ("opaque-3", "g3", "Peak", "frontline"),
                ),
            ),
        )
        for role, revision, case in (a, b):
            self.change(
                role,
                routing.to_csv(
                    routing.RESULT_ACTION,
                    (
                        (case, revision, "auto", "cards"),
                        ("opaque-3", revision, "error", ""),
                    ),
                ),
            )
        d = self.check()
        c = d["coverage"]
        self.assertEqual(d["status"], "READY_TO_FREEZE")
        self.assertEqual(
            c["receipt_overlap"],
            {"both": 1, "incumbent_only": 1, "candidate_only": 1, "neither": 0},
        )
        self.assertEqual(c["both_usable"], 0)
        self.assertEqual(
            c["arms"]["candidate"], {"auto": 1, "review": 0, "error": 1, "absent": 1}
        )
        self.assertEqual(c["largest_candidate_gap"]["candidate_unavailable"], 2)
        self.assertIn("No comparable results", plain_text(d))

    def test_roster_groups_use_all_attempts_without_disclosing_identifiers(self):
        rows = [(f"t-{i}", "private-incident-opaque", "Peak", "frontline") for i in range(60)]
        rows += [("t-60", "separate-a", "Peak", "frontline"), ("t-61", "separate-b", "Peak", "frontline")]
        self.change("tickets", routing.to_csv(routing.ROSTER, rows))
        for role in ("incumbent", "candidate"):
            self.change(role, routing.to_csv(routing.RESULT_ACTION, ()))
        d = self.check()
        self.assertEqual(d["status"], "READY_TO_FREEZE")
        self.assertEqual(d["coverage"]["attempted"], 62)
        self.assertEqual(d["coverage"]["both_usable"], 0)
        self.assertEqual(d["coverage"]["roster_groups"], {
            "declared": 3, "with_multiple_tickets": 1, "largest_ticket_count": 60,
        })
        self.assertIn("largest has 60 tickets", plain_text(d))
        self.assertNotIn(b"private-incident-opaque", dump(d))
        self.assertEqual(browser_preflight(self.payload()), d)

    def test_denominator_authority_survives_header_only_results(self):
        for role in ("incumbent", "candidate"):
            self.change(role, routing.to_csv(routing.RESULT_ACTION, ()))
        d = self.check()
        self.assertEqual(d["status"], "READY_TO_FREEZE")
        c = d["coverage"]
        self.assertEqual(c["attempted"], 1898)
        self.assertEqual(
            c["receipt_overlap"],
            {"both": 0, "incumbent_only": 0, "candidate_only": 0, "neither": 1898},
        )
        self.assertEqual(c["arms"]["incumbent"]["absent"], 1898)

    def test_dependency_checks_are_explicit_and_never_report_pass_for_broken_roster(
        self,
    ):
        self.paths["staffing"] = self.root / "private-identifier-staffing.csv"
        self.change(
            "policy", b'{"private-identifier-key":1,"private-identifier-key":1}'
        )
        self.change("tickets", b"ticket_id,group_id,block,review_team,Subject\n")
        self.change(
            "candidate", b"ticket_id,model_version,label,score\nopaque-x,v2,cards,2\n"
        )
        d = self.check()
        self.assertEqual(d["status"], "FIX_INPUTS")
        self.assertNotIn("coverage", d)
        self.assertNotIn("draft_lock_sha256", d)
        self.assertEqual(
            d["sources"]["incumbent"],
            {"state": "partial", "pending": ["tickets", "policy"]},
        )
        self.assertIn("score outside", d["sources"]["candidate"]["detail"])
        self.assertNotIn("private-identifier", plain_text(d))
        self.assertNotIn(b"private-identifier", dump(d))

    def test_wrong_staff_cell_does_not_hide_foreign_results(self):
        r = gzip.decompress(self.paths["tickets"].read_bytes())
        self.change(
            "tickets", r.replace(b"Mon-PM,frontline\n", b"No-shift,frontline\n", 1)
        )
        self.change(
            "candidate",
            b"ticket_id,model_version,label,score\n001,wrong-version,app,0.6\n",
        )
        d = self.check()
        self.assertIn("no planned staffing", d["sources"]["tickets"]["detail"])
        self.assertIn(
            "not in the attempted roster", d["sources"]["candidate"]["detail"]
        )
        self.assertEqual(d["sources"]["incumbent"]["state"], "checked")

    def test_preserve_text_keys_thresholds_and_exact_prepared_bytes(self):
        self.change(
            "tickets",
            b"\xef\xbb\xbfticket_id,group_id,block,review_team\r\n0007,g1,Peak,frontline\r\n7,g2,Peak,frontline\r\n",
        )
        self.change(
            "incumbent",
            b"ticket_id,model_version,decision,route\n0007,word-route-v1,review,\n",
        )
        self.change(
            "candidate",
            b"ticket_id,model_version,label,score\n7,char-route-v2,cards,0.70\n0007,char-route-v2,cards,0.6999999\n",
        )
        d = self.check()
        self.assertEqual(d["status"], "READY_TO_FREEZE")
        self.assertEqual(d["coverage"]["receipt_overlap"]["both"], 1)
        self.assertEqual(
            d["coverage"]["arms"]["candidate"],
            {"auto": 1, "review": 1, "error": 0, "absent": 0},
        )
        self.assertEqual(
            sha(routing.create_lock(*self.paths.values())), d["draft_lock_sha256"]
        )
        p = self.paths["candidate"]
        p.write_bytes(p.read_bytes().replace(b"0.70\n", b"0.71\n"))
        changed = self.check()
        self.assertEqual(changed["coverage"], d["coverage"])
        self.assertNotEqual(changed["draft_lock_sha256"], d["draft_lock_sha256"])
