# Optical digit routing | two shadow rehearsals

**Why this case.** An OCR hand-off can look better in an offline scorecard while
operators see incoming timeouts and never get validation labels for some
requests. The second rehearsal changes only serving/collection conditions in
one frozen window; both arms run on the same digit specifications. The observed
trade-off is not a claim that this implementation should replace any production
OCR.

## Source and measurement boundary

[UCI Optical Recognition of Handwritten Digits](https://doi.org/10.24432/C50P49),
Alpaydin and Kaynak, CC BY 4.0. UCI reduced normalized bitmaps to 64 block
counts. From the 3,823 original training arrays, 3,063 fit the models and 760
select the challenger threshold by a fixed feature-hash split. Remove identical
arrays across phases. The original 1,797 held-out arrays came from 13 entirely
different writers; writer IDs are not available, so feature-array grouping
does not establish statistical independence by writer. The intervals are
illustrative under the declared grouping assumptions. No personal data or raw
pixel features are in release assets. See [source and modifications](../../switchproof/sample/optdigits/NOTICE.md).

Incumbent: nearest of ten class centroids, confidence = gap between first and
second Euclidean distances / max(second distance,1). Challenger: exact five
nearest examples by Euclidean distance, majority vote (ties use lower digit);
score = top two vote difference / 5. Training arrays and all tie-breaks are
fixed and only the calibration partition selects the score threshold (0.30).
Light/dense uses a training median of 314 active source pixels summed across
the 64 block counts; no test labels define the slices. The official test set
splits deterministically into 958 and 839 arrays by feature hash, in named
windows with fictional dates.

Clean scenario: both models compute predictions on unchanged test inputs;
no artificial service errors. Adverse: first window identical. Second injects
candidate-only timeouts on a deterministic subset, zeroes three feature
columns for some candidate inputs, and delays or withholds adjudication on a
defined subset. **Inference results genuinely come from the trained models;
dates, timing, case failure, label availability and fault injection are
fixtures.** These are counterfactual replays over the same corpus, not two
independent confirmation studies or measurements of model speed.

## Results locked by the design

| Result | Clean replay | Adverse replay |
|---|---:|---:|
| First window: gates passed | 15 of 15 | 15 of 15 |
| Second window attempts | 839 | 839 |
| Timely labels / late / absent | 839 / 0 / 0 | 560 / 168 / 111 |
| Second window challenger service breaches | 0 | 158 recorded simulated timeouts |
| Grouped service risk per 100 (simultaneous bounds) | 0.00 [0.00, 2.17] | 18.83 [11.34, 26.33] |
| Second window gates passed / unresolved / failed | 15 / 0 / 0 | 0 / 7 / 8 |
| Evidence state / manual record | READY FOR CANARY / replay acceptance | HOLD / replay hold |

The service cap was 8 per 100 before either run. In the adverse second window,
wrong automatic actions had an **observed possible range** of 17.88–31.11 per
100 due to unknown labels, with simultaneous bounds 10.49–39.59 against the
cap of 14. Labelled-only accuracy would not represent the missing outcomes.
The tool rejects a manual acceptance on that adverse dossier even if the
first window was good. There is no claim that release in the clean run would
be safe for a different writer or that a canary was deployed.

## Reproduction

The licensed original archive lives only upstream. Download exactly the
version pinned in the reproduction code; the CI/runtime require no download,
because the release includes derived predictions and timings. The checked
archive members and expanded CSV digests are in [reference.json](../../switchproof/sample/optdigits/reference.json).

```sh
curl -fL 'https://archive.ics.uci.edu/static/public/80/optical+recognition+of+handwritten+digits.zip' -o optdigits.zip
python3 studies/optdigits/reproduce.py optdigits.zip --out local/rebuilt
cmp local/rebuilt/reference.json switchproof/sample/optdigits/reference.json
python3 scripts/build.py
python3 scripts/check_docket_cli.py dist/switchproof.pyz
```

To consume the freshly rebuilt data instead of the bundled exports, use the
[operator guide](../../docs/DOCKET-INPUTS.md); initialize from this directory's
`plan.json`, and supply the generated `clean/` or `adverse/` folder as the
working exports. Training and inference need only Python, no vendor model
weights or network after the archive is available.
