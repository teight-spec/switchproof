"""The browser reader opens verified receipt ZIPs and never takes rollout actions."""

from __future__ import annotations
import base64
from .contracts import Invalid
from .docket_io import archive_summary, fixture
from .docket_view import packet, render
from .report import CSS

FILE_LIMIT = 8 * 1024 * 1024
READER = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Switchproof · Release dockets</title><style>CSS_HERE
header a{font-size:13px}.hero h1{font-size:clamp(37px,6vw,68px)}.hero .eyebrow{color:#a8ead9}.reader-actions{display:flex;gap:10px;flex-wrap:wrap}.button{display:inline-flex;border:1px solid #225545;border-radius:9px;color:white;background:#1f5748;padding:10px 13px;font:650 14px system-ui;cursor:pointer;text-decoration:none}.button.secondary{color:#134537;background:#e0efe3}.button:hover{filter:brightness(.95)}.button:focus-visible,input:focus-visible{outline:3px solid #aa6b37;outline-offset:3px}.button[disabled]{opacity:.55;cursor:wait}.paper{display:grid;gap:12px}.paper label{display:grid;color:#2f584b;font-weight:630;font-size:13px;gap:5px}.paper input{color:#173c31;width:100%;font:14px/1.3 system-ui;min-width:0;padding:9px;border:1px solid #a5bdab;border-radius:6px;background:#fafbf5}.paper input[type=file]{padding:12px;background:#eef2e8}.paper input::file-selector-button{padding:6px 9px;background:#d4e4d4;border:1px solid #9eb5a0;border-radius:5px;color:#173c31;font-weight:650;margin-right:6px}.paper input::placeholder{color:#607d72}.paper .box{min-width:0}.reaction{margin:13px 0}.reaction a{margin-right:13px}p[role=status]:empty{display:none}.warnbox{padding:.8rem 1rem;background:#f2e5cb;border-radius:9px;font-size:14px}.button.alt{color:white;background:#1b473d;border-color:#91c2ab}.cards .card a{margin-top:12px}.sec-title{margin:18px 0}@media(max-width:760px){.reader-actions .button{font-size:13px}.paper input[type=file]{padding:9px}header{gap:7px}}
</style><body><a class="sr skip" href="#main">Skip to the release reader</a><header><span class="wordmark"><span class="mark" aria-hidden="true">⇄</span>Switchproof</span><div><a href="../">One-off comparison</a> &ensp; <span class="meta">2.0</span></div></header><main id="main" tabindex="-1">
<section class="hero"><div><span class="eyebrow">From evidence to a release decision</span><h1>Review the release.</h1><p>Follow every preplanned window, including failed requests and labels that arrived too late. Review the evidence your team recorded, without running the target application.</p><div class="reader-actions"><button id="open-adverse" class="button secondary" type="button">Open the adverse replay</button><button id="open-clean" class="button alt" type="button">Open the clean replay</button></div></div><div class="hero-aside"><b>2 windows</b><small>Optical digit prediction, actual comparator models</small><b>Offline</b><small>Review only; no rollout is performed.</small></div></section>
<section class="section" id="inspect"><span class="eyebrow">Your evidence</span><h2>Review a recorded docket.</h2><p>Open the ZIP produced by <code>docket archive</code>. Get the two digests from the shared release record, not from the ZIP. The reader verifies that exact history before rendering it; arithmetic replay is available in the CLI.</p>
<form id="reader" class="box paper">
<label>Docket ZIP <input type="file" id="docket-file" accept=".zip" aria-describedby="archive-hint"></label><small id="archive-hint">Up to 8 MiB compressed. For large studies, use <code>docket report</code>.</small>
<div class="columns"><label>Plan anchor <input id="anchor" spellcheck="false" autocomplete="off" maxlength="64" placeholder="64-character SHA-256"></label><label>Expected latest receipt <input id="head" spellcheck="false" autocomplete="off" maxlength="64" placeholder="64-character SHA-256"></label></div>
<div><button id="open-docket" class="button" type="submit">Verify and open</button></div></form>
<p id="result-status" role="status" aria-live="polite" class="warnbox"></p><p id="result-links" class="reaction"></p></section>
<details><summary>About the two replays</summary><p>Both use actual supervised predictions from the UCI Optical Recognition of Handwritten Digits corpus. Timing and timeout/missingness conditions are intentionally simulated. The adverse second window shows how an apparently healthy rollout can hide incomplete outcomes. These are not independent datasets or production latency measurements.</p></details></main>
<footer>Private release reader · no cloud upload · stop the app with Ctrl+C</footer><script>
const $=s=>document.querySelector(s);
const result=$('#result-links'),statusEl=$('#result-status');
const controls=['#open-adverse','#open-clean','#open-docket'];
function hex(x){return /^[a-f0-9]{64}$/.test(x)}
function b64(data){let s='';for(let i=0;i<data.length;i+=8192)s+=String.fromCharCode(...data.subarray(i,i+8192));return btoa(s)}
async function run(example){
  result.replaceChildren();statusEl.textContent='Verifying the recorded evidence…';for(const s of controls)$(s).disabled=true;
  try{
    let payload={example};
    if(!example){
      const file=$('#docket-file').files[0];const anchor=$('#anchor').value.trim(),head=$('#head').value.trim();
      if(!file)throw Error('Choose a docket ZIP first.');
      if(!hex(anchor)||!hex(head))throw Error('Enter both independently recorded SHA-256 digests.');
      if(file.size>8388608)throw Error('Use the CLI report for this docket: the reader accepts ZIPs up to 8 MiB.');
      payload={anchor,head,archive:b64(new Uint8Array(await file.arrayBuffer()))};
    }
    const res=await fetch('evaluate',{method:'POST',headers:{'X-Switchproof-Session':'local','Content-Type':'application/json'},body:JSON.stringify(payload)});
    const data=await res.json();
    if(!res.ok)throw Error(data.error||'Could not verify the docket.');
    statusEl.textContent=data.verdict.replaceAll('_',' ')+' · '+(example?'replayed from the reference exports':'matched recorded history');
    for(const [url,name,download] of [[data.prefix+'review-en','Read decision'],[data.prefix+'review-zh','中文结论'],[data.prefix+'review.zip','Save all review files','switchproof-docket-review.zip']]){
      const a=document.createElement('a');a.href=url;a.textContent=name;if(download)a.download=download;result.append(a)
    }
    result.firstChild.focus();
  }catch(err){statusEl.textContent=err.message}
  finally{for(const s of controls)$(s).disabled=false}
}
$('#open-adverse').onclick=()=>run('adverse');
$('#open-clean').onclick=()=>run('clean');
$('#reader').onsubmit=e=>{e.preventDefault();run(null)};
</script></body></html>"""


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
    return READER.replace("CSS_HERE", CSS).encode()


def view_html(doc, chinese=False):
    return render(doc, chinese, standalone=False).encode()
