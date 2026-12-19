"""A guided local operator workflow: freeze attempted inputs, then open audited outcomes."""

from html import escape

from . import routing_handoff_ui
from .routing_io import NATIVE, asset_dir
from .routing_view import LOOK
from .studio_package import zipped
from .web import CLIENT_JS, CSS, page

STUDIO_CSS = """
body {
  padding-bottom: 20px;
}

section[hidden] {
  display: none;
}

.hero {
  padding: clamp(24px, 4vw, 48px);
  grid-template-columns: 1.45fr 1fr;
}

.hero h1 {
  font-size: clamp(36px, 5.8vw, 66px);
  margin: 12px 0;
}

.process {
  display: flex;
  gap: 24px;
  flex-wrap: wrap;
  padding: 14px 0;
  border-bottom: 1px solid var(--line);
  list-style: none;
  font-size: 14px;
  font-weight: 600;
  color: var(--muted);
}

.process b {
  display: inline-grid;
  place-content: center;
  margin-right: 6px;
  width: 23px;
  height: 23px;
  border-radius: 100%;
  background: #d9e7ee;
  color: #234a5a;
}

.process li.is-active {
  color: var(--ink);
}

.process li.is-active b {
  background: #1b4b63;
  color: #fff;
}

.process li.is-done {
  color: #1f5c48;
}

.process li.is-done b {
  background: #c2e9d9;
  color: #164f3e;
}

.private-link {
  padding: 2px 8px;
  border-radius: 6px;
  background: #fdf0e4;
  border: 1px solid #dfc1a3;
  color: #6e3b14;
}

.workcols {
  display: grid;
  grid-template-columns: 1.4fr 1fr;
  gap: 16px;
}

.dropfiles {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 11px;
}

.dropfiles label,
.brief-form label {
  min-width: 0;
  display: grid;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: #284754;
}

.dropfiles input,
.file-field input,
.brief-form input,
.brief-form select {
  min-width: 0;
  width: 100%;
  padding: 8px 10px;
  border: 1px solid #a9bdc6;
  border-radius: 6px;
  background: #f3f7f8;
  color: var(--ink);
  font: 13px/1.4 system-ui;
}

.dropfiles input[type="file"]::file-selector-button,
.file-field input[type="file"]::file-selector-button {
  border: 0;
  background: #cfdee6;
  color: #224859;
  border-radius: 5px;
  padding: 5px 8px;
  margin-right: 6px;
  font-weight: 600;
}

.brief-form textarea {
  min-height: 170px;
  width: 100%;
  padding: 9px;
  font: 12px/1.45 ui-monospace, Menlo, monospace;
  border: 1px solid #a9bdc6;
  border-radius: 7px;
  background: #f4f7f8;
  color: var(--ink);
}

.brief-form {
  display: grid;
  gap: 8px;
}

.ops-btn {
  display: inline-flex;
  font: 600 14px system-ui;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px 15px;
  border: 1px solid #2c5c71;
  border-radius: 9px;
  background: #1b4b63;
  color: #fff;
  cursor: pointer;
  text-decoration: none;
}

.hero .ops-btn {
  background: #c1e7f2;
  color: #103449;
  border: 1px solid #c1e7f2;
}

.ops-btn.secondary {
  background: #f5f8fa;
  color: #295166;
}

.hero .ops-btn.secondary {
  background: transparent;
  color: #fff;
  border: 1px solid #a5c6d7;
}

.ops-btn:hover {
  filter: brightness(0.94);
}

.ops-btn:disabled {
  opacity: 0.55;
  cursor: wait;
}

.step-actions {
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
  margin: 15px 0;
}

.file-field label {
  display: grid;
  gap: 6px;
  font-weight: 600;
}

.stream {
  font-size: 14px;
  color: var(--muted);
  margin: 8px 0;
}

.link-line {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
  align-items: center;
}

.alert {
  border-radius: 8px;
  background: #fbe2dc;
  border: 1px solid #d99b90;
  padding: 10px 13px;
  color: #6b2420;
  font-size: 14px;
}

.alert:empty {
  display: none;
}

.input-well {
  min-width: 0;
}

.overview {
  font-family: ui-monospace, Menlo, monospace;
  letter-spacing: 0;
  font-size: 12px;
  overflow-wrap: anywhere;
}

.block {
  margin: 13px 0;
}

.callout {
  border: 1px solid #9cb9c7;
  background: #edf5f8;
  padding: 15px 16px;
  border-radius: 10px;
}

.outline-text {
  font-size: 13px;
  color: #4f6374;
}

.sm-nav {
  font-size: 13px;
}

.check-panel {
  background: #f6fafb;
  border: 1px solid #a9c3cf;
  border-radius: 12px;
  padding: clamp(13px, 3vw, 22px);
  margin: 15px 0;
}

.check-panel h3 {
  margin-top: 0;
}

.check-panel p {
  margin: 0.55rem 0;
}

.check-stat {
  border-top: 1px solid var(--line);
  padding: 0.65rem 0;
  overflow-wrap: anywhere;
}

.check-stat:last-child {
  padding-bottom: 0;
}

.check-panel strong {
  display: block;
  font-size: 0.94rem;
}

.check-lines {
  margin: 0;
}

.check-lines li {
  padding: 0.32rem 0;
}

.check-lines small {
  display: block;
  color: var(--muted);
}

@media (max-width: 780px) {
  .workcols {
    grid-template-columns: 1fr;
  }

  .process {
    gap: 8px 14px;
  }

  .hero {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 480px) {
  .dropfiles {
    grid-template-columns: 1fr;
  }

  .sm-nav {
    font-size: 12px;
  }
}
"""

