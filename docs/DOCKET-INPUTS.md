# Docket operator guide

A release manager freezes the policy and two to eight windows. A collector supplies
paired **attempts**, including missing model receipts and failures. An adjudicator
later supplies known labels with timestamps. The reviewer retains the independently
recorded digests and acts outside Switchproof. These hats can be worn by one person
in an offline study; the product does not authenticate their identity.

## Work through a rehearsal

See [the source study](../studies/optdigits/README.md) first. Use a clean empty shell
working directory. When working from source, replace `python3 switchproof.pyz`
with `python3 -m switchproof`. Windows users may run the equivalent commands in
PowerShell with `py -3 switchproof.pyz`.

```sh
python3 switchproof.pyz docket inputs --scenario adverse --out exports
A=$(python3 switchproof.pyz docket new --plan exports/plan.json --calibration exports/calibration.csv.gz --out release-docket)
H=$A
for W in shadow-a shadow-b; do
  H=$(python3 switchproof.pyz docket capture release-docket --anchor "$A" --head "$H" --window "$W" --attempts "exports/$W.attempts.csv.gz") || exit 1
  H=$(python3 switchproof.pyz docket close release-docket --anchor "$A" --head "$H" --window "$W" --attempts "exports/$W.attempts.csv.gz" --labels "exports/$W.labels.csv.gz") || exit 1
done
python3 switchproof.pyz docket verify release-docket --anchor "$A" --head "$H" --exports exports
H=$(python3 switchproof.pyz docket record release-docket --anchor "$A" --head "$H" --result hold --reference QA-rehearsal) || exit 1
python3 switchproof.pyz docket report release-docket --anchor "$A" --head "$H" --exports exports --out report
python3 switchproof.pyz docket archive release-docket --anchor "$A" --head "$H" --out reader.zip
```

The shell example is a reproducible walkthrough, not advice to keep both digests
only transiently. Record the original anchor and **each** successful new head in a
trusted external ticket or versioned team record. Do not reconstruct “expected”
digests from a copy you are checking. For a one-click bundled exercise that already
has attribution attached, use `docket example --scenario clean|adverse --out PATH`.

Create and append on a local filesystem with hard-link support (e.g. APFS/NTFS/ext4),
with the docket directory and its parent writable. Source CSVs remain outside the
ledger. Out-of-schedule stage, reused groups, duplicate cases, changed capture,
wrong model revisions or stale caller head cannot silently create a new receipt.
In a write race, reload the externally confirmed newest head; don't discard a
receipt to unblock one writer.

## Launch plan

Use a copy of the [example plan](../studies/optdigits/plan.json). Keep the v1
[routing policy](INPUTS.md), but supply at least one named protected scope.
Caps are per 100 groups: relative cost, auto-error, review, service unavailable
and unresolved labels. Each planned window is half-open `[start, end)`; a label
exactly at cutoff counts. Times are explicitly UTC and must be in
`YYYY-MM-DDTHH:MM:SSZ` form. Window slugs are lowercase with hyphens. Windows
must not overlap. V2 captures and closes **one window at a time**. A prospective shadow plan must leave strict time between each window end and label cutoff; the next window may start only at or after the previous cutoff. If you miss the prospective capture period, collect a new sample rather than labeling a backfill prospective.

Name both exact model revisions and set `rollback_ref` to the incumbent.
Hashes are useful identifiers, but labels in source exports are not proof of
the actual deployed bits. The decision owner is a role name, not contact data.
`evidence_origin` is a declaration: `shadow` requires creation before the first window, capture between window end and (exclusive) label cutoff, and close at or after cutoff locally,
`replay` is historical/simulated, `synthetic` is generated. Do not mark a replay
as shadow evidence. The software's clock is not an independent timestamping service.
The calibration and subsequent windows must share no source groups.

## Collect every attempt

Accepted paired UTF-8 CSV header (optional `.gz`, exact column order):

```csv
case_id,group_id,slice,at,baseline_revision,challenger_revision,baseline_status,baseline_ms,baseline,baseline_score,challenger_status,challenger_ms,challenger,challenger_score
```

`case_id` identifies one attempted evaluation; `group_id` identifies an
**independently sampled source**. Related attempts must share its group; a group
cannot cross stages even if a retry changes the case ID. Use random opaque IDs
and no traffic payload, PII, API key, or annotator identifier. Slices and class
names are operational categories only. Unknown scopes are counted, not authorized.

Both revisions must match the plan. An `ok` result has bounded finite elapsed
milliseconds, nonempty label and ranking score in [0,1]. Timeout or error
has elapsed time and no label/score. `missing` has no elapsed time, label, or
score and means no response receipt was observed, not a measured timeout.
A response not usable by the deadline routes to review in this model policy.
For diagnostics the tool separates explicit timeout, error, deadline miss and
missing receipt. The deadline considers a result exactly at the limit on time.

**Prefer assembling from a trusted roster.** A success-only candidate file
cannot define the denominator. The roster's exact header is
`case_id,group_id,slice,at`. Each model's result export has
`case_id,revision,status,elapsed_ms,label,score`. A missing result is simply
not in that file; the adapter explicitly adds a missing receipt. Reject unknown
case IDs, duplicate/retry results and mismatched revisions; resolve upstream
retries against your own protocol before exporting. Run:

```sh
python3 switchproof.pyz docket assemble release-docket --anchor "$A" --head "$H" --window shadow-a \
  --roster roster.csv --baseline incumbent.csv --challenger candidate.csv --out prepared
```

Capture the resulting `shadow-a.attempts.csv`. Keep the assembler receipt and
all source exports privately. An internally verified roster can still omit a
request if the upstream collector lost it; external completeness checks matter.

## Supply delayed labels and reproduce

Adjudication CSV: `case_id,truth,labeled_at`. Use a header-only CSV when no
labels are known. Reject unknown/duplicate cases and times before the attempt.
Late labels are counted but excluded from known correctness; missing truth
widens the possible outcome range. Preserve byte-identical exports (expanded
contents, not gzip header details matter). `verify --exports` expects
`calibration.csv[.gz]`, `<window>.attempts.csv[.gz]`, and
`<window>.labels.csv[.gz]`. Replayed bytes reconstruct the original decision,
not the reviewer's authority.

The local Studio can open verified receipt ZIPs up to 8 MiB compressed / 42 MiB
expanded. It asks for both trusted pins and does not load raw source traffic.
For larger evidence, let the operator verify and generate static bilingual
`report`. Individual CSVs have a 100,000-row / 32 MiB expanded ceiling; a
whole docket has a 400,000-case ceiling including calibration. The example
contains no real business data. Owner records are local assertions, not
signatures; hashes are not anonymization. Check rights and policies before
sharing any archive.

Exported summaries carry the built-in UCI attribution when the bundled calibration is recognized. For other licensed inputs, supply `--attribution NOTICE.txt` to `docket report` and `docket archive`. The notice travels as plain text; its presence is not verified ownership or upstream evidence.
