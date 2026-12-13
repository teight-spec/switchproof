"""The browser reader opens verified receipt ZIPs and never takes rollout actions."""

from __future__ import annotations
import base64
from .contracts import Invalid
from .docket_io import archive_summary, fixture
from .docket_view import packet, render
from .web import CLIENT_JS, CSS, page

FILE_LIMIT = 8 * 1024 * 1024

READER_CSS = """
.hero h1 {
  font-size: clamp(36px, 5.8vw, 66px);
}

.reader-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #225545;
  border-radius: 9px;
  color: #fff;
  background: #1f5748;
  padding: 10px 14px;
  font: 600 14px system-ui;
  cursor: pointer;
  text-decoration: none;
}

.button.secondary {
  color: #134537;
  background: #e0efe3;
}

.button.alt {
  color: #fff;
  background: #1b473d;
  border-color: #91c2ab;
}

.button:hover {
  filter: brightness(0.95);
}

.button[disabled] {
  opacity: 0.55;
  cursor: wait;
}

.paper {
  display: grid;
  gap: 12px;
}

.paper label {
  display: grid;
  color: #2f584b;
  font-weight: 600;
  font-size: 13px;
  gap: 5px;
}

.paper input {
  color: #173c31;
  width: 100%;
  font: 14px/1.35 system-ui;
  min-width: 0;
  padding: 9px 10px;
  border: 1px solid #a5bdab;
  border-radius: 6px;
  background: #fafbf5;
}

.paper input[type="file"] {
  padding: 11px;
  background: #eef2e8;
}

.paper input::file-selector-button {
  padding: 6px 10px;
  background: #d4e4d4;
  border: 1px solid #9eb5a0;
  border-radius: 5px;
  color: #173c31;
  font-weight: 600;
  margin-right: 8px;
}

.paper input::placeholder {
  color: #607d72;
}

.reaction {
  margin: 13px 0;
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
}

@media (max-width: 760px) {
  .paper input[type="file"] {
    padding: 9px;
  }
}
"""

READER_BODY = """
<section class="hero"><div><span class="eyebrow">From evidence to a release decision</span><h1>Review the release.</h1><p>Follow every preplanned window, including failed requests and labels that arrived too late. Review the evidence your team recorded, without running the target application.</p><div class="reader-actions"><button id="open-adverse" class="button secondary" type="button">Open the adverse replay</button><button id="open-clean" class="button alt" type="button">Open the clean replay</button></div></div><div class="hero-aside"><b>2 windows</b><small>Optical digit prediction, actual comparator models</small><b>Offline</b><small>Review only; no rollout is performed.</small></div></section>
<section class="section" id="inspect"><span class="eyebrow">Your evidence</span><h2>Review a recorded docket.</h2><p>Open the ZIP produced by <code>docket archive</code>. Get the two digests from the shared release record, not from the ZIP. The reader verifies that exact history before rendering it; arithmetic replay is available in the CLI.</p>
<form id="reader" class="box paper">
<label>Docket ZIP <input type="file" id="docket-file" accept=".zip" aria-describedby="archive-hint"></label><small id="archive-hint">Up to 8 MiB compressed. For large studies, use <code>docket report</code>.</small>
<div class="columns"><label>Plan anchor <input id="anchor" spellcheck="false" autocomplete="off" maxlength="64" placeholder="64-character SHA-256"></label><label>Expected latest receipt <input id="head" spellcheck="false" autocomplete="off" maxlength="64" placeholder="64-character SHA-256"></label></div>
<div><button id="open-docket" class="button" type="submit">Verify and open</button></div></form>
<p id="result-status" role="status" aria-live="polite" class="status-banner"></p><p id="result-links" class="reaction"></p></section>
<details><summary>How to create a docket ZIP and get the two SHA-256 pins</summary><p>This reader is strictly read-only. To record a new multi-window shadow campaign from your terminal:</p><ol class="small"><li><code>switchproof docket new --plan plan.json --calibration cal.csv.gz --out ledger</code> (prints the 64-character <b>Plan anchor</b>)</li><li><code>switchproof docket capture ledger --anchor &lt;ANCHOR&gt; --head &lt;HEAD&gt; --window w1 --attempts w1.attempts.csv.gz</code> (prints the new <b>head</b>)</li><li><code>switchproof docket close ledger --anchor &lt;ANCHOR&gt; --head &lt;HEAD&gt; --window w1 --attempts w1.attempts.csv.gz --labels w1.labels.csv.gz</code> (updates <b>head</b>)</li><li><code>switchproof docket archive ledger --anchor &lt;ANCHOR&gt; --head &lt;LATEST_HEAD&gt; --out docket.zip</code> (creates the ZIP opened above)</li></ol></details>
<details><summary>About the two replays</summary><p>Both use actual supervised predictions from the UCI Optical Recognition of Handwritten Digits corpus. Timing and timeout/missingness conditions are intentionally simulated. The adverse second window shows how an apparently healthy rollout can hide incomplete outcomes. These are not independent datasets or production latency measurements.</p></details>
"""

