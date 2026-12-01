"""Four fictional referrals; compare exact CLI shift evidence, not model accuracy."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import sys

POLICY = {
    "version": 3,
    "study": "Fictional cross-shift timing",
    "owner_role": "Support Ops",
    "origin": "rehearsal",
    "incumbent": {"version": "before", "min_score": 0.5},
    "candidate": {"version": "after", "min_score": 0.5},
    "routes": ["cards", "transfers"],
    "risk": {
        "wrong_per_100": 100,
        "extra_cost_per_100": 100,
        "missing_label_per_100": 100,
        "missing_result_per_100": 100,
        "minimum_groups": 2,
        "confidence": 0.95,
    },
    "cost": {"wrong_route": 1, "review": 0.1, "unit": "fictional units"},
}


def check(artifact, before=False):
    with TemporaryDirectory(prefix="switchproof-shift-") as directory:
        here = Path(directory)

        def run(*args, exit_code=0):
            result = subprocess.run(
                [sys.executable, "-I", str(artifact), "routing", *map(str, args)],
                cwd=here,
                capture_output=True,
                encoding="utf-8",
            )
            assert result.returncode == exit_code, (args, result)
            return result

        def write(filename, text):
            p = here / filename
            p.write_bytes(text.encode())
            return p

        def stamps(field, times):
            return f"ID,{field}\n" + "".join(
                f"case-{i},2026-06-01T{t}Z\n" for i, t in enumerate(times, 1)
            )

        creation = write(
            "creation.csv",
            stamps("Created at", ["08:30:00", "09:00:00", "11:00:00", "12:01:00"]),
        )
        event = write(
            "agreed-event.csv",
            stamps(
                "Workload event UTC", ["11:59:59", "12:00:00", "12:05:00", "13:00:00"]
            ),
        )
        schedule = write(
            "slots.csv",
            "block,review_team,start_utc,end_utc\n"
            "early,desk,2026-06-01T08:00:00Z,2026-06-01T12:00:00Z\n"
            "late,desk,2026-06-01T12:00:00Z,2026-06-01T16:00:00Z\n",
        )
        staff = write(
            "staff.csv",
            "block,review_team,available_minutes,minutes_per_review\nearly,desk,6,2\nlate,desk,4,2\n",
        )
        policy = write("policy.json", json.dumps(POLICY))
        ledger = [
            write(
                v + ".csv",
                "ticket_id,model_version,decision,route\n"
                + "".join(f"case-{i},{v},review,\n" for i in range(1, 5)),
            )
            for v in ("before", "after")
        ]
        audit = write(
            "audit.csv",
            "ticket_id,audited_route\n"
            + "".join(f"case-{i},cards\n" for i in range(1, 5)),
        )
        manual = write(
            "manual-roster.csv",
            "ticket_id,group_id,block,review_team\n"
            + "".join(
                f"case-{i},case-{i},{'early' if i == 1 else 'late'},desk\n"
                for i in range(1, 5)
            ),
        )

        adapt = run(
            "adapt", "--export", creation, "--schedule", schedule, "--out", "proxy"
        )
        if not before:
            assert "intake only" in adapt.stderr and "not a routing" in adapt.stderr
        run(
            "adapt",
            "--export",
            event,
            "--schedule",
            schedule,
            "--out",
            "unacknowledged",
            exit_code=1,
        )
        if before:
            run(
                "adapt",
                "--time-basis",
                "workload-event",
                "--export",
                event,
                "--schedule",
                schedule,
                "--out",
                "event-adapted",
                exit_code=1,
            )
            target = manual
        else:
            run(
                "adapt",
                "--time-basis",
                "workload-event",
                "--export",
                creation,
                "--schedule",
                schedule,
                "--out",
                "bad-mode",
                exit_code=1,
            )
            run(
                "adapt",
                "--time-basis",
                "workload-event",
                "--export",
                event,
                "--schedule",
                schedule,
                "--out",
                "event-adapted",
            )
            target = here / "event-adapted/tickets.csv"
            basis = json.loads((target.parent / "adapter.json").read_bytes())
            assert basis["time_basis"] == "workload-event"
            assert basis["roster_sha256"] == sha256(target.read_bytes()).hexdigest()
            assert basis["inputs"]["tickets"] == sha256(event.read_bytes()).hexdigest()
            assert target.read_bytes() == manual.read_bytes()

        def review(label, tickets):
            inputs = (
                "--tickets",
                tickets,
                "--incumbent",
                ledger[0],
                "--candidate",
                ledger[1],
            )
            lock = here / (label + ".lock")
            pin = run(
                "prepare",
                *inputs,
                "--policy",
                policy,
                "--staffing",
                staff,
                "--out",
                lock,
            ).stdout.strip()
            dest = here / (label + "-report")
            args = (*inputs, "--lock", lock, "--expect", pin, "--audit", audit)
            run("assess", *args, "--out", dest, "--ci", exit_code=3)
            run("verify", *args, "--packet", dest)
            return json.loads((dest / "decision.json").read_bytes())

        proxy = review("proxy", here / "proxy/tickets.csv")
        actual = review("attempt", target)

        def loads(d):
            return {
                x["block"]: [
                    x[k]
                    for k in (
                        "candidate_reviews",
                        "candidate_minutes",
                        "net_minutes",
                        "candidate_excess_minutes",
                    )
                ]
                for x in d["load"]
            }

        p, a = loads(proxy), loads(actual)
        assert proxy["decision"] == "PILOT_REVIEW" and p == {
            "early": [3, 6, 6, 0],
            "late": [1, 2, 4, 0],
        }, proxy
        assert actual["decision"] == "STOP_CAPACITY" and a == {
            "early": [1, 2, 6, 0],
            "late": [3, 6, 4, 2],
        }, actual
        for k in ("support", "model_actions", "gates", "wrong_counts"):
            assert proxy[k] == actual[k], k
        return {
            "fixture": "four fictional referrals, generous rehearsal thresholds, no actual deployment decision",
            "per_shift_columns": [
                "candidate_referrals",
                "required_minutes",
                "net_minutes",
                "excess_minutes",
            ],
            "creation_proxy": {"shifts": p, "rehearsal_state": proxy["decision"]},
            "agreed_event": {"shifts": a, "rehearsal_state": actual["decision"]},
            "agreed_event_input": "manual block assignment (no schema support)"
            if before
            else "explicit canonical UTC event projection",
            "audit_and_model_evidence_equal": True,
        }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path, help="built zipapp, not source CLI")
    parser.add_argument(
        "--before",
        action="store_true",
        help="test the pre-improvement app with manual event roster",
    )
    a = parser.parse_args()
    print(json.dumps(check(a.app.resolve(), a.before), indent=2))
