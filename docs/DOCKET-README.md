# Switchproof 2.0 · Release docket

[简体中文](DOCKET-README.zh-CN.md) · [Operator guide](DOCKET-INPUTS.md) · [Method](SHADOW-METHOD.md) · [Validation record](DOCKET-VALIDATION.md)

**Should a team let this classifier handle real requests?** Keep a reviewable record
from frozen routing policy through fixed paired shadow windows to one manual decision.
Count the missing responses before looking at labels. Refuse to declare victory
on complete cases alone. Do not move the model threshold after seeing a holdout.

### Run locally

Download [switchproof.pyz](https://github.com/teight-spec/switchproof/releases/latest/download/switchproof.pyz).
Requires Python 3.10+, no package installation, account or API key.

```sh
python3 switchproof.pyz studio
```

Windows: `py -3 switchproof.pyz studio`. Checkout: `python3 -m switchproof studio`.
The Studio opens locally; in 3.0 choose **Shadow docket** to enter this workspace. Open the adverse or clean rehearsal, or open a docket
ZIP and provide independently recorded plan and head digests. Use **One-off comparison**
for v1 workflows. All computation and file inspection run locally.

Want to read without Python? Unzip the
[reference decisions](https://github.com/teight-spec/switchproof/releases/latest/download/shadow-replays.zip).
Open `adverse/review.html` or `adverse/review.zh.html`.

![Adverse replay on paired attempts, marked replay only, with the service failure that stopped promotion.](assets/docket-adverse.png)

## The workflow

| Stage | What the team brings | What cannot silently disappear |
|---|---|---|
| Freeze | Model revisions, owner role, a calibration-only export, guardrails, and fixed UTC windows | The score threshold and outcome cutoffs are bound to a pinned plan. |
| Capture | One roster of attempts and the two response logs, or an already paired export | A missing receipt stays in the denominator. Status and response time aren't confused. |
| Close | The exact capture and delayed outcome labels | Unobserved truth contributes explicit lower/upper outcomes, not a favourable point estimate. |
| Decide | Every planned gate and the accountable role’s next move | One failed window can block the release. Readiness is not a human acceptance or deployment. |
| Verify | The independently pinned head and original analysis exports | A changed or truncated history is rejected; exact replay checks the arithmetic. |

Use the [operator guide](DOCKET-INPUTS.md) for clipboard-ready CLI commands,
CSV contracts, and handling another team’s dossier. This is a release decision aid,
not a model registry, metrics store, classifier training platform or deployment system.

## A result that changes the decision

An actual trained digit comparator ran on 1,797 public UCI test arrays.
The clean and adverse scenarios share the same first 958 attempts and
predeclared conditions. The second adverse window of 839 adds deliberately
simulated service and adjudication failures and a candidate input fault:

- **158** attempts timed out; the group-weighted service interval was
  **11.34–26.33 per 100** against an **8** per 100 cap.
- **560** labels were timely, **168** late, and **111** absent. The product
  leaves the wrong-automatic and cost conclusions unresolved rather than
  extrapolating from the successful outcomes.
- The same frozen policy allowed a **limited-canary acceptance record in the
  clean rehearsal**, and rejected one in the adverse rehearsal. Neither
  ran a live deployment. Writer dependence and all simulated variables are
  disclosed in the [study card](../studies/optdigits/README.md).

## Compatibility and responsibility

[Version 1 workflows](ONE-OFF.md) remain available and reproduce v1 receipts;
new shadow history requires original attempts and labels. Digests are not user
authentication, calibrated labels, or proof of live traffic. To rely on Switchproof
in a production team, verify the export pipeline, assign a real release owner,
exercise the rollback process elsewhere, and run a fresh representative study.

```sh
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 scripts/check_docket_cli.py dist/switchproof.pyz
```

[Design choices and evidence](DOCKET-DESIGN.md) · [Project rights](../RIGHTS.md) · [UCI attribution](../switchproof/sample/optdigits/NOTICE.md) · [MASSIVE attribution](../switchproof/sample/NOTICE.md)
