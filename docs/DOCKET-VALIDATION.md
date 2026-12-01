# 2.0 validation record

The shipped design uses a purposefully constrained offline workflow. It
does not claim product-market fit, hiring impact, statistical certainty on
production data, identity proof, SLO, security certification, or automatically
controlled rollout. A real release team still needs to prove completeness of
its export, ground-truth quality, human-review capacity, trustworthy external
pin storage and deployment ownership. Use a small observed workflow pilot
before linking it to a real release decision.

## Iterations

1. **End-to-end baseline:** source studies and a premeasurement policy, staged
   attempted-traffic capture and delayed adjudication. Ran actual classifiers
   on two scenarios and falsified the idea that a good first window suffices.
2. **Integration and scale:** roster-first pairing preserves missing receipts
   instead of inventing timeouts. Added bounded streaming group moments and
   direct accumulation when every source group has one row.
3. **Independent review:** enumerated 432 unknown-truth cases independently.
   Corrected effectively impossible prospective schedules, post-cutoff seals,
   and misleading evidence headlines after an owner hold. Distinguished
   writer dependence, fresh sample size, licensed derivative attribution
   and exactly which exports replay checks.
4. **Usability:** real Chromium with an isolated profile; keyboard activation
   of the replay and report navigation, imported actual receipt ZIPs with
   correct and stale pins, checked both decision paths, mobile width, English
   and Chinese reports, and observed no external requests or JavaScript errors.

## Scale check, not a production benchmark

One synthetic 100,000-row window with 100,000 declared source groups on
macOS 26.2 arm64 / Python 3.14.4. The 760-row calibration was the reference
fixture. Timing includes local file reading/writing and Python parsing.
The second window was not collected, so the honest result was WAITING.
Both runs used the same generated inputs and are single observed runs,
not a throughput or memory guarantee.

| Step | Initial implementation | Group-optimized |
|---|---:|---:|
| Capture | 0.844 s | 0.825 s |
| Close and score | 1.098 s | 1.000 s |
| Verify chain | 0.096 s | 0.098 s |
| Replay originals | 1.815 s | 1.630 s |
| Peak resident memory for full process | 473.4 MiB | 416.5 MiB |

The expanded attempt CSV was 11,461,620 bytes; the ledger was 14,920,901 bytes
when closed. Maximum-size multi-window archives can be larger and may
require CLI review; this run does not validate memory on every maximum-size
docket or on other machines. Reproduce with
`python3 scripts/bench_docket.py --attempts 100000`.

## Compatibility and release proof

`run`, `example`, `lock`, `confirm`, and `verify` retain the v1 inputs and
v1 receipt generation. Studio still includes **One-off comparison**. An
old report cannot be “upgraded” into verified shadow history: absent requests,
serving status and as-of labels cannot be recovered from the old study. Open a
fresh docket when those are needed. Version 1.0.0 and its downloads remain
untouched. The CI matrix reruns v1 and v2 on Linux, macOS and Windows, including
the built .pyz in isolated Python mode. Studio checks are local real-browser
checks, not certification across every browser nor a use study with operators.
