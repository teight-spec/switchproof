# Decision record 003 · A staffed ticket-routing release review

## Exactly who and when

**Buyer hypothesis, not customer research:** The support operations lead and ML owner
of a team with an existing ticket router (rules or a classifier) and a separately
exportable replacement. A change ticket is waiting on a go/no-go answer. The team
has resolved tickets but only some independently audited routes, an explicit
manual-review handoff and staffed capacity by desk and named time block.

**Their decision:** “Can we trial this exact routing policy without sending too
many old tickets to the wrong place or piling more into an already full human
queue?” 2.0 can compare preplanned windows and cap review percentages, but does
not tell this buyer *which desk and shift* runs out of net staffed minutes, who
should adjudicate the next ticket, or how to get usable inputs from current exports.

**Position:** **Before swapping a ticket router, replay the same past tickets
through both policies. See the misroutes and which team would run out of review
time, then decide whether to trial it.** No enterprise partnership, adoption,
measured cost savings, interviews or demand is claimed.

## Why not the alternatives?

| Existing path | When that is better | The gap worth testing |
|---|---|---|
| Zendesk native intelligent triage and omnichannel routing | Single-vendor team just needs classifications or live assignments; don't displace an integrated workflow | [Intelligent triage](https://support.zendesk.com/hc/en-us/articles/4685355428250-Viewing-intelligent-triage-classifications-in-tickets) already shows topic/language/sentiment and editable labels; [omnichannel routing](https://support.zendesk.com/hc/en-us/articles/4409149119514-About-omnichannel-routing) uses availability, capacity and skills. The narrow gap is comparing *two independently exportable policies*, before turning either on, with a separate audited reference and shareable staffing sign-off. |
| Spreadsheet / SQL / general classifier diagnostics | Once-off fully labelled comparison and a team with an existing governed analysis notebook | Keep a shared table if they already capture failed or absent results, protect the attempted denominator and set actual staffing constraints. Otherwise provide a bounded, reusable workflow, conservative missing-truth ranges, pinned inputs and an actionable audit worksheet in one packet. Validate this cost in a pilot, not a headline. |
| Live shadow rollback service | Infrastructure owner needs actual service timing, mirrors or rollback | [SageMaker Shadow Tests](https://docs.aws.amazon.com/sagemaker/latest/dg/shadow-tests.html) copies live requests to a variant, and 2.0 can review such offline exported outcomes. 3.0 does not capture live events or operate deployment. Complement, not compete. |

**Don't build:** a generic eval platform, runtime helpdesk, replacement classifier,
dashboard, API credential workflow, auto-signoff or simulated customer review.
If only a vendor's final group or one model's outputs are available, stop:
the tool cannot invent a comparator or clean labels. An export is not enough.

## Adoption path to try

1. GitHub release/evidence pack, no account, credentials or uploads. Share one
   real reproduction with internal ML/Support Ops on an existing change ticket.
   Try one old, preselected time slice using the supplied roster and results
   templates. A redacted Zendesk-style **ID / Created at** export can help align
   keys, not provide truth, actual prediction scores, or review-arrival times. The [vendor export
   document](https://support.zendesk.com/hc/en-us/articles/4408886165402-Exporting-ticket-user-or-organization-data-from-your-account)
   lists account-time-zone dates, current Group, requester/subject fields,
   and exclusions. Never ingest the full dump. Have Ops explicitly assign the
   intended fallback desk and block from the agreed workload event, converted
   to UTC. Ticket-creation blocks are only an intake proxy.
2. **Intake:** one independent attempt roster; two fixed-version outputs (an
   explicit route/referral or scored label from logs); independently audited
   labels if available. No customer content. Outputs missing from the roster
   never disappear. An explicit labeled output is not truth. Export a blank,
   blind audit worksheet with only opaque ID and an empty final route.
3. **Freeze:** ticket intake and both outputs, allowed routes, thresholds
   (never fit on this evaluation), caps, wrong-route consequence and net
   minutes by desk/shift. Save the SHA-256 outside the folder before opening
   the audit labels. A local Studio step can create and download it; not a
   signature or proof that humans did not inspect the labels earlier.
4. **Review:** count actual physical referrals per desk/block against the
   assumed productive minutes. Group-weight the evidence on wrong automatic
   routes and paired costs; complete-case accuracy is diagnostic only and
   prominently named. Human reviewer can download a prioritized blind
   worksheet; release owner chooses acknowledge/hold/request audit in their
   existing ticket. For capacity HOLD show the limiting desk/block, excess
   minutes and that changing policy needs new evidence. It doesn't replay
   task completions, swaps, queueing delays or SLA behavior.
5. **Acceptance hypothesis, not proof of sales:** On one preselected old
   timebox, can the buyer complete intake with their exports and identify a
   real staffing or route problem without a second analyst? Measure time to
   credible first report, false-review/error capacity discrepancies vs their
   independently agreed reconstruction, and whether they'd replace their
   spreadsheet for the next release. Iterate documentation when they cannot.
   Only after permission and demand would a paid services/packaging pilot be
   reasonable. No outreach, collection telemetry, price recommendation,
   sale or subscription in this release.

## Product rules

- Completely offline, no raw ticket text or customer metadata accepted in
  normalized inputs. Use opaque IDs with grouping where requests are related.
  The receptor can ingest independently exported rows after an offline field
  map. Explicitly refuse commonly sensitive full-export shapes. No arbitrary
  metadata ignored silently.
- Missing result or failed attempt becomes an **unavailable action** that
  goes to the declared human handoff desk in the conservative replay. Count
  missing candidate receipts separately; do not report made-up latency.
  Use exact model-version strings to prevent merging different releases.
- **Observed workload** is a physical ticket count times declared minutes per
  reviewed ticket; compared to **net** staff minutes available after ordinary
  backlog. It is a deterministic historical rehearsal, not a forecast or
  queueing simulation. A slot of insufficient minutes is not rescued by
  surplus on another desk or shift. Units, assumptions and uncertain quality
  are explicit.
- **Quality and cost** use matched source groups, all attempted routes and
  predeclared upper limits. For unlabelled cases bound unknown actual error
  and paired cost rather than assume correct/incorrect/missing at random.
  Cost is an assumption in consistent units. Not sign-off; readiness is only
  a recommendation to run a controlled pilot reviewed elsewhere. No real
  deployment or rollback. Late-arriving audits are a new observation of the
  same held-out data, not an independent retry or a chance to retune.
- A Docket (2.0) and a ticket review (3.0) are distinct scopes; no
  “conversion” from old observations can invent desk staffing records.
  Keep v1 and v2 byte-replay paths and links/tags.
- Default shareable report excludes ticket and group IDs. Private worksheets
  only contain opaque IDs and actionable route metadata, not text, people,
  names, scores or images beyond what's specifically useful. Cost/wrong
  outcomes may be in intervals; don't assign fully missing labels optimal
  values to force a pass.

## Make the case relevant but honest

Reference uses [BANKING77](https://aclanthology.org/2020.nlp4convai-1.5/) with
[CC BY 4.0](https://github.com/PolyAI-LDN/task-specific-datasets) task-specific
intent text. Map an explicitly listed subset of published intents to five
fictional support desks. No personal content in distributed files: preserve
only synthetic case keys and categorical derived outputs. Train two small
word/character models offline. Protect held-out split, deduplicate content
against train and calibration, and predeclare thresholds, slot mapping and
policy before scoring. Comparison demonstrates two operating conditions using
the *same* true predictions. Timestamps, net staffing, outage/coverage
conditions and desks are illustrative design fixtures, not bank records, actual
customer logs or claimed buyer validation.

**Proof gate:** ordinary and constrained staffing, actual evidence from the
trained models, late/omitted labels, mixed revisions/unknown IDs, no report
leaking source IDs, exact pin and replay, standalone decisions with clear
primary blocked action. Test all common first-run steps in a fresh real local
browser using keyboard, real user-supplied file equivalents and malformed or
missing imports; measure startup intake steps and CPU/memory on declared
large generated workloads. Maintain v1/v2 compatibility; clean cross-platform
CI and anonymous download tests before publication. A release number alone
does not meet this gate.

### Buyer-path review, iteration two

Independent review found four practical failure modes before publication. Teams
sharing a time slot need separate fallback assignment, so allow an explicit
operator-projected Review team and reject overlap only within that team. A
confirmed missing-candidate-output gate requires collection repair, not another
label audit. Adjudicators return only the newly assigned rows; accept multiple
label snapshots without blanking old decisions and refuse conflicting claims.
Finally, an operations recipient checks a shareable ZIP without receiving raw
IDs or internal worklists. A file digest still does not certify identity,
business completeness or adoption.
