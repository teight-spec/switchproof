"""Matched intake checks via packaged CLI and an independent, roster-first SQLite query."""

from argparse import ArgumentParser
from contextlib import closing
import csv
import gzip
import hashlib
from io import StringIO
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ROLES = ("policy", "staffing", "tickets", "incumbent", "candidate")
MODES = ("auto", "review", "error", "absent")
V3_SHA256 = "fbb34bbc727bf75e487f43e794590f2c4b734e2db4ba7e1271b65a798713b713"


def blob(path):
    raw = path.read_bytes()
    return gzip.decompress(raw) if path.suffix == ".gz" else raw


def decoded(path):
    return csv.reader(StringIO(blob(path).decode(), newline=""))


def records(path):
    data = decoded(path)
    next(data)
    return list(data)


def write_csv(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    return path


def cli(app, *args, want=0):
    p = subprocess.run(
        [sys.executable, str(app), "routing", *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert p.returncode == want, (args, p.returncode, p.stdout, p.stderr)
    return p.stdout if want == 0 or p.stdout else p.stderr


def opts(paths):
    return [part for role in ROLES for part in ("--" + role, paths[role])]


def defects(work, valid):
    damaged = valid.copy()
    for k in ROLES[1:]:
        p = work / ("corrupt-" + k + ".csv")
        head, *data = blob(valid[k]).splitlines()
        if k == "staffing":
            head += b",unused_projection"
        if k in ("tickets", "candidate"):
            data.insert(1, data[0])
        if k == "incumbent":
            data[0] = data[0].replace(b"word-route-v1", b"superseded-version")
        p.write_bytes(b"\n".join((head, *data)) + b"\n")
        damaged[k] = p
    return damaged


def sparse_fixtures(work, valid):
    """Licensed projected inputs; made-up gaps and errors, not customer receipts."""
    data = records(valid["tickets"])
    before = {r[0]: r for r in records(valid["incumbent"])}
    after = {r[0]: r for r in records(valid["candidate"])}
    missing = valid.copy()
    a, b = [], []
    for index, (key, _, block, team) in enumerate(data):
        lane = index % 40
        if lane not in (0, 1, 2):
            a.append([key, before[key][1], "error", ""] if lane == 5 else before[key])
        if lane not in (0, 3, 4):
            _, version, route, score = after[key]
            if lane == 6 or (block == "Peak" and team == "specialists"):
                b.append([key, version, "error", ""])
            elif float(score) >= 0.70:
                b.append([key, version, "auto", route])
            else:
                b.append([key, version, "review", ""])
    for name, rows in (("incumbent", a), ("candidate", b)):
        missing[name] = write_csv(
            work / (name + "-sparse.csv"),
            ("ticket_id", "model_version", "decision", "route"),
            rows,
        )
    return missing


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE staff (
  block TEXT, team TEXT, available INT NOT NULL, minutes INT NOT NULL,
  PRIMARY KEY(block, team));
CREATE TABLE roster (
  id TEXT PRIMARY KEY, g TEXT, block TEXT, team TEXT,
  FOREIGN KEY (block, team) REFERENCES staff(block, team));
CREATE TABLE inc (
  id TEXT PRIMARY KEY REFERENCES roster(id), version TEXT, state TEXT, route TEXT);
CREATE TABLE cand (
  id TEXT PRIMARY KEY REFERENCES roster(id), version TEXT, state TEXT, route TEXT);
CREATE TABLE audit (id TEXT PRIMARY KEY REFERENCES roster(id), route TEXT);
CREATE VIEW paired AS
SELECT r.*, a.id IS NOT NULL AS got_a, b.id IS NOT NULL AS got_b,
       COALESCE(a.state,'absent') AS mode_a, COALESCE(b.state,'absent') AS mode_b,
       a.route AS route_a, b.route AS route_b, NULLIF(y.route,'') AS gold
FROM roster r LEFT JOIN inc a USING (id) LEFT JOIN cand b USING (id) LEFT JOIN audit y USING (id);
"""


def sql_comparator(f, labels):
    # Model versions and audited scope are fixed by the experiment. This SQL
    # baseline checks key uniqueness / FK joins and core decision inputs, not
    # the whole Python policy, confidence or attestation workflow.
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        for table, source, placeholders in (
            ("staff", f["staffing"], "?,?,?,?"),
            ("roster", f["tickets"], "?,?,?,?"),
            ("inc", f["incumbent"], "?,?,?,?"),
            ("cand", f["candidate"], "?,?,?,?"),
            ("audit", labels, "?,?"),
        ):
            db.executemany(
                f"INSERT INTO {table} VALUES ({placeholders})", records(source)
            )
        n, usable = db.execute("""
          SELECT COUNT(*), SUM(mode_a IN ('auto','review') AND mode_b IN ('auto','review'))
          FROM paired
        """).fetchone()
        overlap = dict.fromkeys(
            ("both", "incumbent_only", "candidate_only", "neither"), 0
        )
        pair_name = (("neither", "candidate_only"), ("incumbent_only", "both"))
        for x, y, count in db.execute(
            "SELECT got_a,got_b,COUNT(*) FROM paired GROUP BY 1,2"
        ):
            overlap[pair_name[x][y]] = count
        arms, wrong = {}, {}
        for arm, short in (("incumbent", "a"), ("candidate", "b")):
            arms[arm] = dict.fromkeys(MODES, 0) | dict(
                db.execute(f"SELECT mode_{short},COUNT(*) FROM paired GROUP BY 1")
            )
            confirmed, unresolved = db.execute(f"""
                SELECT SUM(mode_{short}='auto' AND gold IS NOT NULL AND route_{short}!=gold),
                       SUM(mode_{short}='auto' AND gold IS NULL)
                FROM paired
            """).fetchone()
            wrong[arm] = {
                "confirmed": confirmed,
                "possible_max": confirmed + unresolved,
            }
        rows = db.execute("""
          SELECT p.block,p.team,COUNT(*) AS n,
            SUM(mode_a IN ('absent','error')) AS aa, SUM(mode_b IN ('absent','error')) AS bb,
            SUM(mode_a!='auto') * s.minutes, SUM(mode_b!='auto') * s.minutes, s.available
          FROM paired p JOIN staff s USING(block,team) GROUP BY p.block,p.team
          ORDER BY bb DESC,p.block,p.team
        """).fetchall()
        block, team, attempts, aa, bb, *_ = rows[0]
        n_groups, repeated, largest = db.execute("""
          SELECT COUNT(*), SUM(n > 1), MAX(n) FROM
          (SELECT COUNT(*) AS n FROM roster GROUP BY g)
        """).fetchone()
        return {
            "attempted": n,
            "roster_groups": {"declared": n_groups, "with_multiple_tickets": repeated,
                              "largest_ticket_count": largest},
            "receipt_overlap": overlap,
            "both_usable": usable,
            "arms": arms,
            "largest_candidate_gap": (
                {
                    "block": block,
                    "review_team": team,
                    "attempted": attempts,
                    "incumbent_unavailable": aa,
                    "candidate_unavailable": bb,
                }
                if bb
                else None
            ),
        }, {
            "wrong_counts": wrong,
            "unknown": db.execute(
                "SELECT COUNT(*) FROM paired WHERE gold IS NULL"
            ).fetchone()[0],
            "loads": {(row[0], row[1]): row[-3:] for row in rows},
        }


def verify(app, old=None):
    if old:
        assert hashlib.sha256(old.read_bytes()).hexdigest() == V3_SHA256, (
            "use the exact published v3.0.0 package"
        )
    with TemporaryDirectory(prefix="switchproof-intake-") as temp:
        work = Path(temp)
        inputs = work / "inputs"
        cli(app, "inputs", "--out", inputs)
        valid = dict(
            zip(
                ROLES,
                (
                    inputs / f
                    for f in (
                        "policy.json",
                        "staffing-normal.csv",
                        "tickets.csv.gz",
                        "incumbent.csv.gz",
                        "candidate.csv.gz",
                    )
                ),
            )
        )
        initial = defects(work, valid)
        finding = json.loads(cli(app, "preflight", "--json", *opts(initial), want=1))
        assert finding["status"] == "FIX_INPUTS" and "coverage" not in finding
        assert [
            role for role in ROLES if finding["sources"][role]["state"] == "invalid"
        ] == list(ROLES[1:]), finding
        new_lock = work / "original.compat.lock"
        lock_pin = cli(app, "prepare", *opts(valid), "--out", new_lock).strip()
        if old:
            current = initial.copy()
            old_lock = work / "v3.compat.lock"
            for role, text in zip(
                ROLES[1:],
                (
                    "CSV header must be",
                    "duplicate attempted ticket ID",
                    "model version differs",
                    "duplicate result",
                ),
            ):
                error = cli(old, "prepare", *opts(current), "--out", old_lock, want=1)
                assert text in error and not old_lock.exists(), error
                # Repair only the first source whose error is reported in this scripted oracle.
                current[role] = valid[role]
            assert (
                cli(old, "prepare", *opts(current), "--out", old_lock).strip()
                == lock_pin
            )
            assert old_lock.read_bytes() == new_lock.read_bytes()

        files = sparse_fixtures(work, valid)
        preview = json.loads(cli(app, "preflight", "--json", *opts(files)))
        assert preview["status"] == "READY_TO_FREEZE"
        labels = inputs / "partial-audits.csv.gz"
        sql, metrics = sql_comparator(files, labels)
        assert preview["coverage"] == sql, (preview, sql)
        assert sql["receipt_overlap"] == {
            "both": 1658,
            "incumbent_only": 96,
            "candidate_only": 96,
            "neither": 48,
        }
        docs = work / "confirmed"
        p = work / "sparse.lock"
        pin = cli(app, "prepare", *opts(files), "--out", p).strip()
        assert pin == preview["draft_lock_sha256"]
        cli(
            app,
            "assess",
            "--lock",
            p,
            "--expect",
            pin,
            *[part for k in ROLES[2:] for part in ("--" + k, files[k])],
            "--audit",
            labels,
            "--out",
            docs,
        )
        verified = json.loads((docs / "decision.json").read_bytes())
        assert verified["support"]["unknown"] == metrics["unknown"]
        assert verified["wrong_counts"] == {
            "baseline": metrics["wrong_counts"]["incumbent"],
            "candidate": metrics["wrong_counts"]["candidate"],
        }
        assert {
            (x["block"], x["team"]): (
                x["baseline_minutes"],
                x["candidate_minutes"],
                x["net_minutes"],
            )
            for x in verified["load"]
        } == metrics["loads"]
        return {
            "dataset": "BANKING77-derived opaque routing rehearsal plus fabricated collection faults",
            "faulty_sources": list(ROLES[1:]),
            "published_v3_failed_single_source_diagnostics": 4 if old else "not run",
            "new_diagnostic_requests": 1,
            "repairs_still_required_in_either_workflow": 4,
            "old_and_new_lock_bytes_match": True if old else "not run",
            "joint_coverage_matches_keyed_SQL": sql,
            "sql_parity_confirmed_misroutes_uncertainty_and_shift_minutes": True,
            "matched_unknown_labels": metrics["unknown"],
            "sparse_rehearsal_decision": verified["decision"],
            "operator_completion_time_measured": False,
        }


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument(
        "--compare-v3", type=Path, help="separately downloaded public v3.0.0 zipapp"
    )
    options = parser.parse_args()
    print(json.dumps(verify(options.app.resolve(), options.compare_v3), indent=2))
