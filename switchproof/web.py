"""Shared stylesheet, document shell, and inline client helpers for offline views."""

from __future__ import annotations

import json
from html import escape as esc

CSS = """
:root {
  color-scheme: light;
  --ink: #102d2d;
  --muted: #4b6360;
  --paper: #f6f5eb;
  --surface: #fffef7;
  --surface-alt: #f4f6ee;
  --line: #c7cec1;
  --aqua: #a8ead9;
  --accent: #15544c;
  --accent-strong: #18483e;
  --focus: #b66428;
  --och: #f6cc81;
  --red: #f9aa9b;
}

*,
*::before,
*::after {
  box-sizing: border-box;
}

body {
  margin: 0;
  background: var(--paper);
  color: var(--ink);
  font: 16px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
  -webkit-font-smoothing: antialiased;
}

main,
header,
footer {
  max-width: 1160px;
  margin: auto;
  padding: 0 40px;
}

header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 24px;
  padding-bottom: 22px;
  border-bottom: 1px solid var(--line);
}

a {
  color: var(--accent);
  text-underline-offset: 3px;
}

a:hover {
  text-decoration-thickness: 2px;
}

a:focus-visible,
button:focus-visible,
summary:focus-visible,
input:focus-visible,
select:focus-visible,
textarea:focus-visible,
[tabindex]:focus-visible {
  outline: 3px solid var(--focus);
  outline-offset: 3px;
}

.wordmark {
  display: inline-flex;
  align-items: center;
  font-size: 20px;
  letter-spacing: -0.04em;
  font-weight: 700;
}

.mark {
  display: inline-grid;
  place-items: center;
  height: 30px;
  width: 30px;
  border-radius: 8px;
  background: var(--ink);
  color: var(--aqua);
  font-size: 20px;
  margin-right: 9px;
}

.meta,
.eyebrow,
.tag {
  font: 600 11px/1.4 ui-monospace, Menlo, monospace;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.meta,
.muted {
  color: var(--muted);
}

.hero {
  border-radius: 22px;
  background: #133836;
  color: #eff6e9;
  margin: 26px 0 22px;
  padding: clamp(24px, 5vw, 58px);
  display: grid;
  grid-template-columns: 1.6fr 1fr;
  gap: 24px;
}

.hero h1 {
  margin: 16px 0 12px;
  font-size: clamp(36px, 5.8vw, 72px);
  letter-spacing: -0.04em;
  line-height: 1.04;
  font-weight: 600;
}

.hero h1:lang(zh-CN) {
  letter-spacing: -0.02em;
  line-height: 1.15;
}

.hero p {
  color: #d4e6db;
  max-width: 570px;
  font-size: 17px;
  margin: 0 0 16px;
}

.pill {
  display: inline-flex;
  border-radius: 999px;
  align-items: center;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.03em;
}

.MORE_EVIDENCE,
.uncertain,
.thin {
  background: #fae3b7;
  color: #59390b;
}

.HOLD,
.fail {
  background: #ffddd6;
  color: #7b302c;
}

.CANARY,
.pass {
  background: #c2e9d9;
  color: #164f3e;
}

.hero-aside {
  padding-left: 26px;
  border-left: 1px solid #4b6861;
  align-self: end;
}

.hero-aside b {
  display: block;
  font-size: clamp(28px, 3.8vw, 44px);
  line-height: 1.08;
  color: var(--aqua);
  font-weight: 600;
  letter-spacing: -0.03em;
}

.hero-aside small {
  display: block;
  color: #d4e6db;
  font-size: 14px;
  margin: 4px 0 14px;
}

.hero-aside small:last-child {
  margin-bottom: 0;
}

.nav {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 22px;
  margin: 10px 0 30px;
  font-size: 14px;
}

.section {
  margin: 34px 0 42px;
}

.section h2 {
  margin: 6px 0 10px;
  line-height: 1.15;
  font-size: clamp(24px, 3vw, 36px);
  font-weight: 600;
  letter-spacing: -0.035em;
}

.section p {
  max-width: 790px;
}

.cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.card,
.box {
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: var(--surface);
  min-width: 0;
}

.card h3,
.box h3 {
  font-size: 16px;
  font-weight: 600;
  margin: 6px 0 8px;
}

.box h3 {
  margin-top: 0;
}

.box p:last-child {
  margin-bottom: 0;
}

.value {
  font-size: 30px;
  line-height: 1.15;
  font-weight: 600;
  letter-spacing: -0.025em;
  font-variant-numeric: tabular-nums;
}

.value i {
  font-size: 15px;
  color: var(--muted);
  font-style: normal;
}

.track {
  height: 6px;
  border-radius: 7px;
  background: #dce5da;
  margin: 10px 0 4px;
  overflow: hidden;
}

.track span {
  display: block;
  height: 100%;
  background: #2c7e68;
  border-radius: 7px;
}

.small,
small {
  font-size: 13px;
}

.columns {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 16px;
}

table {
  border-collapse: collapse;
  width: 100%;
  font-size: 14px;
}

td,
th {
  padding: 10px 8px;
  border-bottom: 1px solid var(--line);
  text-align: left;
  vertical-align: top;
}

th {
  color: #405952;
  font-size: 12px;
  font-weight: 600;
}

td.num,
th.num {
  text-align: right;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.scroll {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.rowscope {
  font-weight: 600;
}

.divider td {
  border-top: 2px solid #9aafa4;
}

.gate-blocked {
  background: #fdf2e9;
}

.status {
  display: inline-flex;
  border-radius: 5px;
  padding: 2px 8px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}

.notice {
  padding: 13px 18px;
  border-left: 3px solid #92743b;
  background: #edeada;
  border-radius: 0 8px 8px 0;
}

.status-banner {
  padding: 10px 14px;
  border-radius: 9px;
  font-size: 14px;
  background: #edf2ea;
  color: var(--ink);
  border: 1px solid var(--line);
}

.status-banner:empty {
  display: none;
}

.status-banner[data-tone="info"] {
  background: #e6f0f2;
  border-color: #a9c3cf;
  color: #163a49;
}

.status-banner[data-tone="ok"] {
  background: #e1f1e8;
  border-color: #9ec4b1;
  color: #154534;
}

.status-banner[data-tone="warn"] {
  background: #f5e6c8;
  border-color: #d6ba84;
  color: #4b310a;
}

.status-banner[data-tone="error"] {
  background: #fbe2dc;
  border-color: #d99b90;
  color: #6b2420;
}

.inline {
  display: flex;
  align-items: center;
  gap: 13px;
  flex-wrap: wrap;
}

.inline label {
  font-weight: 600;
}

.inline input {
  min-width: 90px;
  min-height: 36px;
  background: var(--surface);
  border: 1px solid #a5b7a9;
  padding: 7px 9px;
  border-radius: 6px;
  font: inherit;
  color: var(--ink);
}

.inline input[type="number"] {
  width: 112px;
}

.sim {
  font-size: 22px;
  font-weight: 600;
  color: #175e4d;
  margin: 0.7rem 0;
}

details {
  padding: 12px 15px;
  margin: 12px 0;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--surface);
}

details[open] {
  background: #fafbf3;
}

summary {
  font-weight: 600;
  cursor: pointer;
}

footer {
  padding-bottom: 30px;
  padding-top: 18px;
  border-top: 1px solid var(--line);
  font-size: 12px;
  color: var(--muted);
}

.eyebrow {
  color: #51706a;
}

.hero .eyebrow {
  color: var(--aqua);
}

code {
  font: 12px ui-monospace, Menlo, monospace;
  overflow-wrap: anywhere;
}

h3 {
  letter-spacing: -0.02em;
}

b {
  font-weight: 600;
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}

.skip:focus {
  position: fixed;
  top: 8px;
  left: 8px;
  z-index: 10;
  width: auto;
  height: auto;
  margin: 0;
  padding: 9px 14px;
  overflow: visible;
  clip: auto;
  white-space: normal;
  background: var(--surface);
  color: var(--ink);
  border: 2px solid var(--focus);
  border-radius: 8px;
  font-weight: 600;
  text-decoration: none;
  box-shadow: 0 4px 14px rgba(16, 45, 45, 0.16);
}

.workspace-nav {
  display: flex;
  gap: 14px;
  align-items: center;
  flex-wrap: wrap;
  font-size: 13px;
}

.workspace-nav [aria-current="page"] {
  font-weight: 700;
  color: var(--ink);
  background: var(--surface-alt);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 3px 10px;
  text-decoration: none;
}

@media (max-width: 760px) {
  main,
  header,
  footer {
    padding-left: 16px;
    padding-right: 16px;
  }

  .hero {
    grid-template-columns: 1fr;
    gap: 14px;
    border-radius: 16px;
    padding: 22px;
  }

  .hero-aside {
    border-left: 0;
    border-top: 1px solid #4b6861;
    padding: 14px 0 0;
  }

  .hero h1 {
    font-size: clamp(30px, 8.5vw, 44px);
  }

  .cards,
  .columns {
    grid-template-columns: 1fr;
  }

  .card {
    padding: 15px 16px;
  }

  .box {
    padding: 15px;
  }

  .status {
    font-size: 11px;
  }

  .section {
    margin: 26px 0;
  }

  .nav {
    gap: 8px 16px;
  }

  .scroll {
    max-width: 100%;
  }

  th,
  td {
    padding: 7px 6px;
  }

  .meta {
    font-size: 11px;
  }

  button,
  .button,
  .ops-btn {
    min-height: 44px;
  }
}

@media print {
  body {
    background: #fff;
    font-size: 11px;
  }

  header,
  .nav,
  .whatif,
  .actions,
  .step-actions,
  .reader-actions,
  .link-line,
  form,
  footer {
    display: none;
  }

  .hero {
    color: var(--ink);
    background: #fff;
    padding: 12px;
    border: 1px solid var(--line);
  }

  .hero h1 {
    font-size: 34px;
  }

  .hero p,
  .hero .eyebrow,
  .hero-aside b,
  .hero-aside small {
    color: var(--ink);
  }

  .scroll {
    overflow: visible;
  }

  .card,
  .box,
  .timeline li,
  details,
  tr {
    break-inside: avoid;
  }

  .section {
    margin: 14px 0;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation-duration: 1ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 1ms !important;
    scroll-behavior: auto !important;
  }
}
"""

