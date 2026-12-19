# Work through a ticket-routing change

Use this when two policies can independently produce an output on the **same
old attempts**. If all you have is one current group field, stop: this does
not create a second model or audited truth.

## Decide ownership before exports

- **Support Operations** names the intended fallback desk, non-overlapping
  blocks within each desk, spare staffed minutes (after existing work), handling
  minutes per referral, the allowed destination list, and an acceptable error
  region. Use numbers the real owner is willing to stand behind.
- **ML / reporting owner** runs or exports both fixed policies for all attempted
  tickets; failure rows and missing receipts must not silently disappear.
  An existing ruleset may export explicit decisions. A scorer exports its fixed
  version, route label and finite [0,1] ranking score; set that arm's already
  chosen threshold in the policy.
- **Independent adjudicator** confirms the correct route separately from
  either policy. The current group in the helpdesk can be wrong or the
  result of a transfer, not an oracle. Keep the worksheet and any source system
  permissions inside the team; don't include customer content.

## First run

Download `switchproof.pyz` and run `python3 switchproof.pyz studio` (Windows:
`py -3 switchproof.pyz studio`). **Open staffing case** then **Read the decision**
opens the built-in read-only rehearsal in two activations. For your data:

1. Download the working files as templates. Choose four minimal CSVs (attempts,
   incumbent, candidate and staffing). Open the policy details to set your real
   model/version names, allowed destinations, thresholds and gates.
2. **Check exports**, if you need to reconcile the files before freezing. The
   check identifies the first issue per source; correcting it may reveal later
   issues in that source. A returned error is a receipt, not a usable decision;
   missing results remain in the attempted total. The check also shows the number
   of declared groups and the largest group without revealing its ID. If many
   tickets came from one incident, confirm the roster owner grouped them before
   freezing. A file check cannot establish statistical independence. It does not examine
   labels or show a release decision. Recheck after any upstream repair.
3. **Freeze these inputs.** Download the lock and independently record its
   SHA-256 in your actual change ticket. Neither the tool nor this activity
   proves that people had not already opened the labels. Do not tune on them.
4. Choose zero to eight audited destination sheets and assess. With no labels
   you can inspect staffing and download a blank, blind worklist; missing truth
   is not correct truth. Reopening with more audited data uses the same pinned
   inputs. Keep earlier sheets selected when adding a returned worklist. Blank
   rows never erase known labels. Identical statements across files are allowed;
   nonempty conflicts require an owner decision outside the tool.
5. Share **only the shareable brief ZIP** and its independently recorded digest.
   Keep the worksheet and confirmed new error IDs internal. The capacity
   decision on the case report is a concrete handoff, not a deployment. Outside
   Switchproof, write the owner/time cap/abort action in the change ticket.

If the app is closed, keep the lock, pin and three unchanged source exports.
Restore the three files in the first section and open **Resume a saved decision**.
No need to find the original staff sheet: its normalized figures and checksum
were already frozen. The CLI is equivalent and can replay exact output bytes.

## CSV contract (UTF-8, optional gzip)

These are **exact columns**, also in the downloadable input pack. Most fields
are short opaque codes, not free text. No customer, text, ticket subject, account,
requester or user columns accepted. Protect even pseudonymous IDs.

| Export | Header | Purpose |
|---|---|---|
| Attempt roster | `ticket_id,group_id,block,review_team` | One row per attempted ticket. Related tickets share an independently sampled group. Team is the declared human fallback, not true destination. Assign the block by the agreed workload event. |
| Existing or proposed model/rules, action | `ticket_id,model_version,decision,route` | Decision: `auto` (allowed route required), `review` or `error` (route blank). |
| Either output, score | `ticket_id,model_version,label,score` | A label from your allowed list and finite [0,1] score. At the frozen threshold or above acts automatically; otherwise goes to review. Scores need not be probabilities. |
| Staffing | `block,review_team,available_minutes,minutes_per_review` | One row per staffed desk/block. Nonnegative integer spare minutes; positive integer handling minutes. |
| Independent label | `ticket_id,audited_route` | Only outcomes endorsed by the agreed audit procedure. Blank/absent remains unresolved. |

Duplicate ticket IDs in one file, foreign IDs, unsupported routes and mismatched
versions fail closed. Missing outputs are explicit **no receipts**, errors are
**declared errors**, and both revert to the modeled human desk without inventing
timings. Limits: 100k rows or 32 MiB expanded per CSV; up to 12 teams, 480
staffing rows, eight audit files. Studio has a combined 7 MiB input limit.
Counts in reports are for this roster, not a real service's throughput.

### Assign workload blocks, not ticket-creation blocks

