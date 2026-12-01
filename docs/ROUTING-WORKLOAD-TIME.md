# What time decides the review shift?

The capacity calculation uses the attempt roster's `block,review_team` and
that block's **net** spare minutes. The assessor does not receive timestamps.
The adapter derives `block` by locating a UTC timestamp in a supplied
start-inclusive/end-exclusive slot **within the declared fallback desk**.
It then writes the block and drops the timestamp. Missing or failed routing
outputs still count as fallback reviews in that assigned block.

[Zendesk's CSV export reference](https://support.zendesk.com/hc/en-us/articles/4408886165402-Exporting-ticket-user-or-organization-data-from-your-account)
distinguishes original creation, latest assignment and first agent assignment.
[Its routing documentation](https://support.zendesk.com/hc/en-us/articles/4409149119514-About-omnichannel-routing)
also describes eligibility, queue insertion and offering work to an agent.
None of those fields can be treated as your review-arrival event without a
business definition and source check. Do not import an actual vendor dump.

## Reproduced on existing main and published v3.1

Both policies refer the same four fictional attempts to the same human desk.
Each referral costs two minutes. Give early/late blocks 6/4 net minutes:

| Roster basis | Early | Late | Tested capacity outcome |
| --- | --- | --- | --- |
| Original creation timestamp through old adapter | 3 referrals, 6/6 minutes | 1 referral, 2/4 minutes | Fits on the creation proxy |
| Same attempts assigned by agreed workload event | 1 referral, 2/6 minutes | 3 referrals, 6/4 minutes | Stops: 2-minute late shortfall |

The pre-existing assessor gives the correct second result when fed a
hand-assigned roster; the wrong time enters only through preparation. The
same audits, prediction actions, uncertainty gates and error counts are
unchanged. Loose gates in this tiny rehearsal expose the flip from the
apparent pilot-review state to a capacity hold; neither is live evidence.

## Acceptance boundary

Keep old roster/adapter JSON bytes and all v1–v3.1 locks and reports exactly
reproducible. Add only an explicit, narrow UTC event projection, reusing the
same schedule and roster. An event on the boundary belongs to the next
shift; an uncovered time, undeclared desk, or unexpected column fails rather
than being guessed. `Created at` still works for old workflows with a warning;
its fit is intake-only, not evidence the staffed review shift will fit.

Current Studio and the source receiver should state the block assumption.
Those live notices can improve interpretation without mutating archived
briefs. An older archived caption referring to recorded arrivals is only true
when the supplied blocks were assigned from the appropriate event. This
narrow change does not authenticate source timestamps, put event times into
the public brief, or introduce timing/queue simulation into the audit model.

The fixture can be replayed offline with Python: run
`python3 scripts/check_workload_time.py /path/to/old/switchproof.pyz --before`
for a previously shipped v3.1 package, then run the same script against the
candidate zipapp **without** `--before` to use the explicit projection.

The explicit projection now produces a byte-for-byte match to the hand-assigned
workload roster in this fixture, including the exact noon boundary. The legacy
projection still produces the same early/late split and emits an intake-only
warning. No dependencies were added: UTC validation, schedule bounds, allocation
and the frozen roster schema reuse the existing code. The source UI's note is
readable before freezing and on receipt inspection; it does not attest which
event was used for a previously prepared roster.
