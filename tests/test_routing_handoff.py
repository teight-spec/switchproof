"""Receipt reading is recipient-side evidence, not approval or a private intake."""

import base64
import http.client
import json
from threading import Thread
import unittest
from unittest.mock import patch
from switchproof.contracts import Invalid, dump, sha
from switchproof.routing_handoff import browser_inspect, inspect_received, print_claim
from switchproof.routing_io import scenario
from switchproof.studio import create_server
from switchproof.studio_package import zipped


class RoutingHandoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples = {
            name: scenario(name) for name in ("normal", "constrained", "incomplete")
        }

    def supplied(self, name):
        doc, shared, _ = self.examples[name]
        data = zipped(shared)
        return doc, data, sha(data)

    def test_received_cap_reason_with_separate_digest_only(self):
        original, blob, pin = self.supplied("constrained")
        self.assertNotEqual(pin, original["lock_sha256"])
        for mismatch in (original["lock_sha256"], "0" * 64):
            with self.assertRaisesRegex(Invalid, "not the frozen-input lock digest"):
                inspect_received(blob, mismatch)
        d = inspect_received(blob, " " + pin.upper() + "\n")
        self.assertEqual(d["zip_sha256"], pin)
        self.assertEqual(d["state"], "STOP_CAPACITY")
        self.assertIn("68 minutes", d["finding"]["en"]["next"])
        self.assertIn("60 net minutes", d["finding"]["en"]["next"])
        self.assertIn("至少 8 分钟", d["finding"]["zh-CN"]["next"])
        self.assertIn("No sender identity", d["notice"]["en"])
        self.assertIn("ticket creation alone is intake", d["timing_notice"]["en"])
        self.assertNotIn(b"case:000", dump(d))
        self.assertNotIn(b"<b>", dump(d))

    def test_no_pin_no_claim_or_self_certifying_hash(self):
        _, blob, pin = self.supplied("normal")
        d = inspect_received(blob, " ")
        self.assertEqual(set(d), {"verification", "notice"})
        self.assertEqual(d["verification"], "internal_only")
        self.assertNotIn(pin, print_claim(d, "en"))
        self.assertNotIn("pilot", print_claim(d, "en"))

    def test_passing_rehearsal_cannot_imply_clearance(self):
        _, blob, pin = self.supplied("normal")
        d = inspect_received(blob, pin)
        self.assertEqual(d["state"], "PILOT_REVIEW")
        self.assertIn("rehearsal", d["finding"]["en"]["title"])
        self.assertIn(
            "Do not use the example to start a real pilot", d["finding"]["en"]["next"]
        )

    def test_reviewer_does_not_need_private_audit_when_coverage_missing(self):
        _, blob, pin = self.supplied("incomplete")
        d = inspect_received(blob, pin)
        self.assertEqual(d["state"], "AUDIT")
        self.assertEqual(d["coverage"]["unknown"], 460)
        self.assertIn("Ask the producer", d["finding"]["en"]["next"])
        self.assertIn("not in this ZIP", d["finding"]["en"]["next"])

    def test_only_shareable_archive_with_exact_manifest(self):
        _, shared, private = self.examples["incomplete"]
        bad = [
            zipped(shared | private),
            zipped(shared | {"review.html": b"old version printout"}),
        ]
        for blob in bad:
            with (
                self.subTest(len=len(blob)),
                self.assertRaisesRegex(Invalid, "five intact report files"),
            ):
                inspect_received(blob, sha(blob))

    def rebuilt(self, name, change):
        _, shared, _ = self.examples[name]
        fresh = dict(shared)
        d = json.loads(shared["decision.json"])
        change(d)
        fresh["decision.json"] = dump(d)
        fresh["SHA256.json"] = dump(
            {k: sha(b) for k, b in fresh.items() if k != "SHA256.json"}
        )
        blob = zipped(fresh)
        return blob, sha(blob)

    def test_bounded_claim_rejects_inconsistent_shift_arithmetic_after_an_exact_digest_match(
        self,
    ):
        for change in (
            lambda d: d["load"][0].update(candidate_minutes=5),
            lambda d: d.update(decision="PILOT_REVIEW"),
            lambda d: d["support"].update(unknown=3),
            lambda d: d.update(evidence_origin="historical"),
            lambda d: d["gates"][0].update(cap=11),
            lambda d: d["gates"][0].update(high=70),
            lambda d: d["gates"][0].update(groups=1),
        ):
            blob, pin = self.rebuilt("constrained", change)
            with self.assertRaisesRegex(
                Invalid, "does not contain a valid routing decision"
            ):
                inspect_received(blob, pin)

    def test_rounding_does_not_reject_a_supported_boundary_claim(self):
        blob, pin = self.rebuilt(
            "normal", lambda d: d["gates"][0].update(high=d["gates"][0]["cap"])
        )
        self.assertEqual(inspect_received(blob, pin)["state"], "PILOT_REVIEW")

    def test_receiver_loopback_response_does_not_cache_or_extract_report(self):
        _, blob, pin = self.supplied("constrained")
        payload = {"bundle": base64.b64encode(blob).decode(), "expect": pin}
        srv = create_server()
        self.addCleanup(srv.server_close)
        th = Thread(target=srv.serve_forever, daemon=True)
        th.start()
        self.addCleanup(th.join, 2)
        self.addCleanup(srv.shutdown)
        request = http.client.HTTPConnection(srv.host, timeout=3)
        self.addCleanup(request.close)
        with patch(
            "switchproof.routing_io.TemporaryDirectory",
            side_effect=AssertionError("recipient used disk"),
        ):
            request.request(
                "POST",
                srv.prefix + "routing/inspect-brief",
                json.dumps(payload),
                {"X-Switchproof-Session": "local", "Content-Type": "application/json"},
            )
            answer = request.getresponse()
            self.assertEqual(answer.status, 200)
            self.assertEqual(answer.getheader("Cache-Control"), "no-store")
            self.assertEqual(json.loads(answer.read())["state"], "STOP_CAPACITY")
        self.assertEqual(len(srv.routing_packets), 0)
        with self.assertRaisesRegex(Invalid, "received brief request"):
            browser_inspect(dict(payload, audit="not allowed here"))