CLIENT_JS = """
const $ = s => document.querySelector(s);
function toBase64(bytes) {
  let str = '';
  for (let i = 0; i < bytes.length; i += 8192) {
    str += String.fromCharCode(...bytes.subarray(i, i + 8192));
  }
  return btoa(str);
}
const pack = toBase64;
async function postJson(path, payload, fallbackError) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Switchproof-Session': 'local' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw Error(data.error || fallbackError || 'Request failed.');
  return data;
}
const post = postJson;
function isSha256(value) {
  return /^[0-9a-f]{64}$/i.test(value);
}
function setStatus(el, text, tone) {
  if (!el) return;
  el.textContent = text || '';
  if (text && tone) el.dataset.tone = tone;
  else delete el.dataset.tone;
}
"""


def fmt(x):
    return "—" if x is None else f"{x:,.2f}"


def fmt_range(a, b, sep=" → "):
    return fmt(a) if a == b else f"{fmt(a)}{sep}{fmt(b)}"


def encode_json(obj):
    return json.dumps(obj, ensure_ascii=True).replace("<", "\\u003c")


def page(
    title,
    body,
    *,
    lang="en",
    extra_css="",
    skip_href="#main",
    skip_label="Skip to content",
    header_right="",
    main_id="main",
    footer="",
    script="",
):
    script_tag = f"<script>{script}</script>" if script else ""
    return (
        f'<!doctype html><html lang="{esc(lang)}"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<meta name="color-scheme" content="light">'
        f"<title>{title}</title>"
        f"<style>{CSS}{extra_css}</style></head><body>"
        f'<a class="sr skip" href="{esc(skip_href)}">{esc(skip_label)}</a>'
        f'<header><span class="wordmark"><span class="mark" aria-hidden="true">⇄</span>Switchproof</span>{header_right}</header>'
        f'<main id="{esc(main_id)}" tabindex="-1">{body}</main>'
        f"<footer>{footer}</footer>"
        f"{script_tag}</body></html>"
    )
