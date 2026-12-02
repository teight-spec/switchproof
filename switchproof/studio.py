"""A loopback-only, ephemeral file picker for people who don't use the CLI."""

from __future__ import annotations
import base64
import binascii
import collections
import json
import secrets
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, BoundedSemaphore
from importlib.resources import files
from pathlib import Path
from html import escape
from .contracts import Invalid, parse_json, sha
from .bundle import compute, materialize_sample
from .web import CLIENT_JS, CSS, page
from . import docket_studio, routing_studio, routing_io
from .routing_handoff import browser_inspect
from .studio_package import zipped

BODY_LIMIT = 12 * 1024 * 1024
FILE_LIMIT = 8 * 1024 * 1024

STUDIO_CSS = """
textarea {
  width: 100%;
  min-height: 280px;
  padding: 13px;
  background: #fafbf6;
  color: #143935;
  border: 1px solid #a5b7a9;
  border-radius: 8px;
  font: 13px/1.5 ui-monospace, Menlo, monospace;
}

button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--accent-strong);
  color: #f4fff7;
  border: 1px solid var(--accent-strong);
  border-radius: 9px;
  padding: 10px 16px;
  font: 600 14px system-ui;
  cursor: pointer;
}

button:hover {
  filter: brightness(0.95);
}

button:disabled {
  opacity: 0.58;
  cursor: wait;
}

.hero button {
  background: var(--aqua);
  color: var(--ink);
  border-color: var(--aqua);
}

.actions {
  margin: 16px 0;
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.picker {
  position: relative;
  display: grid;
  place-content: center;
  gap: 5px;
  text-align: center;
  min-height: 136px;
  padding: 20px;
  border: 1px dashed #709182;
  border-radius: 10px;
  color: var(--ink);
  background: #edf2e8;
  cursor: pointer;
}

.picker:focus-within,
.picker.over {
  outline: 3px solid var(--focus);
  outline-offset: 2px;
  background: #dceee3;
}

.picker strong {
  font-size: 16px;
}

.picker small {
  color: var(--muted);
}

.picker input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
}

.picker .action {
  color: #175f48;
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px 10px;
}

.form-grid label {
  display: grid;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  color: #425c50;
}

.form-grid label.wide {
  grid-column: 1 / -1;
}

.form-grid input {
  width: 100%;
  min-width: 0;
  padding: 8px 10px;
  border: 1px solid #acbba9;
  background: #fcfdf6;
  color: var(--ink);
  border-radius: 6px;
  font: 15px system-ui;
}

.hint {
  margin: 6px 0 14px;
  color: var(--muted);
  font-size: 13px;
}

@media (max-width: 600px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
"""

