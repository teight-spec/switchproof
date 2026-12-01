"""Build a deterministic, dependency-free Python zipapp from an explicit allowlist."""

from pathlib import Path
import argparse
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def build(target):
    items = {
        "__main__.py": b"from switchproof.__main__ import entrypoint\nraise SystemExit(entrypoint())\n"
    }
    for name in (
        "__init__.py",
        "__main__.py",
        "engine.py",
        "bundle.py",
        "contracts.py",
        "report.py",
        "studio.py",
        "sealing.py",
        "sample/policy.json",
        "sample/paired.csv.gz",
        "sample/provenance.json",
        "sample/NOTICE.md",
        "sample/LICENSE-CC-BY-4.0.txt",
    ):
        items["switchproof/" + name] = (ROOT / "switchproof" / name).read_bytes()
    items["RIGHTS.md"] = (ROOT / "RIGHTS.md").read_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w") as z:
        for name, blob in sorted(items.items()):
            i = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            i.compress_type = zipfile.ZIP_DEFLATED
            i.external_attr = 0o644 << 16
            i.create_system = 3
            z.writestr(i, blob)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument(
        "target", type=Path, nargs="?", default=ROOT / "dist" / "switchproof.pyz"
    )
    build(a.parse_args().target)
