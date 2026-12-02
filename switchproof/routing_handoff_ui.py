"""Small bilingual receiver panel inside the existing Studio, not a second workspace."""

CSS = """
.received {
  margin: 18px 0 12px;
  min-width: 0;
  color: var(--ink);
}

.received summary {
  display: list-item;
  margin-inline: 8px;
  font-weight: 600;
  cursor: pointer;
  padding: 10px 3px;
  color: #1b4b63;
}

.received[open] {
  border: 1px solid #a9c3cf;
  border-radius: 12px;
  padding: 0 clamp(12px, 3vw, 22px) 15px;
  background: #fff;
}

.received[open] summary {
  margin: 0;
}

.received form {
  margin-top: 0.65rem;
}

.received-fields {
  display: grid;
  grid-template-columns: 1fr 1.15fr;
  gap: 12px;
}

.received label {
  display: grid;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  min-width: 0;
}

.received input,
.received select {
  padding: 10px;
  border: 1px solid #a9bdc6;
  border-radius: 7px;
  background: #f5f8f9;
  font: inherit;
  color: var(--ink);
  width: 100%;
  min-width: 0;
}

.received input::file-selector-button {
  border: 0;
  background: #dbe8ed;
  color: #194e69;
  border-radius: 5px;
  padding: 5px 8px;
  margin-right: 6px;
  font: inherit;
}

.received-help {
  margin-top: 0.4rem;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.45;
}

.received .language {
  margin-inline-start: auto;
  width: auto;
  font-weight: 500;
}

.received .actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin: 12px 0;
}

.received [role="alert"]:empty,
.received [role="status"]:empty {
  display: none;
}

.received .readout {
  margin: 14px 0 0;
  padding: 13px clamp(13px, 3vw, 23px);
  background: #edf5f8;
  border-left: 3px solid #4f758b;
  border-radius: 4px 8px 8px 4px;
  overflow-wrap: anywhere;
}

.received .readout[data-proof="internal_only"] {
  background: #fcf2df;
  border-color: #8c5524;
}

.received .readout[hidden] {
  display: none;
}

.received .readout h3 {
  margin: 0.2rem 0 0.6rem;
  font-size: clamp(21px, 3vw, 28px);
  line-height: 1.2;
  letter-spacing: -0.018em;
}

.received .readout h3:lang(zh-CN) {
  letter-spacing: 0;
}

.received .readout p {
  margin: 0.45rem 0;
  font-size: 15px;
  line-height: 1.55;
}

.received .readout .proof-key {
  font-size: 13px;
  color: #2e5864;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.received .readout .tier {
  font-weight: 600;
  color: #294d60;
}

.received .readout .identity {
  font-size: 13px;
  color: #3e5969;
}

@media (max-width: 580px) {
  .received-fields {
    grid-template-columns: 1fr;
  }

  .received .language {
    margin-inline-start: 0;
  }
}
"""

PANEL = """<details id="received-brief" class="received"><summary id="received-open">Review a received brief</summary>
<form id="received-form"><div class="received-fields"><label><span id="received-label">Shareable ZIP</span><input id="received-zip" type="file" accept=".zip,application/zip" required></label>
<label><span id="received-pin-label">ZIP digest from the change ticket</span><input id="received-pin" type="text" maxlength="128" aria-describedby="received-hint" spellcheck="false" autocomplete="off" autocapitalize="off"></label></div>
<p class="received-help" id="received-hint">Use the ZIP’s separately recorded SHA-256, not the freeze lock printed inside the report. The original ticket files are not needed.</p>
<div class="actions"><button class="ops-btn" type="submit" id="received-check">Check brief</button><button class="ops-btn secondary" type="button" id="received-clear">Clear</button><select class="language" id="received-lang" aria-label="Readout language"><option value="en" lang="en">English</option><option value="zh-CN" lang="zh-CN">简体中文</option></select></div></form>
<p class="status-banner" id="received-status" role="status" aria-live="polite"></p>
<p class="alert" id="received-error" role="alert" tabindex="-1"></p>
<div class="readout" id="received-report" hidden role="region" aria-labelledby="received-title"><p class="proof-key" id="received-verified"></p><p class="tier" id="received-scope"></p><p class="identity" id="received-name"></p><h3 tabindex="-1" id="received-title"></h3><p id="received-next"></p><p id="received-metrics" class="identity"></p><p id="received-timing" class="identity"></p><p id="received-proof" class="identity"></p></div></details>"""

