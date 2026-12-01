# Does the routing product need to exist?

**Keep it narrow, not proven.** Switchproof does not need to exist as another
classifier evaluator. Its plausible job is to let Support Ops and the ML owner
agree whether *one specific router replacement* is ready for a staffed pilot
when losses, absent predictions, incomplete adjudication and shift budgets
otherwise get discussed in different tools. The bar is a better handoff on real
inputs than the team's existing query, notebook and change ticket, not better
accuracy or a larger feature list.

## Take credible alternatives seriously

| What a team can already do | When not to switch |
| --- | --- |
| [Power Query joins](https://learn.microsoft.com/en-us/power-query/merge-queries-overview) and [profiling](https://learn.microsoft.com/en-us/power-query/data-profiling-tools) reconcile keyed exports and report errors, nulls and unique counts. [DuckDB joins](https://www.duckdb.org/docs/current/sql/query_syntax/from) can anchor both arms to a separately collected roster; a unique-key check and two `LEFT JOIN`s preserve the denominator. | Prefer Excel/SQL for a one-off with clean, complete data or if the team already reruns a trusted, staffed release gate with independently held inputs and readable handoff. Switchproof is then another process. Power Query profiling must be set to the entire input, not left on its first-1,000-rows default. |
| [scikit-learn](https://scikit-learn.org/stable/modules/model_evaluation.html) offers classifier metrics; [MLflow](https://mlflow.org/docs/latest/ml/evaluation/) evaluates models and validates custom thresholds. | If the decision is only on model error or the team already added paired coverage, capacity, blind adjudication and its own review packet, stay with that evaluator. |
| [Zendesk WFM](https://support.zendesk.com/hc/en-us/articles/9858048119194-Understanding-WFM-forecasting) forecasts work volume and staffing; [SageMaker shadow tests](https://docs.aws.amazon.com/sagemaker/latest/dg/shadow-tests.html) mirror live traffic and compare operational telemetry. | Use them for forecasting, live measurements or deployment. Switchproof consumes provided net review minutes; it neither forecasts staffing nor proves what would happen under traffic. |

No trustworthy independent attempt roster or no way to run and identify two
fixed versions? **Stop.** A current helpdesk group is neither a second output
nor independent ground truth. Without reliable adjudication you can inspect
intake and review demand but cannot certify quality. No feature should mask
these procurement and data-ownership costs. Initial adoption still requires
four slim exports, an agreed policy, a technical owner and someone who can
attest shift headroom. That is a material barrier, potentially larger than the
benefit.

## The improvement and its boundary

Public 3.0 stops at the first bad file and does not label which arm has a
version/duplicate error. A successful lock shows per-arm receipt totals; equal
counts can hide completely different received tickets. Both issues waste a
handoff before anyone should see the audit labels. An Ops reviewer should know
which source to ask the owner to fix and whether changing scores could possibly
help (not when receipts never arrived).

Add **Check exports** to the existing first step, also as `routing preflight`.
It parses the same minimal exports and policy as freeze. It reports the first
actionable issue **per source** in one response, marks checks not yet possible,
and stops short of creating a lock, loading labels, picking thresholds, altering
data or giving a pilot decision. Valid data has a 2-by-2 receipt overlap table,
per-arm `automatic / review / explicit error / no receipt`, and the desk/block
with the most candidate unavailable results (absolute count, not a rate;
incumbent shown alongside). A receipt row can still be an explicit error; an
input check can pass with too little evidence even to compare the models.

Keep the narrow schema. No header inference, deduplication, join-based dropping
of attempts, unreviewed projections, timezone guessing, third-party import or
reclassification. Preserve opaque IDs as exact strings, caps on bytes/rows,
and verify a fresh lock before proceeding. Other input edits clear the local
preview. Checking is optional for old workflows; freeze still independently
validates all five sources. The preview is not a decision, not attestation of
log completeness, and not a substitute for a separate audit or pinned policy.

## Decide with evidence, not by counting features

**Reproducible test.** Use the same bundled licensed prediction exports and
fixed staffing as v3 (no customer tickets). Introduce four independently
repairable faults at once: an extra staffing projection field, invalid roster
key duplication, wrong incumbent version, and candidate duplicate. Compare
real published v3 `routing prepare` (fix the reported source only) with the
new preflight and exact freeze. Then use valid but sparse exports with two
arms covering different tickets and explicit errors. Check the same dataset
with a competent roster-first SQLite query using primary keys, preserving the
full denominator, unavailable modes and per-desk counts. It should agree with
Switchproof. A spreadsheet inner join without these checks is not the
baseline. Keep bad data synthetic, expected checks committed in advance,
and the diagnostic output separate from the audited decision packet.

**What could make this fail with a team:** On two recent, comparable changes
at an *already eligible* team, try both paths counterbalanced by case. Give
both paths the same slim raw projections, staffed minutes and policy, the same
independently held outcome labels at the same step, and use the same acceptance
criteria. Compare first actionable brief correctness, repeated export repairs
including time to prepare data, and ability of a second owner to explain the
hold and verify the recorded proof. Prefer Switchproof only if it finds material
missed loss/capacity or reduces elapsed handoff time with no errors; if the
incumbent gets the same correct result just as quickly, or there is no second
real use, we have not proved a product wedge. One successful offline fixture
is engineering evidence, not adoption, market size, hiring or ROI evidence.

### Measured in the reproducible rehearsal

| Same input or event | Published 3.0 | With the intake check / independent query |
| --- | --- | --- |
| Four bad sources, one repaired as reported | Four failed `prepare` calls, then a successful freeze; result errors don't identify the arm. | One `preflight` response names all four sources; still four manual source repairs, then the **identical** valid lock bytes. It may take another round to find dependent or later-row failures. |
| Two exports with 1,754 receipts each on 1,898 attempts | Per-arm counts match, but no paired overlap summary before audit. | 1,658 both, 96 incumbent only, 96 candidate only, 48 neither. Only 1,426 usable on both. At the deliberately impaired specialist peak, candidate unavailable is 154/154; incumbent 12/154. All counts match the separate keyed SQLite query. |
| Same sparse inputs, after freeze and partial labels | No new rules introduced by the intake check. | SQLite agrees on 460 unknown outcomes, per-arm confirmed and possible wrong counts, and all desk/block review minutes. Switchproof's existing release rules give `STOP_RESULTS` in this case. SQL here is a comparator for counts; it does not implement confidence or the review-packet workflow. |

Reproduce with Python 3.10+ from the repository. The comparator accepts only
an original v3.0.0 zipapp with SHA-256
`fbb34bbc727bf75e487f43e794590f2c4b734e2db4ba7e1271b65a798713b713`.
No third-party packages or live connections are required after downloading
the old artifact.

```sh
python3 scripts/build.py
# Download switchproof.pyz from releases/tag/v3.0.0 and save as switchproof-v3.pyz
python3 scripts/check_intake_cli.py dist/switchproof.pyz --compare-v3 switchproof-v3.pyz
```

The source predictions use the licensed BANKING77 derived study; **all** added
faults, missing outputs and timing/staff assumptions are fabricated for the
experiment. This verifies arithmetic, readiness semantics and diagnostic round
trips, not analyst completion time, hidden business value or demand. Someone
with a working SQL gate can reproduce all material findings without switching.