BODY_TEMPLATE = """
<section class="hero"><div><span class="eyebrow">Support operations · 3.1</span><h1>Review a router switch.</h1><p>Compare both policies on the same past tickets. Find the misroutes and the team that runs out of review minutes before you ask to enable traffic.</p><div class="step-actions"><button id="stress" class="ops-btn" type="button">Open staffing case</button><a class="ops-btn secondary" href="#intake">Use my exports</a></div></div><div class="hero-aside"><b>275 → 172</b><small>referrals in the bundled rehearsal, yet one shift cannot fit</small><b>Local only</b><small>No helpdesk sign-in, customer text, or production changes.</small></div></section>
<div class="link-line"><a href="reference-inputs.zip" download>Download the working input files</a><button type="button" class="ops-btn secondary" id="normal">Ordinary staffing</button><button type="button" class="ops-btn secondary" id="incomplete">Missing audit labels</button></div>
HANDOFF_PANEL
<ol class="process" aria-label="Routing workflow"><li class="is-active" data-step="1"><b>1</b> Freeze inputs</li><li data-step="2"><b>2</b> Open adjudication</li><li data-step="3"><b>3</b> Hand off a decision</li></ol>
<section class="section" id="intake"><span class="eyebrow">Step 1</span><h2>Freeze the cases and the staffing plan.</h2><p>Keep both versions on the same roster. Assign its blocks by the agreed review workload event, not ticket creation. Export only the narrow fields, no comments or requester details.</p>
<form id="routing-prepare"><div class="workcols"><div class="box input-well"><h3>Inputs from your team</h3><div class="dropfiles">
<label>Attempted tickets<input type="file" accept=".csv,.gz" id="tickets" required><small>Opaque ID, group, block, review team.</small></label>
<label>Incumbent results<input type="file" accept=".csv,.gz" id="incumbent" required><small>Explicit decisions or scores.</small></label>
<label>Candidate results<input type="file" accept=".csv,.gz" id="candidate" required><small>Missing receipts stay in the total.</small></label>
<label>Staffed minutes<input type="file" accept=".csv,.gz" id="staffing" required><small>Net time after ordinary work.</small></label>
</div>
<details><summary>Expected CSV headers &amp; shift workload adapter</summary><p class="outline-text">No ticket text, requester names, or comments. Have raw timestamps + a shift schedule? Run <code>switchproof routing adapt --time-basis workload-event --export ... --schedule ... --out roster</code>.</p><ul class="outline-text"><li><b>Attempted tickets:</b> <code>ticket_id,group_id,block,review_team</code></li><li><b>Incumbent / Candidate:</b> <code>ticket_id,model_version,decision,route</code> or <code>ticket_id,model_version,label,score</code></li><li><b>Staffed minutes:</b> <code>block,review_team,available_minutes,minutes_per_review</code></li><li><b>Audited destinations (Step 2):</b> <code>ticket_id,audited_route</code></li></ul></details></div>
<div class="box brief-form"><h3>Rules agreed before labels</h3><label>Study name<input id="study" maxlength="80"></label><div class="dropfiles"><label>Owner role<input id="owner" maxlength="60"></label><label>Reported origin<select id="origin"><option value="rehearsal">Rehearsal</option><option value="historical">Historical release review</option></select></label><label>Incumbent version<input id="inc-version" maxlength="70"></label><label>Incumbent min score<input id="inc-score" type="number" min="0" max="1" step="any"></label><label>Candidate version<input id="cand-version" maxlength="70"></label><label>Candidate min score<input id="cand-score" type="number" min="0" max="1" step="any"></label></div><label>Allowed destination queues (comma-separated)<input id="allowed-routes" placeholder="cards, cash, transfers"></label>
<details><summary>Risk caps &amp; unit cost assumptions</summary><div class="dropfiles"><label>Wrong routes / 100<input id="cap-wrong" type="number" min="0" max="100" step="any"></label><label>Extra cost / 100<input id="cap-cost" type="number" step="any"></label><label>Missing labels / 100<input id="cap-missing-label" type="number" min="0" max="100" step="any"></label><label>Unavailable results / 100<input id="cap-missing-result" type="number" min="0" max="100" step="any"></label><label>Min groups / scope<input id="min-groups" type="number" min="2" step="1"></label><label>Wrong-route cost<input id="cost-wrong" type="number" min="0.001" step="any"></label><label>Manual review cost<input id="cost-review" type="number" min="0" step="any"></label></div></details>
<details><summary>Advanced: full policy JSON</summary><p class="outline-text">Exact JSON policy committed into the freeze lock, including simultaneous confidence and cost unit.</p><label for="route-policy" class="sr">Routing policy JSON</label><textarea id="route-policy" spellcheck="false">POLICY</textarea><small id="policy-json-hint" class="outline-text" aria-live="polite"></small></details></div></div>
<div class="step-actions"><button id="check-exports" class="ops-btn secondary" type="button">Check exports</button><button id="freeze" class="ops-btn" type="submit">Freeze these inputs</button><small class="outline-text">Up to 7 MiB combined · larger studies use the CLI.</small></div></form>
<section class="check-panel" id="export-check" aria-labelledby="check-title" hidden><h3 id="check-title" tabindex="-1"></h3><p id="check-summary"></p><div id="check-details"></div></section>
<details id="resume-zone"><summary>Resume a saved decision</summary><p>Choose the same three source exports above, then supply the saved lock and your independently recorded pin. There is no need to re-upload the staff sheet when resuming.</p><div class="dropfiles"><label>Saved lock JSON<input id="resume-lock" type="file" accept=".json"></label><label>Recorded lock SHA-256<input id="resume-pin" type="text" maxlength="64" spellcheck="false"></label></div><button class="ops-btn secondary" id="resume" type="button">Verify and resume</button></details>
<p id="routing-status" class="status-banner" role="status" aria-live="polite"></p></section>
<section class="section" id="adjudication" hidden><span class="eyebrow">Step 2</span><h2 tabindex="-1" id="audit-title">Open audited destinations.</h2><p class="callout">Inputs are frozen in this tab. Keep a copy of the lock and independently record the pin in your change ticket before opening the labels. The software can't prove when someone first saw them.</p>
<p><b id="brief-count"></b><br><small class="outline-text">Freeze lock SHA-256 (for resuming or CLI replay with raw exports — do NOT use this to verify the shareable brief ZIP):</small><br><code id="route-pin" class="overview"></code></p>
<div class="link-line"><button id="copy-pin" type="button" class="ops-btn secondary">Copy pin</button><button id="download-lock" type="button" class="ops-btn secondary">Download lock</button><button id="start-over" type="button" class="ops-btn secondary">Start a new review</button></div>
<form id="routing-assess"><div class="box file-field block"><label>Audited destinations (optional)<input id="audit-file" type="file" accept=".csv,.gz" multiple></label><small>Select up to eight sheets, including previous audits when adding a handoff result. No audited truth? Continue to see the coverage gap and get a blind worksheet. Do not copy the helpdesk's current Group into this field.</small></div>
<button id="assess" class="ops-btn" type="submit">Assess the switch</button><p id="audit-status" class="stream" role="status" aria-live="polite"></p></form></section>
<section class="section" id="result-area" hidden><span class="eyebrow">Step 3</span><h2>Hand off the decision.</h2><p id="outcome" class="callout" role="status" aria-live="polite"></p><div class="link-line" id="result-links"></div><p class="outline-text">First three links are share-safe (no ticket IDs); highlighted <code>Private *</code> CSV sheets contain opaque ticket IDs for internal review teams only. Shift minutes follow the supplied blocks; this report does not verify their timestamp source.</p><div id="brief-receipt" hidden><p class="outline-text">Paste this Shareable ZIP digest into the change ticket for brief recipients (it is distinct from the Step 2 freeze lock pin).</p><button id="copy-brief-pin" class="ops-btn secondary" type="button">Copy ZIP digest</button><p class="outline-text overview">Shareable ZIP SHA-256: <code id="brief-pin"></code></p></div></section>
"""

