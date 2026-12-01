# A routing decision that survives the handoff

**Current decision:** keep Switchproof as a narrow tool for a recurring change
review split between an ML owner, an independent auditor and Support Ops. It
is not another helpdesk, scoring library, staffing forecast or approval service.
The requirement is that a recipient who never sees tickets can tell **what to
do, what was checked, and what proof is still missing** in the same flow. This
is a product hypothesis, not validated customer demand.

## Evidence from the published v3.1 workflow

Read the normal, constrained, and incomplete local public rehearsals as
three distinct jobs. An internal reviewer took only the actual packaged ZIP
through the receiving steps; no production data, recruit or adoption claim.

| Role and decision | v3.1 can do | Remaining handoff cost |
| --- | --- | --- |
| ML owner requests a review | Check exports before freezing; same roster and shift definitions; exact policy and inputs pinned. | Collecting two projections on the independently captured attempts, and agreeing fallback budgets, still costs real work. Native vendor fields or copied sample numbers do not meet that prerequisite. |
| Auditor decides which queue was correct | Producer gets a private blind worksheet, with unresolved rows retained when sheets merge. | Same export owner cannot create independent truth by reusing the helpdesk Group. A brief recipient does not have, and should not request, ticket IDs or the private worklists. |
| Support Ops receives a change ticket | Unzip and open `review.html` or `review.zh.html`; constrained says Peak/specialists needs 68 vs 60 net minutes and at least 8 more. | The printed 64-character SHA is the **frozen-input lock**. The receiving CLI wants a **different full ZIP digest**; the latter is small text on the producing screen, not an obvious separate handoff. Open the v2 “Shadow docket” by mistake and it expects a different format. |
| Review owner needs verification | `routing check-brief FILE --expect` compares full ZIP; existing route report and CLI `routing verify` allow exact replay if the original owner has all inputs. | On exact shipped v3.1, no pin yields exit 0 for internal checks only, and pasting the printed lock SHA into `--expect` fails. A recipient asked to judge proof and action must use two tools/surfaces: unzip and open the language report, and separately run a command using the right external digest. |

Example counterfactual staffing and model evidence is already legible in the
report. Do not redesign the producer or add another dashboard just to change
its appearance. Preserve that detailed evidence and every v1–v3.1 artifact.

## Worth disrupting the team's current process?

