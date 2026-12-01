# Routing judgment and verification

## Which problems it separates

1. **Capacity.** One actual row equals one attempted ticket. Every automatic
   refusal, declared error and absent receipt is modeled as a human fallback.
   Multiply the count by declared handling minutes in that **team and block**;
   compare against available minutes *after* ordinary work. This is workload
   arithmetic on a fixed set, not throughput, live traffic, staffing
   prediction, repair of misroutes or a queue-wait model. Baseline overload
   is shown separately; relative efficiency cannot clear an overload.
2. **Quality and cost.** Related attempts have a declared source group; average
   rows within a group then weight groups equally. Each automatic wrong route
   costs the same declared amount; each fallback pays the declared review
   cost. Unknown labels give the *same-ticket* possible lower and upper paired
   losses, using already-known actions. Identical routes cancel paired error
   costs even under an unknown label; different routes may go either way.
   Both point possibilities and conservative simultaneous empirical Bernstein
   bounds are reported. This borrows the [original method](SHADOW-METHOD.md),
   allocating uncertainty across five gates for every named fallback
   team and overall. It assumes representative independent groups, not
   random missingness. The union bound does not cover additional post-hoc
   scope selection, policy changes, repeated release decisions or future data.
3. **Incomplete inputs.** The visibly separate reception and adjudication
   gates avoid declaring labels “correct by default.” A confirmed missing
   candidate-results gate stops the assessment; the appropriate action is to
   recover the matched export or collect a fresh one. Unresolved incumbent
   coverage is incomparable evidence, not an indictment of the candidate.
   Labels must come from an independent process; tool output itself can't
   diagnose audit bias or validate the upstream denominator.
4. **Policy approval.** Recommendation is a candidate for human pilot review,
   not authorization. Freeze timestamps are not trusted attestation; disclose
   whether results were inspected and plan reviewed independently. Share read-only
   findings; do not pipe directly into deployment. Fixes or retuned versions
   require their own pinned plan and a fresh representative sample.

## Product tests performed

- Independent read-only review found concurrent-shift ambiguity, misleading
  adjudication action for failed candidate receipts, incremental label merge
  friction, and inability for recipients to check the ZIP without worklists.
  All four were addressed; also added recovery from a saved lock and independent
  pin in a new tab, without requiring the original staff CSV again.
- Reproduced three business states on actual licensed predictions using the
  independent training/test split. Different staffing alone changes the
  decision, while partial outcomes give a visibly wider unknown-error range;
  no conclusions were tuned on those outputs.
- A local genuine Chromium session tested both old workspaces and routing:
  two keyboard activations reach the reference report; checked on desktop
  and narrow width, the Chinese report and zero external requests. The
  user-input test selected the actual minimal files; it rejected a malformed
  model export and stale pin, froze before opening labels, downloaded only an
  aggregate ZIP, and re-opened the work in a new tab with the lock, source
  exports and the previously recorded digest.
- From preprepared inputs, a straightforward browser path requires four file
  selections plus Freeze, then optionally audit selection, Assess, and Read.
  Initial exports, policy choices, and ground-truth work are not included.
  The automated stress path also includes intentional errors, redo and resume;
  its click and time counts are not a human usability study or conversion rate.
- Reproduced [the v1 exact data/manifest](ONE-OFF.md) and 2.0 public docket study;
  preserved code meaning and versioned links. A v1 study cannot be made a v3
  readiness decision without the original attempted routes, fallback desks and
  staff plan. A v2 runtime latency test complements this, not substitutes for it.

## Defined next real adoption test, not completed

Pick a team already planning one custom-router replacement. With permission,
have the team's ops lead apply this to an opaque, preselected historical batch
and independently reconstruct at least the first blocked desk/shift in their
spreadsheet. Collect time from available exports to a decision the owner can
actually use, the reasons for every mismatch, whether a blinded reviewer can
resume without private worklists leaving the team, and whether they elect to
use it on a second change. Success is correct, useful workflow with minimal
extra preprocessing, not clicks on the example or GitHub stars. This release
does not claim actual interviews, sales, commercial rights or ROI.

## Controlled scale check

One local process on macOS 26.2 arm64 with isolated Python 3.14.4 processed
100,000 generated attempts and 94,117 generated audits (15,448,055 total
source CSV bytes). It explicitly retained 2,703 absent candidate receipts.
Preparation took **0.431 s**, reopening the frozen files plus audit, scoring,
and rendering took **0.757 s**, with **218.5 MiB** peak process RSS.
The shared reports were 39,326 bytes before ZIP compression; the two private
worksheets were 106,017 bytes. These are one local run, not guaranteed
throughput, a human completion time, or a conclusion about live data.
The full local browser exercise took about 1.15 s in the automation log
over 17 file selections/button activations including deliberately bad inputs
and a full cross-session resume. It is not evidence of buyer experience.
Repeat at the same scale with `python3 scripts/bench_routing.py`.
