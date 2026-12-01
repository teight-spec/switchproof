"""Checksum-pinned training and reference inputs; never writes ticket text or identifiers."""

from __future__ import annotations
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
from io import StringIO
import json
from math import log
from pathlib import Path
import re
import unicodedata

REV = "57ec275d8078af65b7731c2a98be812d844a6d6b"
HASH = {
    "train.csv": "b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b",
    "test.csv": "d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d",
    "categories.json": "53261da888122daf2d120d925458631d9619e15d82e56052e7a42e535ce32b63",
}
EMAIL = re.compile(r"[@]|https?://|www\.|\d[\d .()+-]{6,}\d", re.IGNORECASE)
TOKEN = re.compile(r"[a-z]+")


def source(raw, mapping, seen):
    csvfile = csv.DictReader(StringIO(raw.decode("utf-8")))
    if csvfile.fieldnames != ["text", "category"]:
        raise ValueError("unexpected BANKING77 benchmark format")
    out = []
    n = dupe = guard = 0
    for i, r in enumerate(csvfile):
        label = mapping.get(r["category"])
        if not label:
            continue
        n += 1
        if EMAIL.search(r["text"]):
            guard += 1
            continue
        toks = tuple(TOKEN.findall(unicodedata.normalize("NFKC", r["text"]).casefold()))
        text = " ".join(toks)
        if text in seen or not text:
            dupe += 1
            continue
        seen.add(text)
        out.append((i, toks, label))
    return out, {
        "chosen_before_checks": n,
        "retained": len(out),
        "duplicates": dupe,
        "contact_pattern_filter": guard,
    }


def features(toks, rich):
    out = ["w:" + s for s in toks]
    if rich:
        letters = "^" + "_".join(toks) + "$"
        out += ["g:" + letters[i : i + 3] for i in range(len(letters) - 2)]
        out += ["p:" + a + "_" + b for a, b in zip(toks, toks[1:])]
    return sorted(set(out))


class Classifier:
    """Smoothed multinomial scores over presence features, no external model."""

    def __init__(self, data, rich):
        self.rich = rich
        self.count = Counter(y for _, _, y in data)
        self.model = {key: Counter() for key in self.count}
        total_vocab = set()
        for _, t, y in data:
            fs = features(t, rich)
            self.model[y].update(fs)
            total_vocab.update(fs)
        self.norm = {}
        for k, counts in self.model.items():
            denom = sum(counts.values()) + len(total_vocab)
            self.norm[k] = (log(self.count[k] / len(data)), -log(denom))
        self.labels = tuple(sorted(self.count))
        self.vocab = total_vocab

    def predict(self, toks):
        fs = [f for f in features(toks, self.rich) if f in self.vocab]
        scores = []
        for label in self.labels:
            c = self.model[label]
            prior, offset = self.norm[label]
            likelihood = prior + len(fs) * offset + sum(log(1 + c[f]) for f in fs)
            scores.append((likelihood, label))
        seq = sorted(scores, key=lambda v: (-round(v[0], 10), v[1]))
        gap = max(seq[0][0] - seq[1][0], 0.0)
        # Ranking strength, not a calibrated probability. Different feature spaces.
        confidence = gap / (gap + 4)
        return seq[0][1], float(f"{confidence:.8f}")


def output(folder, name, head, rows, gz=True):
    s = StringIO(newline="")
    w = csv.writer(s, lineterminator="\n")
    w.writerow(head.split(","))
    w.writerows(rows)
    raw = s.getvalue().encode()
    if gz:
        with (folder / (name + ".csv.gz")).open("wb") as f:
            with gzip.GzipFile(fileobj=f, filename="", mtime=0, mode="wb") as obj:
                obj.write(raw)
    else:
        (folder / (name + ".csv")).write_bytes(raw)
    return sha256(raw).hexdigest()


