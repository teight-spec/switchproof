"""Rebuild the two reference dockets from original UCI Optdigits alone."""

from __future__ import annotations
import argparse
from collections import Counter
import csv
import gzip
from hashlib import sha256
from heapq import nsmallest
import io
import json
from math import dist
from pathlib import Path
from statistics import median
from zipfile import ZipFile

ARCHIVE_SHA = "0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0"
LOCS = ("shadow-a", "shadow-b")
ATTEMPT = "case_id,group_id,slice,at,baseline_revision,challenger_revision,baseline_status,baseline_ms,baseline,baseline_score,challenger_status,challenger_ms,challenger,challenger_score"
CALIBRATION = "split,case_id,group_id,slice,truth,baseline,baseline_score,challenger,challenger_score"
LABEL = "case_id,truth,labeled_at"


def load_data(archive):
    if sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise SystemExit("unexpected UCI archive digest")
    with ZipFile(archive) as z:

        def part(name):
            raw = z.read(name)
            out = []
            for i, line in enumerate(raw.decode("ascii").strip().splitlines()):
                values = tuple(map(int, line.split(",")))
                if (
                    len(values) != 65
                    or not 0 <= values[-1] <= 9
                    or not all(0 <= n <= 16 for n in values[:-1])
                ):
                    raise ValueError("mixed or invalid digit source")
                f = values[:-1]
                h = sha256(bytes(f)).hexdigest()
                out.append((h, i, f, values[-1]))
            return out, sha256(raw).hexdigest()

        a, ha = part("optdigits.tra")
        b, hb = part("optdigits.tes")
    if (len(a), len(b)) != (3823, 1797):
        raise ValueError("expected original writer-separated splits")
    seen = set()

    def uniq(src):
        out = []
        for row in src:
            if row[0] not in seen:
                seen.add(row[0])
                out.append(row)
        return out

    return uniq(a), uniq(b), {"optdigits.tra": ha, "optdigits.tes": hb}


def centroid(train):
    sums = {k: [0] * 64 for k in range(10)}
    counts = Counter()
    for _, _, features, gold in train:
        counts[gold] += 1
        for j, x in enumerate(features):
            sums[gold][j] += x
    return {k: tuple(n / counts[k] for n in v) for k, v in sums.items()}


def baseline(vec, centers):
    (lo, k), (hi, _) = sorted((dist(vec, center), k) for k, center in centers.items())[
        :2
    ]
    return k, f"{(hi - lo) / max(hi, 1.0):.8f}"


def challenger(vec, train):
    top = nsmallest(5, ((dist(vec, f), i, y) for _, i, f, y in train))
    counts = Counter(y for _, _, y in top)
    ranking = sorted(((k, counts[k]) for k in range(10)), key=lambda x: (-x[1], x[0]))
    return ranking[0][0], f"{(ranking[0][1] - ranking[1][1]) / 5:.8f}"


def write(folder, name, header, rows):
    text = io.StringIO(newline="")
    w = csv.writer(text, lineterminator="\n")
    w.writerow(header.split(","))
    w.writerows(rows)
    raw = text.getvalue().encode("ascii")
    with (folder / (name + ".csv.gz")).open("wb") as f:
        with gzip.GzipFile(fileobj=f, filename="", mtime=0, mode="wb") as z:
            z.write(raw)
    return sha256(raw).hexdigest()


def rebuild(archive, out):
    sourced, held, member_hashes = load_data(archive)
    # Deterministic hash partition, before looking at model outputs or availability.
    train = [r for r in sourced if int(r[0][:8], 16) % 5 != 0]
    dev = [r for r in sourced if int(r[0][:8], 16) % 5 == 0]
    boundary = int(median(sum(f) for _, _, f, _ in train))

    def scope(f):
        return "dense-ink" if sum(f) > boundary else "light-ink"

    centers = centroid(train)
    development = []
    for h, i, f, y in dev:
        development.append(
            (
                "calibration",
                f"dev:{i}",
                f"row:{h[:20]}",
                scope(f),
                y,
                *baseline(f, centers),
                *challenger(f, train),
            )
        )
    comparisons = {"clean": {}, "adverse": {}}
    stats = {
        "train": len(train),
        "dev": len(dev),
        "test": len(held),
        "ink_split": boundary,
    }
    for w, items in zip(
        LOCS, ([r for r in held if int(r[0][:8], 16) % 2 == p] for p in (0, 1))
    ):
        stats[w] = {
            "rows": len(items),
            "slices": dict(sorted(Counter(scope(r[2]) for r in items).items())),
        }
        good, bad, labels, badlabels = [], [], [], []
        day = "01" if w == "shadow-a" else "03"
        at = f"2000-01-{day}T00:17:00Z"
        cut = f"2000-01-{day}T11:00:00Z"
        after = "2000-01-05T00:00:00Z"
        for h, i, f, y in items:
            case = f"test:{i}"
            g = f"row:{h[:20]}"
            s = scope(f)
            common = (
                case,
                g,
                s,
                at,
                "centroid-v1",
                "neighbors5-v1",
                "ok",
                4 + i % 3,
                *baseline(f, centers),
            )
            lab, score = challenger(f, train)
            row = (*common, "ok", 9 + i % 5, lab, score)
            good.append(row)
            labels.append((case, y, cut))
            if w == "shadow-a":
                bad.append(row)
                badlabels.append((case, y, cut))
                continue
            # Separate, explicit fault injection only in the second replay window.
            trigger = int(h[8:12], 16)
            if trigger % 5 == 0:
                stress = (*common, "timeout", 24, "", "")
            else:
                masked = tuple(0 if j % 8 in (2, 3, 4) else v for j, v in enumerate(f))
                stress = (*common, "ok", 9 + i % 5, *challenger(masked, train))
            bad.append(stress)
            if trigger % 7:
                badlabels.append((case, y, after if trigger % 4 == 0 else cut))
        for name, att, tr in (("clean", good, labels), ("adverse", bad, badlabels)):
            folder = out / name
            folder.mkdir(parents=True, exist_ok=True)
            for ext, header, rows in (
                ("attempts", ATTEMPT, att),
                ("labels", LABEL, tr),
            ):
                comparisons[name][w + "." + ext] = write(
                    folder, w + "." + ext, header, rows
                )
    for name in comparisons:
        comparisons[name]["calibration"] = write(
            out / name, "calibration", CALIBRATION, development
        )
    result = {
        "archive_sha256": ARCHIVE_SHA,
        "members_sha256": member_hashes,
        "dataset_doi": "10.24432/C50P49",
        "provenance": stats,
        "expanded_csv_sha256": comparisons,
        "measurement_boundary": "Classifier outputs are trained and measured on the licensed data; clocks, service conditions, delays and fault masks are deterministic fixtures.",
    }
    (out / "reference.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    rebuild(args.archive, args.out)
