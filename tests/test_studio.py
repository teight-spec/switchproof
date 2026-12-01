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