- A competent [Power Query](https://learn.microsoft.com/en-us/power-query/merge-queries-overview)
  or [SQL](https://duckdb.org/docs/current/sql/query_syntax/from) workflow can
  use an independent roster, left join both results and label scopes, verify
  uniqueness and generate a short ticket. The checked v3.1 comparator already
  matches core arithmetic. If independent recipients can replay and explain
  that ticket without data access or analyst escalation, do not switch.
- [Zendesk triage](https://support.zendesk.com/hc/en-us/articles/4685355428250-Viewing-intelligent-triage-classifications-in-tickets)
  shows native predictions and confidence; [omnichannel routing](https://support.zendesk.com/hc/en-us/articles/4409149119514-About-omnichannel-routing)
  acts on availability and capacity. Use those if the job is live queue
  operation, not assessing a proposed replacement from two static exports.
- [MLflow Registry](https://mlflow.org/docs/latest/ml/model-registry/workflow/)
  supports named model versions, tags and deployment aliases. Combined with
  a staffed decision gate and existing ticket approval this can be enough.
  Monitoring actual traffic remains [a distinct, time-limited canary](https://sre.google/workbook/canarying-releases/),
  not an outcome that a sealed offline worksheet can authorize.
- Strong signed provenance tools such as [GitHub attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
  make a stronger claim than this tool (subject to their trust root). Matching
  an operator-supplied digest is not a signature, independent attestation,
  an exact replay or approval. Using a digest from the ZIP or the same untrusted
  source cannot establish who sent it.

## One change: a recipient review, not a governance platform

Add a compact **Review a received brief** disclosure in existing Studio and
`routing inspect-brief`. Supply only the existing shareable ZIP plus its
complete ZIP SHA-256 recorded independently in the real change ticket. No
labels, roster or model inputs. Producer may explicitly copy the ZIP digest
from the result or read it from CLI. Always distinguish ZIP SHA from the
separate freeze lock. No auto posting, policy changes, notifications, sharing
service or model calls.

- **Missing independent digest:** verify file set and internal checksums but
  do not surface an actionable verdict or promote the ZIP's own checksum to a
  trust source. Ask for the recorded digest. CLI explicitly distinguishes
  this from successful anchored inspection; old `check-brief` stays unchanged.
- **Mismatch, wrong shape or wrong package:** clear the result, name the
  next thing to check (full ZIP digest rather than freeze lock). No stale “go”.
- **Matching external digest:** show who owns the decision, the recorded
  finding, the next action and audit coverage, in that order. Label it
  a reported finding, distinguish recorded historical vs rehearsal, and never
  equate a fit to “approved.” On missing labels the recipient asks the producer
  to assign a private blind worksheet, not open one from this ZIP. Internal
  replay needs source files and is not done by this screen.

**Layout and language.** Prefer one plain headline, a proof status plus a
single action before statistics, not a metrics grid. Support English and
简体中文 for the compact receipt; descriptive form labels, text error names,
explicit focus after checking, readable wrap at 320 CSS pixels, keyboard
controls and visible focus. [WCAG reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow),
[visible focus](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible)
and [GOV.UK error message guidance](https://design-system.service.gov.uk/components/error-message/)
shape those concrete checks; no conformance or accessibility testing beyond
what we actually exercise.

**Architecture.** Keep the existing allowlisted ZIP/byte bounds; parse bounded
schema-3 structured summary and only display checked fields using text nodes.
Cross-check aggregate counts, shift arithmetic and gate status against its
reported support, copied policy and rounded interval. This check uses only
reported values; it does not retrieve or recompute their source.
Never execute or extract received HTML; never accept an internal/private
workspace in the recipient path. Read the receiver ZIP in request memory,
keep nothing in producer packet cache, no temp output, no persistent history,
no outbound requests. Clear or change inputs to hide the old result. Existing
producer paths still temporarily use local files and keep up to three prior
results in memory; Start over or a recipient clear does not scrub previously
downloaded files or OS/browser caches. Desk names, model versions and aggregate
counts can still be confidential. This is not anonymization or approval.

## Candidate acceptance, committed before implementation

Use the public v3.1 app and the same anonymous-downloaded v3.1-compatible ZIP
for baseline and new flow. Keep prior fixture hashes. Verify file count,
match for actual ZIP pin, no hash/approval claim without a pin, refusal for
lock SHA and for manifest/ZIP changes, different semantics for STOP/AUDIT
and passing rehearsal, no original inputs in recipient run, no state/cache
persistence on reload, and no external requests. Count required reading/verify
surfaces after the ZIP and independent digest are already in hand. Published
baseline is report/extraction plus CLI; candidate must do both in one existing
local screen, with actual keyboard, one-column at 320px, en/zh and producer
pin copy. That is **analyst steps**, not measured time or demand. Actual team
trial would compare the same two standard change tickets against their existing
SQL or evaluation handoff: correctness, proof recognition, independent owner
can find the same next action, time including export preparation. If not
better, keep the much narrower release-check utility and stop expanding.

## Comparison result and limits

With the SHA-pinned published v3.1.0 zipapp and the same exact shareable ZIP,
we checked the Chinese report in real Chrome at 320px and independently ran
`routing check-brief`. Both were usable for their respective purpose; the
report didn't check the package and the command didn't describe the blocked
shift. The new panel does both in **one workflow with the same attachment**, no
unzip or additional shell command after Studio opens. It still needs a copy
of the existing independent digest. It does not make the export, audit or
hosting prerequisites disappear.

Keyboard-only location, three distinct verification states (wrong lock does
not show any previous finding), Chinese reflow, on-device origin, transient
receiver state, and correct producer clipboard payload were tested. The
new reader gives the same constrained result (68 vs 60 minutes, +8) and
instead explicitly refuses a real pilot from a passing rehearsal. The
incomplete packet tells a recipient to ask the producer for independent
adjudication, not to find a nonexistent worksheet in the shareable ZIP.
There is no sign-off function. Producer and cold recipient remain different
roles even if one person operates the rehearsal.

Reproduce the comparison from the candidate checkout, with Node 22+ and an
installed Chrome. No user browser profile is reused:

```sh
COMPARE_SWITCHPROOF_V31=/path/to/published/switchproof.pyz \
  node scripts/studio_smoke.mjs /path/to/temp/screens
```

The matched CLI and browser replay confirms behavior, not labour savings.
Someone receiving a trusted plain internal ticket that already names the
blocker and tracks its source may not need either local screen. Actual
falsification would still require agreed anonymized handoffs from separate
teams and recurring use. Do not expand to customer integrations or replace
native Ops tooling without such evidence.