def build(upstream, out):
    base = Path(__file__).resolve().parent
    grouped = json.loads((base / "taxonomy.json").read_bytes())
    mapping = {intent: k for k, intents in grouped.items() for intent in intents}
    data = {}
    for n, h in HASH.items():
        raw = (upstream / n).read_bytes()
        if sha256(raw).hexdigest() != h:
            raise ValueError("unsupported source digest for " + n)
        data[n] = raw
    if not set(mapping) <= set(json.loads(data["categories.json"])):
        raise ValueError("taxonomy labels absent upstream")
    seen = set()
    train, summary_a = source(data["train.csv"], mapping, seen)
    test, summary_b = source(data["test.csv"], mapping, seen)
    p = json.loads((base / "policy.json").read_bytes())
    c0, c1 = Classifier(train, False), Classifier(train, True)
    roster = []
    inc = []
    cand = []
    audit = []
    incomplete = []
    vendor = []
    sched = []
    buckets = ("Mon-AM", "Mon-PM", "Peak", "Late")
    desks = ("frontline", "specialists")
    for i, b in enumerate(buckets):
        for s in desks:
            hh = i
            sched.append(
                (b, s, f"2000-01-01T{hh:02d}:00:00Z", f"2000-01-01T{hh + 1:02d}:00:00Z")
            )
    for row, t, truth in test:
        # Date and staffing desk are non-behavioral fixtures, not a customer or a production log.
        decision_hash = sha256(f"scope-v1:{row}".encode()).digest()
        i = decision_hash[0] % 4
        j = int(decision_hash[1] % 3 == 0)
        b = buckets[i]
        s = desks[j]
        key = f"case:{row:05d}"
        h = f"2000-01-01T{i:02d}:15:00Z"
        roster.append((key, key, b, s))
        vendor.append((key, h, s))
        x, s0 = c0.predict(t)
        y, s1 = c1.predict(t)
        takes = s0 >= p["incumbent"]["min_score"]
        inc.append(
            (
                key,
                p["incumbent"]["version"],
                "auto" if takes else "review",
                x if takes else "",
            )
        )
        cand.append((key, p["candidate"]["version"], y, f"{s1:.8f}"))
        audit.append((key, truth))
        if decision_hash[2] % 4:
            incomplete.append((key, truth))
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    files["tickets"] = output(
        out, "tickets", "ticket_id,group_id,block,review_team", roster
    )
    files["incumbent"] = output(
        out, "incumbent", "ticket_id,model_version,decision,route", inc
    )
    files["candidate"] = output(
        out, "candidate", "ticket_id,model_version,label,score", cand
    )
    files["audits"] = output(out, "audits", "ticket_id,audited_route", audit)
    files["partial-audits"] = output(
        out, "partial-audits", "ticket_id,audited_route", incomplete
    )
    files["sanitized-export"] = output(
        out, "sanitized-export", "ID,Created at,Review team", vendor, False
    )
    files["intake-schedule"] = output(
        out, "intake-schedule", "block,review_team,start_utc,end_utc", sched, False
    )
    for name in (
        "policy.json",
        "staffing-normal.csv",
        "staffing-constrained.csv",
        "taxonomy.json",
    ):
        (out / name).write_bytes((base / name).read_bytes())
        files[name] = sha256((out / name).read_bytes()).hexdigest()
    prov = {
        "upstream_commit": REV,
        "upstream_files_sha256": HASH,
        "derived_expanded_sha256": files,
        "scope": {
            "mapped_intents": len(mapping),
            "train": summary_a,
            "test": summary_b,
            "timely_audits": len(audit),
            "partial_audits": len(incomplete),
        },
        "boundary": "Actual BANKING77-trained predictions. Staffing, dates, support desk assignment and missingness are fictional; not live tickets, model latency or market evidence.",
    }
    (out / "provenance.json").write_text(
        json.dumps(prov, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(prov["scope"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    a = parser.parse_args()
    build(a.upstream, a.out)
