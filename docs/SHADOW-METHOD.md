# Staged evidence methodology

Continuing from the [v1 estimator](METHOD.md), a docket keeps attempted
requests in the denominator. There are five explicit caps: wrong automatic
actions, referrals, the group-paired cost increment, unusable serving results,
and missing adjudication at cutoff. It checks every declared population in
each preplanned window. Phases are **capture without truth**, **close at planned
cutoff**, then **a separate recorded owner disposition**. Captured windows
have serving observations only, not quality verdicts.

## Same missing truth on both sides

Given registered incumbent action A and challenger B and adjudication cutoff,
both act on the same case. An action is an automatically emitted class or a
referral. If truth is unknown and the models predicted the same class,
the wrong-action cost cancels in their paired difference, even though either
could be wrong. If they emit different classes it ranges from −wrong_cost to
+wrong_cost. With only one automatically acting, calculate the pair's minimum
and maximum loss using the remaining known review cost. The fixed serving-fee
difference applies in every case. Count unknown truth separately even if its
paired effect is known.

Group repeated cases before estimating rates. Let lower/upper per-group outcomes
include all possible missing labels. Bound the population mean below using the
lower observations, above using the upper observations. Use finite-sample
empirical Bernstein bounds on the range, with each tail allocated
alpha / [2 × windows × (1+protected slices) × 5] in the predeclared family.
This is conservative, may have wide intervals, and assumes groups are
independently and representatively drawn for each window and scope. It does not
require missing-at-random, nor pretend post-cutoff labels are observed on time.
The observed range alone is a partial identification region, not a confidence
interval: the report shows both.

For service, a prediction received past the deadline, explicit timeout/error, or
missing result all mean “not safe to automatically act here.” They do **not**
all mean the model timed out. The product distinguishes them in the timeline.
Latency is the supplied elapsed time, not an independent benchmark. Referred
outcomes use an assumed consequence cost; the software does not measure human
review accuracy or queue load after a real launch.

## Audit and decision

A passed checkpoint clears the upper bound, a failed checkpoint has the lower
bound above the cap, and a thin or unresolved one cannot be used to approve. All
windows must pass and all observed scopes must have been declared. A clear
violation can block even with further preplanned windows outstanding. A
precommitted `hold` or `request-new-evidence` is a terminal human record, even
if the computed evidence later would have passed. No rollback or promotion
appears as having been executed.

A total variation diagnostic compares the distribution of recorded slice
prevalences in capture with the frozen calibration mixture. It is directional,
not a test of covariate, label or concept shift. A new scope blocks approval;
a high TV value alone does not. Reslicing, manual exclusions, repeated analysis
after inspecting outcomes, correlated groups, omitted requests, and changed
serving deadlines can invalidate the result. Collect fresh evidence after
changing the plan. No sequential guarantees apply outside the fixed windows.

The root anchor binds the calibration digest and candidate threshold to the
plan; every immutable event binds sequence, preceding digest and inputs. A
pinned head detects changed or missing tails. Only replay checks that the
original inputs produce the recorded values. A mutable archive (even with a
matching internally generated checksum) cannot attest its own truth. Do not
interpret a supplied owner role as authentication or accept a digest embedded
in an archive as independently trusted. Large-scale adoption still requires
authenticated export capture, labeling coverage and quality controls, an
independent release record, and operational owner feedback.
