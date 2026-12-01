# Data and changes

MASSIVE 1.0 copyright Amazon.com, Inc. or its affiliates. The dataset and this
derived paired prediction CSV are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
See LICENSE-CC-BY-4.0.txt for the original license. The project is not affiliated
with Amazon, OpenAI, Anthropic or the authors.

MASSIVE localizes English text from SLURP. Sources: [official release, archive and notice](https://github.com/alexa/massive);
[FitzGerald et al., MASSIVE](https://arxiv.org/abs/2204.08582);
[Bastianelli et al., SLURP](https://aclanthology.org/2020.emnlp-main.588/).
The notice in the upstream repository also credits SLURP, licensed CC BY 4.0.

Changes by Switchproof: chose English (US), French (France), Chinese (mainland);
grouped translated cases by original utterance; excluded evaluation and calibration
groups with exact normalized text overlap; trained two supervised classifiers;
exported only dataset source IDs, locale, intent labels, predicted labels and
ranking scores. No spoken audio, utterance, worker metadata, real user logs or
third-party model weights are included. Source IDs identify benchmark utterances,
not individuals. The example policy is illustrative, not a real organization's budget.
