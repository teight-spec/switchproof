# Reference model & data card

**Purpose:** one measured classifier-replacement decision, not a new language model, general assistant or leaderboard result. Policies, uncertainty, failures and deliverable integrity are the subject of the product. [The premeasurement design and cost policy](../../docs/DESIGN.md) precede measured outcomes in repository history.

**Dataset.** Amazon MASSIVE **1.0** (the 51-language release, not the later 1.1 expansion), selected en-US, fr-FR, zh-CN. Source archive [provided by Amazon](https://github.com/alexa/massive#accessing-and-processing-the-data). Data and derived rows [CC BY 4.0; changes and attribution](../../switchproof/sample/NOTICE.md). [MASSIVE paper](https://arxiv.org/abs/2204.08582) and [SLURP paper](https://aclanthology.org/2020.emnlp-main.588/). Only the versioned prediction table and hashes are shipped. No raw utterances, annotator identifiers, third-party code, pretrained weights, or customer data are included.

**Models.** Two sparse supervised averaged multiclass perceptrons per locale, original implementation in this directory. Both use NFKC casefolding; Han characters are individual tokens, other alphanumeric stretches form tokens. Incumbent Wordline uses unigrams and intercept with two deterministic shuffled epochs. Challenger Patchline adds token bigrams and character trigrams with four epochs. No slot annotations or gold metadata enter inference. Score = normalized top-vs-second class margin / (2 + normalized margin), where normalization divides by sqrt(number of active features). It is not a calibrated probability. Model comparisons confound feature set and compute/epochs, so they do not establish which change causes an improvement.

**Splitting and deduplication.** Preserve the official train/dev/test partition. Training includes all source groups. For calibration/test, reject an entire translated triplet if any locale's normalized text is empty or duplicates prior retained content in that locale (including earlier partitions); prefer lower numeric source ID within a split. No label or predicted quality is involved in selection. Some paraphrases and cross-group dependencies can remain. The 11,514 training groups × three locales yield 34,542 training rows; of 2,033 official dev groups 1,816 remain; of 2,974 official test groups 2,605 remain. Delivered predictions: 13,263 rows across the two post-training partitions. Group-counted inference is not a claim that all source contexts are independent in the world.

**Rebuild from raw data.** Python 3.10+, no third-party libraries. Only the original data download needs network. The archive is ~38 MiB; it stays outside the repository. Reproduction rejects an archive with a different digest and reads named members without extracting the archive tree.

```sh
curl -fL https://amazon-massive-nlu-dataset.s3.amazonaws.com/amazon-massive-dataset-1.0.tar.gz -o /tmp/massive-1.0.tar.gz
python3 studies/massive/reproduce.py /tmp/massive-1.0.tar.gz --out local/rebuilt
python3 -m switchproof run --policy switchproof/sample/policy.json --data local/rebuilt/paired.csv.gz --out local/packet
python3 scripts/check_reference.py local/packet
```

The expanded predictions SHA-256 is `0fc1a45f06e433918d1c3850df56b91885fa5beb4f886253ad1bedd027ff21ae`. [Provenance](../../switchproof/sample/provenance.json) records the upstream archive and per-locale source checksums, independent group counts, seed and prediction digest. Files with different gzip headers can still have identical expanded CSV.

**Known limitations.** All three locales parallel the same set of voice-assistant intents. This is offline text classification, not speech understanding on real audio or an agent that takes actions. The cross-language mix and cost schedule are design choices, not production traffic or measured finances. English/French/Chinese do not establish broad multilingual fairness. Performance varies by locale and class; the generated brief includes the largest introduced mistakes. The single study cannot establish user outcomes in deployment.
