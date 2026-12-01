import base64
import http.client
import io
import json
import threading
import unittest
import zipfile
from pathlib import Path
from switchproof.studio import create_server
from switchproof.contracts import sha

SAMPLE = Path(__file__).resolve().parents[1] / "switchproof/sample"


class StudioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = create_server()
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        cls.t.join()

    def request(self, path="", data=None, extra=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_port, timeout=20)
        headers = {"X-Switchproof-Session": "local", "Content-Type": "application/json"}
        headers.update(extra or {})
        c.request(
            "POST" if data is not None else "GET",
            self.srv.prefix + path,
            json.dumps(data).encode() if data is not None else None,
            headers,
        )
        res = c.getresponse()
        result = res.status, res.read()
        c.close()
        return result

    def test_workspace_and_no_remote_calls(self):
        status, html = self.request()
        self.assertEqual(status, 200)
        self.assertIn(b"Start a release review", html)
        self.assertNotIn(b"https://", html)

    def test_real_file_import_gzip_and_download(self):
        policy = (SAMPLE / "policy.json").read_text()
        status, body = self.request(
            "evaluate",
            {
                "csv": base64.b64encode(
                    (SAMPLE / "paired.csv.gz").read_bytes()
                ).decode(),
                "policy": policy,
                "gzip": True,
            },
        )
        self.assertEqual(status, 200)
        resp = json.loads(body)
        self.assertEqual(resp["decision"], "MORE_EVIDENCE")
        status, html = self.request(resp["prefix"] + "report.html")
        self.assertEqual(status, 200)
        self.assertIn(b"Cost rehearsal", html)
        status, zipbytes = self.request(resp["prefix"] + "packet.zip")
        self.assertEqual(status, 200)
        with zipfile.ZipFile(io.BytesIO(zipbytes)) as z:
            manifest = json.loads(z.read("manifest.json"))
            self.assertEqual(len(z.namelist()), 6)
            for name, h in manifest["files"].items():
                self.assertEqual(sha(z.read(name)), h)

    def test_sample_matches_editor_import(self):
        status, body = self.request("evaluate", {"example": True})
        self.assertEqual(status, 200)
        prefix = json.loads(body)["prefix"]
        status, data = self.request(prefix + "decision.zh.html")
        self.assertIn("证据还不够。".encode(), data)

    def test_friendly_invalid_csv(self):
        status, body = self.request(
            "evaluate",
            {
                "csv": "YmFk",
                "policy": (SAMPLE / "policy.json").read_text(),
                "gzip": False,
            },
        )
        self.assertEqual(status, 400)
        self.assertIn("header", json.loads(body)["error"])

    def test_scope_is_loopback_and_session_bound(self):
        self.assertEqual(self.request(extra={"Host": "not-local.invalid"})[0], 404)
        self.assertEqual(
            self.request(
                "evaluate", {"example": True}, {"Origin": "https://example.org"}
            )[0],
            403,
        )
        self.assertEqual(
            self.request(
                "evaluate", {"example": True}, {"X-Switchproof-Session": "missing"}
            )[0],
            403,
        )

    def test_empty_unknown_and_malformed(self):
        self.assertEqual(self.request("not-a-file")[0], 404)
        self.assertEqual(self.request("evaluate", {})[0], 400)

    def test_session_does_not_expose_input_text(self):
        self.assertEqual(self.request("local/input.csv")[0], 404)

    def test_docket_reader_and_pinned_archive(self):
        from switchproof.docket_io import fixture

        status, html = self.request("reader/")
        self.assertEqual(status, 200)
        self.assertIn(b"Review a recorded docket", html)
        self.assertNotIn(b"https://", html)
        status, data = self.request("reader/evaluate", {"example": "adverse"})
        self.assertEqual(status, 200)
        result = json.loads(data)
        self.assertEqual(result["verdict"], "HOLD")
        prefix = result["prefix"].removeprefix("../")
        response, review = self.request(prefix + "review-zh")
        self.assertEqual(response, 200)
        self.assertIn("不要推广".encode(), review)
        code, zipdata = self.request(prefix + "review.zip")
        self.assertEqual(code, 200)
        with zipfile.ZipFile(io.BytesIO(zipdata)) as archive:
            self.assertIn("docket.zip", archive.namelist())
            self.assertIn("DATA-NOTICE.txt", archive.namelist())
        doc, archive = fixture("clean")
        payload = {
            "archive": base64.b64encode(archive["docket.zip"]).decode(),
            "anchor": doc["anchor"],
            "head": "0" * 64,
        }
        code, response = self.request("reader/evaluate", payload)
        self.assertEqual(code, 400)
        self.assertIn("head differs", json.loads(response)["error"])
        payload["head"] = doc["head"]
        code, response = self.request("reader/evaluate", payload)
        self.assertEqual(code, 200)
        data = json.loads(response)
        self.assertEqual(data["verdict"], "READY_FOR_CANARY")
        p = data["prefix"].removeprefix("../")
        self.assertIn(b"Arithmetic was not replayed", self.request(p + "review-en")[1])

    def test_ticket_workflow_freeze_assess_and_separate_downloads(self):
        from switchproof.routing_io import asset_dir

        sample = asset_dir()

        def f(n):
            return base64.b64encode(sample.joinpath(n).read_bytes()).decode()

        response, html = self.request("routing/")
        self.assertEqual(response, 200)
        self.assertIn(b"Review a router switch", html)
        self.assertNotIn(b"https://", html)
        prepared = {
            "policy": sample.joinpath("policy.json").read_text(encoding="utf-8"),
            "staffing": f("staffing-constrained.csv"),
            "tickets": f("tickets.csv.gz"),
            "incumbent": f("incumbent.csv.gz"),
            "candidate": f("candidate.csv.gz"),
        }
        response, raw = self.request("routing/freeze", prepared)
        self.assertEqual(response, 200)
        data = json.loads(raw)
        self.assertEqual(data["attempts"], 1898)
        self.assertEqual(sha(data["lock"].encode()), data["pin"])
        body = {k: prepared[k] for k in ("tickets", "incumbent", "candidate")}
        body.update(lock=data["lock"], expect="0" * 64, audit=[f("audits.csv.gz")])
        response, raw = self.request("routing/assess", body)
        self.assertEqual(response, 400)
        self.assertIn("externally recorded", json.loads(raw)["error"])
        body["expect"] = data["pin"]
        response, raw = self.request("routing/assess", body)
        self.assertEqual(response, 200)
        result = json.loads(raw)
        self.assertEqual(result["decision"], "STOP_CAPACITY")
        p = result["prefix"].removeprefix("../")
        self.assertIn("至少 8 分钟".encode(), self.request(p + "review.zh.html")[1])
        zipped_bytes = self.request(p + "shareable-brief.zip")[1]
        with zipfile.ZipFile(io.BytesIO(zipped_bytes)) as pack:
            self.assertEqual(
                set(pack.namelist()),
                {
                    "review.html",
                    "review.zh.html",
                    "decision.json",
                    "DATA-NOTICE.txt",
                    "SHA256.json",
                },
            )
        self.assertIn(b"ticket_id", self.request(p + "private-blind-audit.csv")[1])
