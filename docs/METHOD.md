# Decision methodology

## What is measured

One unit is an independently sampled source group. Within each group, representations (for instance translations) carry equal weight. All source groups are then weighted equally. This is a **group-weighted estimand**, not row-weighted traffic when group sizes vary. A slice conditions the analysis on groups represented in that slice; each is again equally weighted. This is not demographic fairness certification.

For model m on one row:

* correct automatic: loss = model fee;
* wrong automatic: loss = model fee + wrong-outcome cost;
* referred: loss = model fee + review cost.

Review cost may include expected residual reviewing errors, latency and labor where these can be translated to the same units. It does not assert reviewers are perfect. The auto-error gate counts only automatically released errors. The independent review-capacity gate prevents a model from winning merely by abstaining.

## Operating point

The incumbent threshold is fixed. On calibration, evaluate only predeclared candidate thresholds. Admit those meeting point-estimate automatic-error and review caps in *all* required populations with sufficient group support. Among feasible candidates minimize global group-weighted cost (equivalently cost delta); break exact ties toward the smaller threshold. If none are operationally feasible, choose the smallest worst cap excess and then lowest cost **for diagnosis, not approval**. Missing calibration support cannot produce a pass. There is no statistical claim on calibration. Only the untouched evaluation split produces a release bound.

## Simultaneous intervals and decisions

For each group compute the challenger automatic error rate, its referral rate, and the **paired** difference of its cost and incumbent cost on the *same rows*. Multiply by 100 to report per-100 units. The error and referral observations lie in [0,100]. If M=max(wrong cost,review cost) and F=challenger fee−baseline fee, the paired cost observation lies in [100(F−M),100(F+M)].

For n≥2 independent source groups with sample variance V (n−1 denominator), bounded in [a,b], use a two-sided empirical Bernstein interval around the group mean with radius:

    sqrt(2 V log(4 K / alpha) / n)  +  7 (b−a) log(4 K / alpha) / (3(n−1)).

K=3×(1+number of declared slices); alpha=1−confidence. [Maurer & Pontil, Theorem 4](https://arxiv.org/abs/0907.3740) supplies a one-sided bound. Apply it to the bounded variable and its negative, allocate alpha/(2K) per tail, and clip to [a,b]. Union bounds do not require the gates to be mutually independent. Unlike a naïve bootstrap, an observed sequence of zero errors does not produce an interval of zero width. On zero or one group, return the full feasible range (and a missing mean on zero). Clustering protects against repeated variants *within* a group, not unknown dependence across groups.

A gate **passes** when the upper bound is ≤ the declared cap, **fails** when the lower bound is > the cap, and is **uncertain** otherwise. Below the support floor, mark the gate **thin** regardless of its estimate. HOLD if a supported gate clearly fails or a supported calibration study has no feasible operating point. MORE_EVIDENCE if support/precision is insufficient with no stronger reason to hold. Only if every condition passes is the answer CANARY.

The sample-planning estimate holds the current mean/variance constant and solves for enough independent groups for the radius to be smaller than the distance to the cap. Missing groups report minimum support only. This is an approximate design aid, **not** sequential validity or a power calculation. Do not repeatedly sample and stop on first passage without a separate sequential design.

## What can invalidate the result

* Nonrepresentative or correlated source groups, near-duplicate prompts, shared annotator biases, drift, or choosing a policy after seeing the holdout.
* Poor or missing gold labels. Both systems need predictions and truth for the **same** cases; complete-case selection may itself be biased.
* Population prevalence and incident severity differ from the study. Point cost sensitivity holds thresholds fixed and has no confidence guarantee. A new policy requires new confirmation evidence.
* Synthetic/model-generated confidence is an ordering score. This tool does not validate probability calibration, answer correctness of free-form language generation, field latency, user satisfaction or online causal impact.
* The intervals can be conservative, particularly with expensive errors or many protected slices. Do not narrow them by deleting a bad slice after looking.
* Switchproof validates file structure and distinct IDs, not the honesty of claimed data or provenance. Verification hashes are not signatures.

We use rejection/coverage ideas studied in [Geifman & El-Yaniv](https://papers.neurips.cc/paper_files/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html). We do **not** implement their neural architecture or report their theoretical guarantee for ours.

## Stronger workflow: lock before opening the holdout

The ordinary Studio/CLI combined-input analysis never selects a threshold on evaluation rows, but it cannot prove when someone saw the holdout. The separate `lock` command accepts **calibration-only** rows and records the model names, chosen threshold and predeclared grid, costs, calibration input digest, and deterministic SHA-256 fingerprints of all case/group IDs. The returned digest identifies that exact file. Record it in your own version control or release record **before** authorizing access to the holdout. The lock file is not a public timestamp, independent signature, or anonymization scheme; use opaque IDs and keep it with your team.

`confirm` accepts only evaluation rows, requires the precommitted digest, rejects changed content and any overlap with calibration IDs, and cannot refit a threshold. The resulting packet identifies this protocol and input chain. Store the lock and evaluation snapshot to replay the packet. If someone has already examined that evaluation set, cryptography cannot make it blind again. Use fresh evidence.
