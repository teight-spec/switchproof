"""Fresh, deterministic local fit. Uses official MASSIVE 1.0; never emits utterances."""

from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import random
import re
import tarfile
import unicodedata
from collections import defaultdict
from pathlib import Path

ARCHIVE_SHA = "7df623fd2d300a4d235d6ee5bd396c9a28258d3a0ccb29abdb054506eba153f8"
LOCALES = ("en-US", "fr-FR", "zh-CN")
SPLITS = ("train", "dev", "test")
FIELDS = "split,case_id,group_id,slice,truth,baseline,baseline_score,challenger,challenger_score".split(
    ","
)
TOKEN = re.compile(r"[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+", re.UNICODE)


def canon(text):
    return " ".join(TOKEN.findall(unicodedata.normalize("NFKC", text).casefold()))


def features(text, rich):
    words = text.split()
    result = {"b:", *("w:" + w for w in words)}
    if rich:
        result.update("p:" + a + "_" + b for a, b in zip(words, words[1:]))
        stream = "^" + "_".join(words) + "$"
        result.update("c:" + stream[i : i + 3] for i in range(len(stream) - 2))
    return tuple(sorted(result))


def digest_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024**2), b""):
            h.update(b)
    return h.hexdigest()


class Perceptron:
    """Sparse multiclass averaged perceptron; fixed epochs, deterministic tie-breaks."""

    def __init__(self, labels, rich):
        self.labels = tuple(sorted(labels))
        self.rich = rich
        self.weights = defaultdict(dict)

    def scores(self, feats):
        scores = [0.0] * len(self.labels)
        for f in feats:
            for k, v in self.weights.get(f, {}).items():
                scores[k] += v
        return scores

    def fit(self, data, epochs):
        items = [(features(text, self.rich), self.labels.index(y)) for text, y in data]
        indexes = list(range(len(items)))
        t = 0
        totals, last = defaultdict(dict), defaultdict(dict)
        rng = random.Random(73919)
        for _ in range(epochs):
            rng.shuffle(indexes)
            for i in indexes:
                feats, y = items[i]
                scores = self.scores(feats)
                p = max(range(len(scores)), key=scores.__getitem__)
                t += 1
                if y == p:
                    continue
                for f in feats:
                    for k, step in ((p, -1), (y, 1)):
                        old = self.weights[f].get(k, 0)
                        totals[f][k] = (
                            totals[f].get(k, 0) + (t - last[f].get(k, 0)) * old
                        )
                        last[f][k] = t
                        self.weights[f][k] = old + step
        for f, vals in self.weights.items():
            for k in vals:
                vals[k] = (totals[f][k] + (t - last[f][k]) * vals[k]) / t
        return self

    def predict(self, text):
        feats = features(text, self.rich)
        vals = self.scores(feats)
        ordered = sorted(range(len(vals)), key=lambda k: (-round(vals[k], 11), k))
        top, second = ordered[:2]
        margin = max(0.0, (vals[top] - vals[second]) / math.sqrt(len(feats)))
        return self.labels[top], f"{margin / (margin + 2):.8f}"


def read_data(path):
    if digest_file(path) != ARCHIVE_SHA:
        raise SystemExit(
            "MASSIVE archive checksum mismatch; expected the official 1.0 archive."
        )
    lang = {}
    members = {}
    with tarfile.open(path, mode="r:gz") as f:
        for loc in LOCALES:
            obj = f.extractfile("1.0/data/" + loc + ".jsonl")
            if obj is None:
                raise ValueError("locale missing")
            data = obj.read()
            members[loc] = hashlib.sha256(data).hexdigest()
            records = [json.loads(s) for s in data.splitlines()]
            # Drop all material other than the source-group key, partition, text and intent.
            lang[loc] = {
                r["id"]: (r["partition"], canon(r["utt"]), r["intent"]) for r in records
            }
    allids = set.intersection(*(set(lang[locale]) for locale in LOCALES))
    if any(len(lang[locale]) != len(allids) for locale in LOCALES):
        raise ValueError("expected complete aligned locale triplets")
    kept, counts, seen = {}, {}, {locale: set() for locale in LOCALES}
    for split in SPLITS:
        kept[split] = []
        before = 0
        for g in sorted(allids, key=int):
            if lang[LOCALES[0]][g][0] != split:
                continue
            if any(lang[locale][g][0] != split for locale in LOCALES):
                raise ValueError("split mismatch")
            before += 1
            words = {locale: lang[locale][g][1] for locale in LOCALES}
            # Calibration/test: exclude complete triplet for exact normalized text overlap.
            if split != "train" and any(
                not w or w in seen[locale] for locale, w in words.items()
            ):
                continue
            for locale, w in words.items():
                seen[locale].add(w)
            kept[split].append(g)
        counts[split] = {"source_groups": before, "retained_groups": len(kept[split])}
    return lang, kept, counts, members


def rebuild(archive, out):
    out.mkdir(parents=True, exist_ok=True)
    lang, kept, counts, members = read_data(archive)
    rows = []
    for locale in LOCALES:
        print("Fitting", locale, flush=True)
        train = [lang[locale][g][1:] for g in kept["train"]]
        labels = {label for _, label in train}
        base = Perceptron(labels, False).fit(train, 2)
        cand = Perceptron(labels, True).fit(train, 4)
        for split, new in (("dev", "calibration"), ("test", "evaluation")):
            for g in kept[split]:
                _, text, y = lang[locale][g]
                rows.append(
                    (
                        new,
                        f"{locale}:{g}",
                        f"src:{g}",
                        locale,
                        y,
                        *base.predict(text),
                        *cand.predict(text),
                    )
                )
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(FIELDS)
    w.writerows(sorted(rows))
    raw = buf.getvalue().encode()
    # Avoid gzip's OS / wall-clock header variability across Python versions.
    with (out / "paired.csv.gz").open("wb") as target:
        with gzip.GzipFile(filename="", fileobj=target, mode="wb", mtime=0) as z:
            z.write(raw)
    data = {
        "study": "MASSIVE 1.0 · three selected locales",
        "archive_sha256": ARCHIVE_SHA,
        "members_sha256": members,
        "locale_codes": list(LOCALES),
        "groups": counts,
        "seed": 73919,
        "number_of_rows": len(rows),
        "paired_csv_sha256": hashlib.sha256(raw).hexdigest(),
        "scope": "Reproducibility of the bundled comparison, not evidence of field performance.",
    }
    (out / "provenance.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(data, indent=2, sort_keys=True), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    rebuild(args.archive, args.out)
