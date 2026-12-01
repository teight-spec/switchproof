# Input and policy contract

Use `switchproof init DIRECTORY` to get a valid editable policy and an actual paired prediction CSV.GZ. Inputs are UTF-8; line endings may be CRLF; a UTF-8 BOM on CSV is accepted. Exact CSV column order:

```csv
split,case_id,group_id,slice,truth,baseline,baseline_score,challenger,challenger_score
```

* `split`: exactly `calibration` or `evaluation`. Both must exist. Training is external and must be independent. Prevent leakage in feature engineering, label curation, augmentation and export; the tool can detect an ID crossing splits, not all content leakage.
* `case_id`: globally unique opaque row ID. `group_id`: independent sampling unit. Multiple translations of the same source, measurements of one item, or repeated events from one independent subject belong together; grouping depends on your actual deployment. Use unique group IDs for genuinely independent rows. A group cannot cross splits. No personal IDs, source texts, reviewer names or free-text logs.
* `slice`: exactly one named population on each row (up to 128 observed). Protected slices must be listed in the policy **before** looking at the holdout. For compound slices, emit joint labels such as `fr.mobile` and make support expectations explicit. Other observed cohorts are listed as ungated; no implied guarantees for them.
* `truth,baseline,challenger`: case-sensitive class names, not correctness flags. Unseen predicted labels count as incorrect unless they equal the gold label. Labels and IDs are short printable Unicode words, digits, spaces and limited punctuation; no formulas/control characters. IDs need not map back to human-readable text.
* The two scores are finite values in [0,1]. A score **greater than or equal to** its model's threshold triggers an automatic action; otherwise refer it. Scores are not assumed to be calibrated probabilities or directly comparable between models. A threshold of 1 still acts on an exact score of 1.
* CLI limit: 100,000 rows and 32 MiB expanded. Studio: at most 8 MiB uploaded (possibly gzip-compressed) and same expanded limit. All processing is local. A packet never overwrites an existing output directory.

## Policy fields

| Field | Meaning |
|---|---|
| `schema_version` | Integer 1; unknown keys and repeated keys are errors. |
| `study,baseline,challenger` | Short printable names. Use distinct model identifiers/version names. |
| `baseline_threshold` | The incumbent's actual fixed operating point, not fitted to make it look worse. |
| `threshold_grid` | 1–31 strictly increasing challenger thresholds. Select on calibration only. |
| `required_slices` | Up to 12 distinct names. Empty means overall only, not fairness across slices. |
| `confidence` | Family-wise target confidence (0.50–0.9999). 0.95 is the bundled study's choice, not a universal rule. |
| `minimum_groups` | Minimum independent groups in **both** partitions for each declared population. A minimum does not imply sufficient precision. |
| `limits.error_per_100` | Maximum wrong **automatic** actions per 100 eligible cases, never “error conditional on acceptance.” |
| `limits.review_per_100` | Maximum referrals per 100 eligible cases. Stops “review everything” from passing on error alone. |
| `limits.delta_cost_per_100` | Maximum additional cost of candidate vs incumbent per 100. A negative limit requires a saving. |
| `costs.unit,review,wrong` | Unit name, full marginal cost of a referral (including downstream costs), full marginal cost of one wrong automatic outcome. |
| `costs.baseline_fee,challenger_fee` | Fixed inference charge per case even when referred. Enter zero explicitly if excluded. |

A packet includes `report.html`, `decision.zh.html`, `decision.json`, `changes.csv` `DATA-NOTICE.txt`, and `manifest.json`. The changes ledger contains rows where the label or action outcome changed, including some referrals where the model label changed but the operational action did not. The report's “new automatic errors” table counts cases that became wrong automatic actions, not all post-switch errors. Raw count tables are explicitly separate from group-weighted gates.

**Starting a real study:** generate a time-separated holdout, pick independent groups and protected slices, record a dataset snapshot/model versions and an agreed cost range, freeze policy and models, then run once. If you revise the system based on that result, collect fresh confirmation evidence.
