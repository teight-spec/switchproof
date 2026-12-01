# Switchproof

[中文说明](../README.zh-CN.md) · [Method and limits](METHOD.md) · [Bring your own predictions](INPUTS.md)

**Should you replace the classifier you already use?** Give Switchproof paired predictions, the cost of a wrong automatic action, and your team's review capacity. It returns a plain-language decision with uncertainty, the cases that changed, and a next step. It will say **“not enough evidence”** even when the challenger has better accuracy.

Runs offline. No API key, package install, browser extension, service account, or training GPU. This is one release decision for a selective classifier, not a model host, agent, or experiment-tracking platform.

## Open it

Download **[switchproof.pyz](https://github.com/teight-spec/switchproof/releases/latest/download/switchproof.pyz)**, then open **One-off comparison** in the Studio:

```sh
python3 switchproof.pyz studio
```

On Windows use `py -3 switchproof.pyz studio`. Requires Python 3.10 or later. The Studio opens in your browser on **127.0.0.1**, not a public website. Choose **Open the measured study**, or import a CSV and edit its policy. **Read the decision** opens the operating brief; **Save the complete packet** downloads the report, Chinese summary, changed cases, machine-readable verdict, and integrity manifest. Recipients need only a browser to read the extracted reports. Stop the Studio with Ctrl+C.

Working from the repository? `python3 -m switchproof studio` is the same app. No pip install. All code, example inputs and data notices ship in the single-file release.

![Decision brief: eight of twelve predeclared launch conditions cleared on 2,605 independent groups.](assets/decision.png)

## A real decision, not a showcase win

Two locally trained intent classifiers were compared on three locales in Amazon's licensed MASSIVE 1.0 dataset. The policy was committed **before scoring the evaluation set**. Translations share a source-group ID and are not counted as independent. Neither classifier uses a pretrained model or paid service.

| Locked evaluation: 2,605 source groups / 7,815 rows | Incumbent | Challenger |
|---|---:|---:|
| Raw row accuracy without any hand-offs | 78.61% | 80.55% |
| Sent to human review / 100 | 53.49 | 31.08 |
| Wrong automatic actions / 100 | 1.41 | 4.11 |
| Estimated cost / 100 under the example policy | 61.93 | 55.73 |

**Decision: more evidence, not a release.** The point estimate saves 6.21 illustrative cost units per 100 cases. The simultaneous paired cost-difference interval is **−18.47 to +6.05**, crossing the predeclared limit of **+3**. If a wrong route costs 12 instead of 6 units, the same operating point is estimated to cost **9.99 more** per 100. There is no assertion of real money saved or live production quality. [Reproduce the training → predictions → receipt](../studies/massive/README.md).

## Use it on a release

1. **Before evaluating**, decide on a review/error budget, protected populations, grouping unit, and independent calibration and evaluation splits. Freeze these with the policy.
2. Feed predictions from both models on the same labelled cases. Scores only need to rank confidence within a model. The incumbent's operating threshold stays fixed.
3. Switchproof selects a candidate threshold on calibration. The locked evaluation gives one of **CANARY** (small monitored trial), **HOLD** (a clear breach or no viable operating point), or **MORE_EVIDENCE** (including thin or missing populations).
4. Open `report.html` or `decision.zh.html`. Inspect errors and reversals in `changes.csv`. Changing the report's volume/cost calculator never rewrites the decision.

```sh
# Export a working input pair; replace these with your team's labelled predictions.
python3 -m switchproof init my-study
python3 -m switchproof run --policy my-study/policy.json --data my-study/paired.csv.gz --out release-042
python3 -m switchproof verify release-042 --policy my-study/policy.json --data my-study/paired.csv.gz
```

`--ci` on `run` or `example` maps CANARY to exit 0, HOLD to 2, and MORE_EVIDENCE to 3. Input, file, or command usage errors exit 1. Redirected CLI output is UTF-8 across operating systems. Normal runs write the verdict and exit 0 on successful computation. Output must be a new directory. If “more evidence” is an acceptable *tool* outcome in your CI, omit `--ci`.

### Freeze the call before anyone opens the holdout

For a consequential release, use different input files. A lock made from calibration-only rows contains the predeclared costs, operating point and fingerprints of source groups, but no evaluation records. Save its 64-character digest in your release record **before** opening the holdout. Supply that independently recorded value below (do not regenerate it after the fact).

```sh
python3 -m switchproof init two-phase --split
python3 -m switchproof lock --policy two-phase/policy.json --data two-phase/calibration.csv --out release.lock
python3 -m switchproof confirm --lock release.lock --expect RECORDED_SHA256 --data two-phase/evaluation.csv --out confirmed
python3 -m switchproof verify confirmed --lock release.lock --expect RECORDED_SHA256 --data two-phase/evaluation.csv
```

Changing the policy or threshold, supplying calibration rows, or reusing a source group blocks the confirm step. The report traces new automatic errors to a specific paired case and shows the prior route, new route, confidence on each side, and the actual label. The review CSV includes scores and per-case cost delta.

## What it guarantees, and what it doesn't

* Paired costs, explicit uncertainty, predeclared slice gates, distinct calibration/evaluation groups and a case-level change ledger. Rare or missing protected groups cannot become a silent pass.
* Reproducible, verifiable offline artifacts. Hash verification is not a signature. A malicious party able to change every file can regenerate the manifest; replay from trusted inputs or compare against an independently recorded digest.
* It cannot decide whether labels are representative, customers will tolerate an error, a human reviewer succeeds, or incoming traffic looks like the dataset. A repeated look at the same holdout is not a fresh release test.
* No raw text is required. Runtime inputs stay on your computer; shared reports still contain labels and opaque IDs. Do **not** put sensitive information in those fields.

## For contributors

```sh
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 dist/switchproof.pyz example --out evidence
python3 scripts/check_reference.py evidence
```

[Product choices](DESIGN.md) · [Study card and citations](../studies/massive/README.md) · [Project rights](../RIGHTS.md) · [Data license and attribution](../switchproof/sample/NOTICE.md)
