# Support routing reference · measured models, fictional shifts

**Source and license:** Casanueva et al., [Efficient Intent Detection with Dual
Sentence Encoders](https://aclanthology.org/2020.nlp4convai-1.5/), PolyAI's
[BANKING77 dataset](https://github.com/PolyAI-LDN/task-specific-datasets/tree/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data),
CC BY 4.0. Only prediction and adjudication metadata are in the package,
not the phrases. See [changes and attribution](../../switchproof/sample/banking_routing/NOTICE.md).

## Procedure

Use the upstream 77 fine intents, select the [predeclared 48](taxonomy.json)
and map them to five fictional routing desks. This is an intent benchmark
adaptation, not a claim about a bank's taxonomies, customer volume, or
direct production usage. Normalize to lowercased words, exclude exact
normalized duplicates across the original train and test and within each
split. A simple contact/URL pattern safeguard does not certify privacy;
the release never ships raw utterances or embeddings. Use 6,070 train
and 1,898 held-out samples. The split and original labels came from the
licensed benchmark; grouping uses distinct normalized phrases, not verified
independence by real customer.

Fit two simple multinomial models with additive smoothing on the published
training split only. Wordline uses word presence; the challenger adds
character trigrams and word bigrams. Each confidence is the difference of
top two log scores divided by that gap + 4; it ranks, not calibrates,
confidence. Thresholds .35 and .70, mapping, cost policy and both staffing
plans were committed before evaluating the held-out outputs. We do not
identify the causal impact of adding character features (the operating
threshold differs too).

Fixed digests of source files and all derived expanded exports are in
[provenance.json](../../switchproof/sample/banking_routing/provenance.json).
The synthetic schedule assigns blocks and fallback teams by deterministic
hash of row index. It deliberately places two desks in each concurrent
slot to test the actual adapter. Net availability and missing audits are
explicit assumptions, not field data; no valid claim about queueing delays,
budget, productivity, model-serving speed or market demand.

## Same predictions, different operational decisions

| Review | Attempts | Known audited labels | Human reviews, incumbent → candidate | Decision |
|---|---:|---:|---:|---|
| Ordinary staffing | 1,898 | 1,898 | 275 → 172 | PILOT_REVIEW (all 15 declared quality gates clear and each slot fits) |
| Constrained staffing | 1,898 | 1,898 | 275 → 172 | STOP_CAPACITY |
| Incomplete adjudication, ordinary staffing | 1,898 | 1,438 | 275 → 172 | AUDIT, 460 unknown truth labels |

With all labels, wrong automatic routes were **19 → 27** on the same
attempts. That makes the reduced review effort a trade-off, not a claim
of universally better accuracy. In the constrained plan, the peak specialist
desk needs **17 × 4 = 68 minutes** versus **60 net**. Reserve eight more minutes
in that specific shift or adjust routing and run a new study. The incumbent
also exceeds this schedule (96 needed); a smaller aggregate workload doesn't
turn an unstaffed shift into safe evidence. In the incomplete plan, only 23
candidate wrong routes are confirmed; with the unlabelled auto routes the
possible count is 23–437, not a 23-error estimate.

The paired confidence design assumes independently sampled groups and a
frozen plan. See the [routing methodology](../../docs/ROUTING-VALIDATION.md).
Eligible in this reproduction means *eligible for a review* only, not
authorized or acceptable on live traffic.

## Reproduce

```sh
mkdir -p local/banking77
for f in train.csv test.csv categories.json; do
  curl -fL "https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data/$f" -o "local/banking77/$f"
done
python3 studies/banking-routing/reproduce.py local/banking77 --out local/derived
cmp local/derived/provenance.json switchproof/sample/banking_routing/provenance.json
python3 scripts/build.py
python3 scripts/check_routing_cli.py dist/switchproof.pyz
```

No network is needed after the versioned benchmark is available. To evaluate
the freshly generated files, replace the bundled `exports` folder in the
[operator guide](../../docs/ROUTING-INPUTS.md) with `local/derived`.