SCRIPT_TEMPLATE = (
    CLIENT_JS
    + """
const statusEl = $('#routing-status');
const out = $('#outcome');
const links = $('#result-links');
const result = $('#result-area');
const sourceNames = ['tickets', 'incumbent', 'candidate'];
let frozen = null;
let revision = 0;
let checkedPin = null;
let decisionRevision = 0;
let inFlight = false;
let copyPinTimer = null;
const allButtons = ['#stress', '#normal', '#incomplete', '#freeze', '#assess', '#resume', '#check-exports'];
const sourceLabels = {
  policy: 'Policy',
  staffing: 'Staffed minutes',
  tickets: 'Attempted tickets',
  incumbent: 'Incumbent results',
  candidate: 'Candidate results',
};
function busy(v) {
  inFlight = v;
  for (const x of allButtons) $(x).disabled = v;
  if (frozen) for (const x of ['#freeze', '#resume', '#check-exports']) $(x).disabled = true;
}
function reportStatus(text, tone, where) {
  const target = where || statusEl;
  if (target === statusEl) setStatus(target, text, tone);
  else target.textContent = text;
}
function clearDecision() {
  decisionRevision++;
  result.hidden = true;
  out.textContent = '';
  links.replaceChildren();
  $('#brief-pin').textContent = '';
  $('#brief-receipt').hidden = true;
}
$('#audit-file').addEventListener('change', () => {
  clearDecision();
  $('#audit-status').textContent = 'Audit selection changed. Assess again for a new brief.';
});
function clearCheck() {
  checkedPin = null;
  $('#export-check').hidden = true;
  $('#check-details').replaceChildren();
}
function sourceChanged() {
  revision++;
  clearCheck();
  reportStatus('');
}
const policyBindings = [
  ['#study', ['study'], 'text'],
  ['#owner', ['owner_role'], 'text'],
  ['#origin', ['origin'], 'text'],
  ['#inc-version', ['incumbent', 'version'], 'text'],
  ['#inc-score', ['incumbent', 'min_score'], 'num'],
  ['#cand-version', ['candidate', 'version'], 'text'],
  ['#cand-score', ['candidate', 'min_score'], 'num'],
  ['#allowed-routes', ['routes'], 'list'],
  ['#cap-wrong', ['risk', 'wrong_per_100'], 'num'],
  ['#cap-cost', ['risk', 'extra_cost_per_100'], 'num'],
  ['#cap-missing-label', ['risk', 'missing_label_per_100'], 'num'],
  ['#cap-missing-result', ['risk', 'missing_result_per_100'], 'num'],
  ['#min-groups', ['risk', 'minimum_groups'], 'int'],
  ['#cost-wrong', ['cost', 'wrong_route'], 'num'],
  ['#cost-review', ['cost', 'review'], 'num'],
];
const outcomeGuidance = {
  STOP_CAPACITY: 'At least one shift exceeds available net review minutes.',
  STOP_RESULTS: 'Candidate unavailable outputs exceed cap; repair collection before auditing labels.',
  STOP_QUALITY: 'Wrong-route or extra-cost bound exceeds cap; inspect private new misroutes.',
  AUDIT: 'Evidence incomplete; hand the private blind audit sheet to an independent reviewer.',
  PILOT_REVIEW: 'Staffing and quality bounds cleared; share the brief ZIP for change-ticket review.',
};
function setWorkflowStep(activeStep) {
  for (const li of document.querySelectorAll('.process li[data-step]')) {
    const step = Number(li.dataset.step);
    li.classList.toggle('is-active', step === activeStep);
    li.classList.toggle('is-done', Boolean(frozen) && step < activeStep);
  }
}
for (const x of [...sourceNames, 'staffing']) $('#' + x).addEventListener('change', sourceChanged);
$('#route-policy').addEventListener('input', sourceChanged);
const policyHint = $('#policy-json-hint');
function sync() {
  try {
    const p = JSON.parse($('#route-policy').value);
    for (const [sel, path, kind] of policyBindings) {
      const val = path.reduce((acc, k) => (acc == null ? undefined : acc[k]), p);
      if (val !== undefined) {
        $(sel).value = kind === 'list' ? (Array.isArray(val) ? val.join(', ') : '') : val;
      }
    }
    if (policyHint) policyHint.textContent = '';
  } catch {
    if (policyHint) policyHint.textContent = 'Invalid JSON syntax — form fields paused until JSON is valid.';
  }
}
for (const [sel, path, kind] of policyBindings) {
  const applyField = () => {
    sourceChanged();
    try {
      const p = JSON.parse($('#route-policy').value);
      let cursor = p;
      for (const k of path.slice(0, -1)) cursor = cursor[k];
      const raw = $(sel).value;
      cursor[path.at(-1)] = kind === 'list'
        ? raw.split(',').map(x => x.trim()).filter(Boolean)
        : kind === 'int'
          ? (raw === '' ? null : Math.trunc(Number(raw)))
          : kind === 'num'
            ? (raw === '' ? null : Number(raw))
            : raw;
      $('#route-policy').value = JSON.stringify(p, null, 2);
      if (policyHint) policyHint.textContent = '';
    } catch {
      reportStatus('Fix the full JSON policy before editing these fields.', 'error');
    }
  };
  $(sel).addEventListener('input', applyField);
  if (sel === '#origin') $(sel).addEventListener('change', applyField);
}
$('#route-policy').addEventListener('input', sync);
sync();
async function readFiles(list, optional = []) {
  let count = 0;
  const found = {};
  for (const [key, el] of list) {
    const f = $(el).files[0];
    if (!f && !optional.includes(key)) throw Error('Choose the ' + key + ' CSV first.');
    if (f) count += f.size;
    found[key] = f;
  }
  if (count > 7340032) throw Error('Use CLI for more than 7 MiB of input.');
  const items = {};
  for (const [key, f] of Object.entries(found)) {
    items[key] = f ? pack(new Uint8Array(await f.arrayBuffer())) : '';
  }
  return items;
}
async function intakeBody() {
  const files = await readFiles([...sourceNames, 'staffing'].map(n => [n, '#' + n]));
  return { ...files, policy: $('#route-policy').value };
}
const num = n => n.toLocaleString();
function checkLine(root, tag, heading, body, hint) {
  const line = document.createElement(tag);
  const label = document.createElement('strong');
  line.className = tag === 'li' ? '' : 'check-stat';
  label.textContent = heading;
  line.append(label, body);
  if (hint) {
    const note = document.createElement('small');
    note.textContent = hint;
    line.append(note);
  }
  root.append(line);
}
function showCheck(d) {
  const panel = $('#export-check');
  const title = $('#check-title');
  const detail = $('#check-details');
  const summary = $('#check-summary');
  detail.replaceChildren();
  if (d.status === 'FIX_INPUTS') {
    title.textContent = 'Fix these exports before freezing.';
    summary.textContent = 'First issue in each source. Nothing frozen and no labels read.';
    const list = document.createElement('ul');
    list.className = 'check-lines';
    for (const [k, item] of Object.entries(d.sources)) {
      if (item.state === 'invalid') checkLine(list, 'li', sourceLabels[k], item.detail, item.action);
    }
    for (const [k, item] of Object.entries(d.sources)) {
      if (item.state === 'partial') {
        checkLine(list, 'li', sourceLabels[k], 'Waiting for ' + item.pending.map(x => sourceLabels[x]).join(' and ') + '.');
      }
    }
    detail.append(list);
  } else {
    const c = d.coverage;
    const p = c.receipt_overlap;
    const q = c.largest_candidate_gap;
    const g = c.roster_groups;
    checkedPin = d.draft_lock_sha256;
    title.textContent = 'File checks passed.';
    summary.textContent = 'Nothing frozen and no labels read. Staffing uses the supplied blocks; check their workload event before relying on the result.';
    checkLine(detail, 'div', num(c.attempted) + ' attempted tickets', num(p.both) + ' receipts on both sides · ' + num(p.incumbent_only) + ' incumbent only · ' + num(p.candidate_only) + ' candidate only · ' + num(p.neither) + ' neither');
    checkLine(detail, 'div', num(c.both_usable) + ' usable decisions on both sides', 'A receipt with an explicit error still counts as unavailable.');
    checkLine(detail, 'div', num(g.declared) + ' declared groups', num(g.with_multiple_tickets) + ' with multiple tickets · largest has ' + num(g.largest_ticket_count) + ' tickets. Check that related tickets share a group; these counts do not prove independence.');
    for (const [k, m] of Object.entries(c.arms)) {
      checkLine(detail, 'div', sourceLabels[k], num(m.auto) + ' automatic · ' + num(m.review) + ' review · ' + num(m.error) + ' explicit errors · ' + num(m.absent) + ' no receipts');
    }
    if (q) {
      checkLine(detail, 'div', 'Most candidate unavailable: ' + q.review_team + ' / ' + q.block, num(q.candidate_unavailable) + ' of ' + num(q.attempted) + ' (incumbent ' + num(q.incumbent_unavailable) + '). Inspect collection for this shift.');
    }
    if (!c.both_usable) {
      checkLine(detail, 'div', 'No comparable results', 'Request both exports on the same original roster; do not remove unmatched tickets.');
    }
  }
  panel.hidden = false;
  title.focus();
}
$('#check-exports').onclick = async () => {
  if (inFlight) return;
  const at = revision;
  busy(true);
  clearCheck();
  reportStatus('Checking exports without opening audit labels…', 'info');
  try {
    const d = await post('preflight', await intakeBody(), 'Could not process the input');
    if (at !== revision) return;
    showCheck(d);
    reportStatus('');
  } catch (e) {
    if (at === revision) reportStatus(e.message, 'error');
  } finally {
    busy(false);
  }
};
function reveal(d) {
  result.hidden = false;
  setWorkflowStep(3);
  $('#brief-pin').textContent = d.brief_pin;
  $('#brief-receipt').hidden = false;
  $('#copy-brief-pin').textContent = 'Copy ZIP digest';
  const explain = outcomeGuidance[d.decision] ? ' — ' + outcomeGuidance[d.decision] : '';
  out.textContent = d.decision.replaceAll('_', ' ') + ' · ' + d.origin + explain;
  links.replaceChildren();
  for (const [file, text, download, isPrivate] of [
    ['review.html', 'Read the decision', null, false],
    ['review.zh.html', '中文结论', null, false],
    ['shareable-brief.zip', 'Save shareable brief', 'switchproof-shareable-brief.zip', false],
    ['private-blind-audit.csv', 'Private blind audit sheet', 'private-blind-audit.csv', true],
    ['private-confirmed-errors.csv', 'Private new misroutes', 'private-confirmed-errors.csv', true],
  ]) {
    const a = document.createElement('a');
    a.href = d.prefix + file;
    a.textContent = text;
    if (isPrivate) a.className = 'private-link';
    if (download) a.download = download;
    links.append(a);
  }
  links.firstChild.focus();
}
async function example(kind) {
  if (inFlight) return;
  clearDecision();
  const at = decisionRevision;
  busy(true);
  reportStatus('Opening the captured rehearsal…', 'info');
  try {
    const d = await post('example', { scenario: kind }, 'Could not process the input');
    if (at === decisionRevision) {
      reveal(d);
      reportStatus('');
    }
  } catch (e) {
    if (at === decisionRevision) reportStatus(e.message, 'error');
  } finally {
    busy(false);
  }
}
$('#stress').onclick = () => example('constrained');
$('#normal').onclick = () => example('normal');
$('#incomplete').onclick = () => example('incomplete');
function stage2(doc) {
  clearDecision();
  $('#audit-status').textContent = '';
  frozen = doc;
  setWorkflowStep(2);
  $('#route-pin').textContent = frozen.pin;
  $('#brief-count').textContent = frozen.attempts.toLocaleString() + ' attempted tickets frozen';
  $('#adjudication').hidden = false;
  $('#audit-title').focus();
  for (const input of $('#routing-prepare').elements) input.disabled = true;
  reportStatus('');
}
$('#routing-prepare').onsubmit = async event => {
  event.preventDefault();
  if (inFlight) return;
  const at = revision;
  const preview = checkedPin;
  busy(true);
  reportStatus('Checking case IDs, versions and staffing…', 'info');
  try {
    const d = await post('freeze', await intakeBody(), 'Could not process the input');
    if (at !== revision || (preview && d.pin !== preview)) {
      clearCheck();
      throw Error('Inputs changed during the check. Review the selected files before freezing.');
    }
    stage2(d);
  } catch (e) {
    reportStatus(e.message, 'error');
  } finally {
    busy(false);
    if (frozen) $('#freeze').disabled = $('#resume').disabled = true;
  }
};
$('#resume').onclick = async () => {
  if (inFlight) return;
  const at = revision;
  busy(true);
  clearCheck();
  reportStatus('Checking the saved lock and original exports…', 'info');
  try {
    const l = $('#resume-lock').files[0];
    const expect = $('#resume-pin').value.trim();
    if (!l || l.size > 262144 || !isSha256(expect)) {
      throw Error('Choose the original lock and enter its 64-character SHA-256.');
    }
    const body = await readFiles(sourceNames.map(n => [n, '#' + n]));
    const d = await post('resume', { ...body, lock: await l.text(), expect: expect.toLowerCase() }, 'Could not process the input');
    if (at !== revision || l !== $('#resume-lock').files[0] || expect !== $('#resume-pin').value.trim()) {
      throw Error('The lock or files changed. Review your selection before resuming.');
    }
    stage2(d);
  } catch (e) {
    reportStatus(e.message, 'error');
  } finally {
    busy(false);
    if (frozen) $('#freeze').disabled = $('#resume').disabled = true;
  }
};
$('#routing-assess').onsubmit = async event => {
  event.preventDefault();
  if (inFlight || !frozen) return;
  clearDecision();
  const at = decisionRevision;
  const submission = frozen;
  const stillCurrent = () => at === decisionRevision && submission === frozen;
  const auditStatus = $('#audit-status');
  auditStatus.textContent = 'Assessing the selected audit files…';
  busy(true);
  try {
    const files = Array.from($('#audit-file').files);
    const inputSize = sourceNames.reduce((s, k) => s + ($('#' + k).files[0]?.size || 0), 0);
    if (files.length > 8 || inputSize + files.reduce((sum, f) => sum + f.size, 0) > 7340032) {
      throw Error('Select at most eight audits and use CLI for more than 7 MiB combined.');
    }
    const [audit, body] = await Promise.all([
      Promise.all(files.map(async f => pack(new Uint8Array(await f.arrayBuffer())))),
      readFiles(sourceNames.map(n => [n, '#' + n])),
    ]);
    if (!stillCurrent()) return;
    const d = await post('assess', { ...body, audit, lock: submission.lock, expect: submission.pin }, 'Could not process the input');
    if (stillCurrent()) {
      auditStatus.textContent = '';
      reveal(d);
    }
  } catch (e) {
    if (stillCurrent()) auditStatus.textContent = e.message;
  } finally {
    busy(false);
  }
};
$('#copy-pin').onclick = async () => {
  try {
    await navigator.clipboard.writeText(frozen.pin);
    $('#copy-pin').textContent = 'Copied';
    clearTimeout(copyPinTimer);
    copyPinTimer = setTimeout(() => { $('#copy-pin').textContent = 'Copy pin'; }, 2400);
  } catch {
    window.getSelection().selectAllChildren($('#route-pin'));
  }
};
$('#copy-brief-pin').onclick = async () => {
  const pin = $('#brief-pin');
  if (!pin.textContent) return;
  try {
    await navigator.clipboard.writeText(pin.textContent);
    $('#copy-brief-pin').textContent = 'ZIP digest copied';
  } catch {
    window.getSelection().selectAllChildren(pin);
  }
};
$('#download-lock').onclick = () => {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([frozen.lock], { type: 'application/json' }));
  a.download = 'routing.lock.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
};
$('#start-over').onclick = () => {
  frozen = null;
  setWorkflowStep(1);
  clearCheck();
  clearDecision();
  for (const el of $('#routing-prepare').elements) el.disabled = false;
  $('#adjudication').hidden = true;
  $('#audit-file').value = '';
  $('#audit-status').textContent = '';
  reportStatus('');
  busy(inFlight);
  $('#tickets').focus();
};
HANDOFF_SCRIPT
"""
)