[Zendesk CSV export reference](https://support.zendesk.com/hc/en-us/articles/4408886165402-Exporting-ticket-user-or-organization-data-from-your-account)
describes `Created at` as original ticket creation. It is an intake timestamp,
not the time of routing or a human fallback. Do **not** import a full export,
use the current Group as truth, or rename creation/latest-assignment time as
the workload event. A creation-time fit is an intake-only scenario; don't
use it as evidence that the actual review shift has room.

Before inspecting results or labels, agree on **one event timestamp per
attempt** at which fallback work would be charged in *both* policies. Obtain
it for the complete attempted roster, including auto-routes and missing
results. A timestamp recorded only for tickets the incumbent referred does
not cover that roster. If the policies can send work to different desks or
cross shifts due to different routing delays, this common-block model cannot
establish actual staffing fit. A fully specified `block` and fallback desk
on each roster row is supported in all versions.

The current source checkout also accepts an exact, pseudonymous projection
`ID,Workload event UTC` (one fallback desk) or
`ID,Workload event UTC,Review team` (explicit desk for each row):

```sh
python3 -m switchproof routing adapt --time-basis workload-event \
  --export event-projection.csv --schedule slots.csv --out adapted
```

The published 3.1.0 zipapp does not have this flag; use an explicitly assigned
roster with it. Keep the new `adapter.json` with the change ticket to document
the operator-declared timing basis. The freeze locks the resulting roster,
not the adapter receipt or the provenance of the original timestamps. For
compatibility, `ID,Created at[,Review team]` still produces the old roster and
receipt; newer source prints an intake-only warning to stderr. See the
[four-attempt reproduction](ROUTING-WORKLOAD-TIME.md).

Convert only the chosen timestamp to UTC `YYYY-MM-DDTHH:MM:SSZ` before
adaptation; the tool never guesses account time zones or ambiguous daylight
offsets. Use the same opaque IDs in both result exports.

Supply slots in `block,review_team,start_utc,end_utc` with half-open times. Slots
may overlap **across** different teams. No overlapping slots or reused block
names **within** one team, because that would pool staffing across shifts.
Exactly the next shift's start belongs to it; times in a schedule gap are
refused, not coerced to the nearest shift.
Adaptation defaults to one group per ticket; check the grouping against your
sampling frame and coalesce related attempts *before* freezing.

## Complete offline CLI example

Run from an empty directory using source (`python3 -m switchproof`) or the
same commands with `python3 switchproof.pyz`. This example uses simulated
staff availability, actual reference predictions and audited class labels.
The legacy `sanitized-export.csv` is the compatibility intake proxy, not
observed review-arrival timing.

```sh
python3 -m switchproof routing inputs --out exports
python3 -m switchproof routing adapt --export exports/sanitized-export.csv \
  --schedule exports/intake-schedule.csv --out adapted
python3 -m switchproof routing preflight --policy exports/policy.json \
  --staffing exports/staffing-constrained.csv --tickets adapted/tickets.csv \
  --incumbent exports/incumbent.csv.gz --candidate exports/candidate.csv.gz
PIN=$(python3 -m switchproof routing prepare --policy exports/policy.json \
  --staffing exports/staffing-constrained.csv --tickets adapted/tickets.csv \
  --incumbent exports/incumbent.csv.gz --candidate exports/candidate.csv.gz \
  --out routing.lock.json) || exit 1
python3 -m switchproof routing assess --lock routing.lock.json --expect "$PIN" \
  --tickets adapted/tickets.csv --incumbent exports/incumbent.csv.gz \
  --candidate exports/candidate.csv.gz --audit exports/audits.csv.gz --out packet
python3 -m switchproof routing check-brief packet/shareable-brief.zip
```

`preflight` exits 0 for files that can be frozen (including a valid outage
capture), or 1 for invalid or unreadable inputs. It writes no files and takes
no audit option. `--json` emits a machine-readable local diagnostic including
counts and a draft hash; it is not an independently recorded lock or the
shareable release brief. Desk names may be internal. Freeze revalidates from
source and creates the only lock used by assessment.

Repeat `--audit existing.csv --audit newly-completed.csv` to merge eight or
fewer files. Review output marks an explicit rehearsal when bundled inputs match
the provenance. On real declared historical inputs, `--ci` uses exit 0 only for
**PILOT_REVIEW** (evidence eligibility, not approval), 2 for a stop and 3 when
unresolved. Rehearsals always return 3 under `--ci`, including the built-in
passing one. Input/usage errors exit 1.

To verify just the ZIP without raw source IDs, pass `--expect <ZIP-SHA-256>`
using an independently held digest. Without that pin, only internal bundle
integrity is checked. `routing verify` takes the same original frozen exports,
audit files and lock as `assess`, and `--packet` instead of `--out`. Append
`--share-only` to verify an extracted report without requiring private
worksheets; this does not circumvent the need for original inputs during replay.
No checksums are signatures or legal sign-offs.

## Receive a brief without getting the ticket files

This section is for the current source checkout (`python3 -m switchproof
studio`). If you use the published 3.1.0 zipapp, follow the earlier
`check-brief` command and open the extracted report separately. The
downloaded 3.1.0 application does not have this recipient panel.

The producer copies **ZIP digest** from the result (or from the separate
`Shareable ZIP SHA-256` line printed by `routing assess`), and records it in
the change ticket separately from the attachment. Send the shareable brief
only. The frozen-input lock printed inside its report is a different digest
and will not validate this ZIP.

With Local Studio open, choose **Review a received brief**, select the ZIP,
paste the SHA-256 from the change ticket, then **Check brief**. Leave the
digest blank only to check internal file integrity; the screen won't show an
actionable finding without a matching recorded ZIP digest. Read the reported
finding with the recipient scope, role and next action. No customer contents,
raw inputs, labels, download/extraction of received material or sender identity
check. If you need to reproduce the computation, arrange a separate replay by
someone with the original sources; don't request the private worksheets in a
broadly shared ticket. If the package is a rehearsal, a passing gate is not
evidence for real traffic.

The equivalent is `routing inspect-brief received.zip --expect <ZIP-SHA-256>`
with `--lang zh-CN` or `--json` if useful. Exit 0 means successfully read a
report tied to the supplied digest, whether its finding is Hold or Pass;
never use this as a rollout gate. Exit 3 means only the internal checks passed
and the independent anchor is missing; exit 1 means it could not be verified.
Machine consumers should read `evidence_origin` as `rehearsal` or declared
`historical` for a matched report, never infer provenance from the wording.
The older `check-brief` and all previous ZIPs remain compatible.