STUDIO_BODY = """
<section class="hero"><div><span class="eyebrow">Model release studio</span><h1>Should we switch?</h1><p>Compare two classifiers on the same cases. Find out what gets better, what gets worse, and whether the evidence clears your launch conditions.</p><button id="example" type="button">Open the measured study</button></div><div class="hero-aside"><b>3 locales</b><small>Paired intent classification · MASSIVE 1.0</small><b>0 uploads</b><small>Nothing leaves this computer.</small></div></section>
<section class="section"><span class="eyebrow">Your decision</span><h2>Start a release review.</h2><p>Bring paired predictions and a launch policy. Calibration picks a threshold; a separate evaluation decides the gate. Use opaque case and group IDs, not personal information.</p><div class="columns"><div class="box"><h3>1. Choose the evidence</h3><label class="picker" id="drop"><strong id="filename">Drop a predictions file here</strong><span><span class="action">Browse files</span> or drag from your desktop</span><small>CSV or CSV.GZ · up to 8 MiB</small><input id="data" type="file" aria-label="Choose paired predictions CSV or CSV.GZ" accept=".csv,.gz"></label><p class="small"><a href="sample.csv.gz" download="paired.csv.gz">Download the example inputs</a> · <a href="policy.json" download="policy.json">Download the policy</a></p><details><summary>CSV columns and IDs</summary><p>One row per labelled case, two models on the same input. Use <code>calibration</code> or <code>evaluation</code> for the split. Rows from the same independent event share a group ID and cannot cross splits. Scores range from 0 to 1; higher means more confident. Choose score thresholds and protected slices before seeing evaluation results.</p><code>split, case_id, group_id, slice, truth, baseline, baseline_score, challenger, challenger_score</code></details></div><div class="box"><h3>2. Set your launch policy</h3><p class="hint">Set the real operating limits before scoring your holdout.</p><div class="form-grid"><label class="wide">Study name<input id="studyName" maxlength="80"></label><label>Wrong actions / 100<input id="errorLimit" type="number" min="0" max="100" step="any"></label><label>Reviews / 100<input id="reviewLimit" type="number" min="0" max="100" step="any"></label><label>Cost of one mistake<input id="wrongCost" type="number" min="0" step="any"></label><label>Cost of one review<input id="reviewCost" type="number" min="0" step="any"></label><label class="wide">Protected slices (comma-separated)<input id="segments" placeholder="Leave blank for overall only"></label></div><details><summary>Full launch policy · JSON</summary><p class="hint">Model names, incumbent threshold, selection grid, cost tolerance, confidence, and minimum independent groups.</p><label for="policy" class="sr">Full policy JSON</label><textarea id="policy" spellcheck="false">POLICY_HERE</textarea></details></div></div><div class="actions"><button id="run" type="button">Evaluate my study</button> <span id="status" class="status-banner" role="status" aria-live="polite"></span></div><p id="result"></p></section>
"""

STUDIO_SCRIPT = (
    CLIENT_JS
    + """
const statusText = $('#status');
const results = $('#result');
let chosenFile = null;
const defs = [
  ['#studyName', ['study'], 'text'],
  ['#errorLimit', ['limits', 'error_per_100'], 'num'],
  ['#reviewLimit', ['limits', 'review_per_100'], 'num'],
  ['#wrongCost', ['costs', 'wrong'], 'num'],
  ['#reviewCost', ['costs', 'review'], 'num'],
  ['#segments', ['required_slices'], 'segments'],
];
function fill() {
  try {
    const p = JSON.parse($('#policy').value);
    for (const [id, path, kind] of defs) {
      const v = path.reduce((a, k) => a[k], p);
      $(id).value = kind === 'segments' ? v.join(', ') : v;
    }
  } catch {
    /* keep last valid summary while editing raw JSON */
  }
}
for (const [id, path, kind] of defs) {
  $(id).addEventListener('input', () => {
    try {
      const p = JSON.parse($('#policy').value);
      let box = p;
      for (const k of path.slice(0, -1)) box = box[k];
      const val = $(id).value;
      box[path.at(-1)] = kind === 'segments'
        ? val.split(',').map(x => x.trim()).filter(Boolean)
        : kind === 'num'
          ? (val === '' ? null : Number(val))
          : val;
      $('#policy').value = JSON.stringify(p, null, 2);
      setStatus(statusText, '');
    } catch {
      setStatus(statusText, 'Fix the full JSON policy before using the form.', 'error');
    }
  });
}
$('#policy').addEventListener('input', fill);
fill();
function pick(f) {
  chosenFile = f || null;
  $('#filename').textContent = f ? f.name : 'Drop a predictions file here';
}
$('#data').addEventListener('change', () => pick($('#data').files[0]));
const drop = $('#drop');
for (const evt of ['dragenter', 'dragover']) {
  drop.addEventListener(evt, e => { e.preventDefault(); drop.classList.add('over'); });
}
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', e => {
  e.preventDefault();
  drop.classList.remove('over');
  pick(e.dataTransfer.files[0]);
});
async function run(example) {
  results.replaceChildren();
  setStatus(statusText, 'Evaluating…', 'info');
  $('#run').disabled = $('#example').disabled = true;
  try {
    let payload = { example: true };
    if (!example) {
      const f = chosenFile || $('#data').files[0];
      if (!f) throw Error('Choose a paired CSV first.');
      if (f.size > 8388608) throw Error('Studio accepts files up to 8 MiB. Use the CLI for larger inputs.');
      payload = {
        gzip: f.name.toLowerCase().endsWith('.gz'),
        csv: toBase64(new Uint8Array(await f.arrayBuffer())),
        policy: $('#policy').value,
      };
    }
    const data = await postJson('evaluate', payload, 'Review failed');
    const tone = data.decision === 'CANARY' ? 'ok' : data.decision === 'HOLD' ? 'error' : 'warn';
    setStatus(statusText, data.decision.replaceAll('_', ' '), tone);
    const open = document.createElement('a');
    const zip = document.createElement('a');
    open.href = data.prefix + 'report.html';
    open.textContent = 'Read the decision';
    zip.href = data.prefix + 'packet.zip';
    zip.textContent = 'Save the complete packet';
    zip.download = 'switchproof-decision.zip';
    results.append(open, ' · ', zip);
    open.focus();
  } catch (e) {
    setStatus(statusText, e.message, 'error');
  } finally {
    $('#run').disabled = $('#example').disabled = false;
  }
}
$('#example').onclick = () => run(true);
$('#run').onclick = () => run(false);
"""
)