READER_SCRIPT = (
    CLIENT_JS
    + """
const result = $('#result-links');
const statusEl = $('#result-status');
const controls = ['#open-adverse', '#open-clean', '#open-docket'];
async function run(example) {
  result.replaceChildren();
  setStatus(statusEl, 'Verifying the recorded evidence…', 'info');
  for (const s of controls) $(s).disabled = true;
  try {
    let payload = { example };
    if (!example) {
      const file = $('#docket-file').files[0];
      const anchor = $('#anchor').value.trim();
      const head = $('#head').value.trim();
      if (!file) throw Error('Choose a docket ZIP first.');
      if (!isSha256(anchor) || !isSha256(head)) {
        throw Error('Enter both independently recorded SHA-256 digests.');
      }
      if (file.size > 8388608) {
        throw Error('Use the CLI report for this docket: the reader accepts ZIPs up to 8 MiB.');
      }
      payload = {
        anchor: anchor.toLowerCase(),
        head: head.toLowerCase(),
        archive: toBase64(new Uint8Array(await file.arrayBuffer())),
      };
    }
    const data = await postJson('evaluate', payload, 'Could not verify the docket.');
    const tone = data.verdict === 'READY_FOR_CANARY' ? 'ok' : data.verdict === 'HOLD' ? 'error' : 'warn';
    setStatus(
      statusEl,
      data.verdict.replaceAll('_', ' ') + ' · ' + (example ? 'replayed from the reference exports' : 'matched recorded history'),
      tone,
    );
    for (const [url, name, download] of [
      [data.prefix + 'review-en', 'Read decision'],
      [data.prefix + 'review-zh', '中文结论'],
      [data.prefix + 'review.zip', 'Save all review files', 'switchproof-docket-review.zip'],
    ]) {
      const a = document.createElement('a');
      a.href = url;
      a.textContent = name;
      if (download) a.download = download;
      result.append(a);
    }
    result.firstChild.focus();
  } catch (err) {
    setStatus(statusEl, err.message, 'error');
  } finally {
    for (const s of controls) $(s).disabled = false;
  }
}
$('#open-adverse').onclick = () => run('adverse');
$('#open-clean').onclick = () => run('clean');
$('#reader').onsubmit = e => { e.preventDefault(); run(null); };
"""
)


def browser_study(req):
    if (
        isinstance(req, dict)
        and set(req) == {"example"}
        and req["example"] in ("clean", "adverse")
    ):
        doc, data = fixture(req["example"])
    else:
        if (
            not isinstance(req, dict)
            or set(req) != {"archive", "anchor", "head"}
            or not all(isinstance(s, str) for s in req.values())
        ):
            raise Invalid("request must include a ZIP, plan anchor and head")
        blob = base64.b64decode(req["archive"], validate=True)
        if len(blob) > FILE_LIMIT:
            raise Invalid("docket ZIP exceeds the reader's 8 MiB limit")
        doc, attribution = archive_summary(blob, req["anchor"], req["head"])
        data = packet(doc, attribution)
    return doc, data


def reader_html():
    return page(
        "Switchproof · Release dockets",
        READER_BODY,
        lang="en",
        extra_css=READER_CSS,
        skip_href="#main",
        skip_label="Skip to the release reader",
        header_right='<nav aria-label="Workspaces" class="workspace-nav"><a href="../routing/" title="Ticket routing with shift review capacity">Ticket routing (3.1)</a><span aria-current="page">Shadow docket reader (2.0)</span><a href="../" title="Single-pass selective classifier comparison">One-off comparison (1.0)</a></nav>',
        footer="Private release reader · no cloud upload · stop the app with Ctrl+C",
        script=READER_SCRIPT,
    ).encode()


def view_html(doc, chinese=False):
    return render(doc, chinese, standalone=False).encode()