def html():
    policy = asset_dir().joinpath("policy.json").read_text(encoding="utf-8")
    body = BODY_TEMPLATE.replace("HANDOFF_PANEL", routing_handoff_ui.PANEL, 1).replace(
        ">POLICY</textarea>", ">" + escape(policy) + "</textarea>", 1
    )
    script = SCRIPT_TEMPLATE.replace("HANDOFF_SCRIPT", routing_handoff_ui.SCRIPT, 1)
    return page(
        "Switchproof · Ticket routing review",
        body,
        lang="en",
        extra_css=LOOK + routing_handoff_ui.CSS + STUDIO_CSS,
        skip_href="#route-main",
        skip_label="Skip to routing workflow",
        header_right='<nav aria-label="Workspaces" class="workspace-nav sm-nav"><span aria-current="page">Ticket routing (3.1)</span><a href="../reader/" title="Read-only multi-window shadow docket verifier">Shadow docket reader (2.0)</a><a href="../" title="Single-pass selective classifier comparison">One-off comparison (1.0)</a></nav>',
        main_id="route-main",
        footer="Switchproof · No telemetry · data for this tab lives only in the local app process or your files",
        script=script,
    ).encode()


def starter():
    root = asset_dir()
    return zipped({name: root.joinpath(name).read_bytes() for name in NATIVE})