def studio_html(policy_text):
    return page(
        "Switchproof · Release studio",
        STUDIO_BODY.replace("POLICY_HERE", escape(policy_text), 1),
        lang="en",
        extra_css=STUDIO_CSS,
        skip_href="#main",
        skip_label="Skip to release studio",
        header_right='<nav aria-label="Workspaces" class="workspace-nav"><a href="routing/">Ticket routing</a><a href="reader/">Release docket</a><span class="meta">One-off studio</span></nav>',
        footer="Private local session. Stop it from the terminal with Ctrl+C. The last three packets remain available until the session closes.",
        script=STUDIO_SCRIPT,
    )


class Handler(BaseHTTPRequestHandler):
    server_version = "Switchproof"

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, *_):
        pass  # no local tokens, filenames, or other data in logs

    def send(self, status, body, kind="application/json", disposition=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'",
        )
        if disposition:
            self.send_header("Content-Disposition", disposition)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def route(self):
        if self.headers.get("Host") != self.server.host or not self.path.startswith(
            self.server.prefix
        ):
            self.send(404, b'{"error":"Not found."}')
            return None
        return self.path[len(self.server.prefix) :]

    def do_GET(self):
        route = self.route()
        if route is None:
            return
        if route == "routing/":
            self.send(200, routing_studio.html(), "text/html; charset=utf-8")
            return
        if route == "routing/reference-inputs.zip":
            self.send(
                200,
                routing_studio.starter(),
                "application/zip",
                'attachment; filename="routing-reference-inputs.zip"',
            )
            return
        if route.startswith("routing-packets/"):
            self.routing_get(route)
            return
        if route == "reader/":
            self.send(200, docket_studio.reader_html(), "text/html; charset=utf-8")
            return
        if route.startswith("dockets/"):
            self.docket_get(route)
            return
        sample = files("switchproof").joinpath("sample")
        if route == "":
            s = studio_html(sample.joinpath("policy.json").read_text(encoding="utf-8"))
            self.send(200, s.encode(), "text/html; charset=utf-8")
            return
        if route in ("sample.csv.gz", "policy.json"):
            name = "paired.csv.gz" if route.endswith("gz") else "policy.json"
            self.send(
                200,
                sample.joinpath(name).read_bytes(),
                "application/octet-stream",
                'attachment; filename="' + name + '"',
            )
            return
        parts = route.split("/")
        with self.server.packet_lock:
            packet = (
                self.server.packets.get(parts[1])
                if len(parts) == 3 and parts[0] == "packets"
                else None
            )
        if packet is not None:
            name = parts[2]
            if name == "packet.zip":
                self.send(
                    200,
                    zipped(packet),
                    "application/zip",
                    'attachment; filename="switchproof-decision.zip"',
                )
                return
            if name in packet:
                kinds = {
                    "report.html": "text/html; charset=utf-8",
                    "decision.zh.html": "text/html; charset=utf-8",
                    "decision.json": "application/json",
                    "manifest.json": "application/json",
                    "changes.csv": "text/csv; charset=utf-8",
                    "DATA-NOTICE.txt": "text/plain; charset=utf-8",
                }
                self.send(200, packet[name], kinds[name])
                return
        self.send(
            404,
            b'{"error":"This artifact is missing or expired. Run the review again."}',
        )

    def docket_get(self, route):
        pieces = route.split("/")
        with self.server.packet_lock:
            cached = self.server.dockets.get(pieces[1]) if len(pieces) == 3 else None
        if cached is None:
            self.send(
                404, b'{"error":"Docket missing or expired; reopen it in the reader."}'
            )
            return
        doc, data = cached
        if pieces[2] in ("review-en", "review-zh"):
            self.send(
                200,
                docket_studio.view_html(doc, pieces[2] == "review-zh"),
                "text/html; charset=utf-8",
            )
        elif pieces[2] == "review.zip":
            self.send(
                200,
                zipped(data),
                "application/zip",
                'attachment; filename="switchproof-docket-review.zip"',
            )
        else:
            self.send(404, b"{}")

    def docket_post(self, req):
        doc, data = docket_studio.browser_study(req)
        key = sha(data["summary.json"])[:24]
        with self.server.packet_lock:
            self.server.dockets[key] = (doc, data)
            self.server.dockets.move_to_end(key)
            while len(self.server.dockets) > 3:
                self.server.dockets.popitem(last=False)
        self.send(
            200,
            json.dumps(
                {"prefix": "../dockets/" + key + "/", "verdict": doc["verdict"]}
            ).encode(),
        )

    def routing_get(self, route):
        parts = route.split("/")
        with self.server.packet_lock:
            files = (
                self.server.routing_packets.get(parts[1]) if len(parts) == 3 else None
            )
        if files is None or parts[2] not in files:
            self.send(404, b'{"error":"Review expired. Reopen the study."}')
            return
        name = parts[2]
        kinds = {
            ".html": "text/html; charset=utf-8",
            ".zip": "application/zip",
            ".csv": "text/csv; charset=utf-8",
            ".json": "application/json",
            ".txt": "text/plain; charset=utf-8",
        }
        download = (
            'attachment; filename="' + name + '"'
            if name.endswith((".zip", ".csv"))
            else None
        )
        self.send(200, files[name], kinds[Path(name).suffix], download)

    def routing_post(self, route, req):
        if route == "routing/inspect-brief":
            self.send(200, json.dumps(browser_inspect(req)).encode())
            return
        if route == "routing/preflight":
            self.send(200, json.dumps(routing_io.browser_preflight(req)).encode())
            return
        if route in ("routing/freeze", "routing/resume"):
            lock = (
                routing_io.browser_prep
                if route == "routing/freeze"
                else routing_io.browser_resume
            )(req)
            o = parse_json(lock)
            self.send(
                200,
                json.dumps(
                    {
                        "lock": lock.decode(),
                        "pin": sha(lock),
                        "attempts": o["tally"]["attempts"],
                    }
                ).encode(),
            )
            return
        if route == "routing/example":
            if not isinstance(req, dict) or set(req) != {"scenario"}:
                raise Invalid("choose one reference rehearsal")
            doc, shared, private = routing_io.scenario(req["scenario"])
        else:
            doc, shared, private = routing_io.browser_assess(req)
        key = sha(shared["decision.json"])[:24]
        data = shared | private | {"shareable-brief.zip": zipped(shared)}
        with self.server.packet_lock:
            self.server.routing_packets[key] = data
            self.server.routing_packets.move_to_end(key)
            while len(self.server.routing_packets) > 3:
                self.server.routing_packets.popitem(last=False)
        self.send(
            200,
            json.dumps(
                {
                    "prefix": "../routing-packets/" + key + "/",
                    "decision": doc["decision"],
                    "origin": doc["evidence_origin"] + " · local review only",
                    "brief_pin": sha(data["shareable-brief.zip"]),
                }
            ).encode(),
        )

    def do_POST(self):
        route = self.route()
        if route is None:
            return
        if route not in (
            "evaluate",
            "reader/evaluate",
            "routing/example",
            "routing/inspect-brief",
            "routing/preflight",
            "routing/freeze",
            "routing/assess",
            "routing/resume",
        ):
            self.send(404, b"{}")
            return
        origin = self.headers.get("Origin")
        if (
            self.headers.get("X-Switchproof-Session") != "local"
            or self.headers.get_content_type() != "application/json"
            or (origin is not None and origin != "http://" + self.server.host)
        ):
            self.send(403, b'{"error":"Use the local Studio window."}')
            return
        if not self.server.eval_slots.acquire(blocking=False):
            self.send(429, b'{"error":"Another review is running; try again shortly."}')
            return
        try:
            count = int(self.headers.get("Content-Length", "0"))
            if not 0 < count <= BODY_LIMIT:
                raise Invalid("request is empty or exceeds the Studio upload limit")
            req = parse_json(self.rfile.read(count))
            if route.startswith("routing/"):
                self.routing_post(route, req)
                return
            if route == "reader/evaluate":
                self.docket_post(req)
                return
            with tempfile.TemporaryDirectory() as tmp:
                t = Path(tmp)
                if (
                    isinstance(req, dict)
                    and set(req) == {"example"}
                    and req["example"] is True
                ):
                    materialize_sample(t)
                    data = t / "paired.csv.gz"
                    pol = t / "policy.json"
                else:
                    if (
                        not isinstance(req, dict)
                        or set(req) != {"csv", "gzip", "policy"}
                        or type(req["gzip"]) is not bool
                        or not isinstance(req["csv"], str)
                        or not isinstance(req["policy"], str)
                    ):
                        raise Invalid("invalid evaluation request")
                    raw = base64.b64decode(req["csv"], validate=True)
                    if len(raw) > FILE_LIMIT:
                        raise Invalid("file exceeds the Studio 8 MiB limit")
                    data = t / ("paired.csv.gz" if req["gzip"] else "paired.csv")
                    data.write_bytes(raw)
                    pol = t / "policy.json"
                    pol.write_bytes(req["policy"].encode())
                r, packet = compute(pol, data)
            key = sha(packet["manifest.json"])[:24]
            with self.server.packet_lock:
                self.server.packets[key] = packet
                self.server.packets.move_to_end(key)
                while len(self.server.packets) > 3:
                    self.server.packets.popitem(last=False)
            self.send(
                200,
                json.dumps(
                    {"prefix": "packets/" + key + "/", "decision": r["decision"]}
                ).encode(),
            )
        except (ValueError, OSError, binascii.Error, OverflowError) as e:
            self.send(400, json.dumps({"error": str(e)}).encode())
        finally:
            self.server.eval_slots.release()


def create_server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    srv.host = f"127.0.0.1:{srv.server_port}"
    srv.prefix = "/" + secrets.token_urlsafe(24) + "/"
    srv.packets = collections.OrderedDict()
    srv.dockets = collections.OrderedDict()
    srv.routing_packets = collections.OrderedDict()
    srv.packet_lock = Lock()
    srv.eval_slots = BoundedSemaphore(1)
    return srv


def serve():
    with create_server() as srv:
        url = "http://" + srv.host + srv.prefix + "routing/"
        print("Local Studio (Ctrl+C to stop):", url, flush=True)
        webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0