SCRIPT = """
(() => {
  const field = id => document.getElementById('received-' + id);
  const form = field('form');
  const panel = field('brief');
  const report = field('report');
  const statusBox = field('status');
  const errorBox = field('error');
  const lang = field('lang');
  const paper = ['verified', 'scope', 'name', 'title', 'next', 'metrics', 'timing', 'proof'];
  let revision = 0;
  let doc = null;
  const str = (en, zh) => (lang.value === 'zh-CN' ? zh : en);
  const fmt = x => x.toLocaleString(lang.value);
  const set = (id, txt) => { field(id).textContent = txt; };
  function clearResult() {
    revision++;
    doc = null;
    report.hidden = true;
    for (const k of paper) set(k, '');
    setStatus(statusBox, '');
    errorBox.textContent = '';
  }
  function language() {
    panel.lang = lang.value;
    set('open', str('Review a received brief', '核验收到的简报'));
    set('label', str('Shareable ZIP', '可分享的 ZIP 简报'));
    set('pin-label', str('ZIP digest from the change ticket', '变更单里的 ZIP 摘要'));
    set(
      'hint',
      str(
        'Use the ZIP’s separately recorded SHA-256, not the freeze lock printed inside the report. The original ticket files are not needed.',
        '请使用另行记录的 ZIP SHA-256，不是报告里打印的冻结摘要。不需要原始工单。',
      ),
    );
    set('check', str('Check brief', '核验简报'));
    set('clear', str('Clear', '清除'));
    lang.setAttribute('aria-label', str('Readout language', '阅读语言'));
  }
  function show(focus) {
    if (!doc) return;
    const u = lang.value;
    const matched = doc.verification === 'digest_matches';
    report.dataset.proof = doc.verification;
    set('verified', matched ? str('ZIP digest matches', 'ZIP 摘要已匹配') : str('Internal checks only', '仅包内校验'));
    set('scope', matched ? doc.scope[u] : '');
    set('name', matched ? str('Owner: ', '负责角色：') + doc.owner + ' · ' + doc.study : '');
    set('title', matched ? doc.finding[u].title : str('Get the recorded ZIP digest', '请取得单独记录的 ZIP 摘要'));
    set('next', matched ? doc.finding[u].next : doc.notice[u]);
    if (matched) {
      const c = doc.coverage;
      set(
        'metrics',
        doc.incumbent + ' → ' + doc.candidate + ' · ' + str(
          fmt(c.audited) + ' audited / ' + fmt(c.attempts) + ' attempts; ' + fmt(c.unknown) + ' unknown.',
          fmt(c.attempts) + ' 张工单中 ' + fmt(c.audited) + ' 张已审定，' + fmt(c.unknown) + ' 张未知。',
        ),
      );
    }
    set('timing', matched ? doc.timing_notice[u] : '');
    set('proof', matched ? doc.notice[u] : '');
    report.hidden = false;
    if (focus) field('title').focus();
  }
  for (const k of ['zip', 'pin']) {
    field(k).addEventListener('input', clearResult);
    field(k).addEventListener('change', clearResult);
  }
  lang.value = navigator.language.toLowerCase().startsWith('zh') ? 'zh-CN' : 'en';
  language();
  lang.addEventListener('change', () => {
    language();
    if (doc) show(false);
    else errorBox.textContent = '';
  });
  field('clear').onclick = () => {
    field('zip').value = '';
    field('pin').value = '';
    clearResult();
    field('zip').focus();
  };
  form.onsubmit = async event => {
    event.preventDefault();
    clearResult();
    const version = revision;
    const file = field('zip').files[0];
    const expect = field('pin').value;
    field('check').disabled = true;
    setStatus(statusBox, str('Checking brief…', '正在核验简报…'), 'info');
    try {
      if (!file || file.size > 7340032) {
        throw Error(str('Choose a shareable ZIP up to 7 MiB.', '请选择不超过 7 MiB 的可分享 ZIP。'));
      }
      const d = await post('inspect-brief', {
        bundle: pack(new Uint8Array(await file.arrayBuffer())),
        expect,
      });
      if (version !== revision) return;
      setStatus(statusBox, '');
      doc = d;
      show(true);
    } catch (e) {
      if (version !== revision) return;
      setStatus(statusBox, '');
      errorBox.textContent = lang.value === 'zh-CN'
        ? (e.message.includes('does not match')
            ? 'ZIP 摘要不匹配。请用变更单里的 ZIP 摘要，而不是冻结摘要。'
            : '未能核验这份简报。请选择发起方提供的共享 ZIP，并核对单独记录的摘要。')
        : e.message;
      errorBox.focus();
    } finally {
      field('check').disabled = false;
    }
  };
})();
"""
