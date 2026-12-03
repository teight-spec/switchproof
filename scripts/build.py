"""Build a deterministic, dependency-free Python zipapp from an explicit allowlist."""

from pathlib import Path, PurePosixPath
import argparse
import zipfile

ROOT = Path(__file__).resolve().parents[1]

PYTHON_MODULES = (
    "__init__.py",
    "__main__.py",
    "engine.py",
    "bundle.py",
    "contracts.py",
    "shadow.py",
    "assembly.py",
    "docket.py",
    "docket_view.py",
    "docket_io.py",
    "docket_cli.py",
    "docket_studio.py",
    "report.py",
    "web.py",
    "studio.py",
    "studio_package.py",
    "routing.py",
    "routing_io.py",
    "routing_intake.py",
    "routing_handoff.py",
    "routing_handoff_ui.py",
    "routing_view.py",
    "routing_cli.py",
    "routing_studio.py",
    "sealing.py",
)


def build(target):
    actual = {p.name for p in (ROOT / "switchproof").glob("*.py")}
    if actual != set(PYTHON_MODULES):
        missing = sorted(actual - set(PYTHON_MODULES))
        extra = sorted(set(PYTHON_MODULES) - actual)
        raise SystemExit(f"scripts/build.py allowlist drift: missing={missing}, extra={extra}")
    items = {
        "__main__.py": b"from switchproof.__main__ import entrypoint\nraise SystemExit(entrypoint())\n"
    }
    for name in (
        *PYTHON_MODULES,
        "sample/policy.json",
        "sample/paired.csv.gz",
        "sample/provenance.json",
        "sample/NOTICE.md",
        "sample/LICENSE-CC-BY-4.0.txt",
    ):
        items["switchproof/" + name] = (ROOT / "switchproof" / name).read_bytes()

    for name in ("NOTICE.md", "plan.json", "reference.json", "LICENSE-CC-BY-4.0.txt"):
        path = PurePosixPath("switchproof/sample/optdigits") / name
        items[str(path)] = (ROOT / path).read_bytes()
    for scenario in ("clean", "adverse"):
        for name in (
            "calibration.csv.gz",
            "shadow-a.attempts.csv.gz",
            "shadow-a.labels.csv.gz",
            "shadow-b.attempts.csv.gz",
            "shadow-b.labels.csv.gz",
        ):
            path = PurePosixPath("switchproof/sample/optdigits") / scenario / name
            items[str(path)] = (ROOT / path).read_bytes()
    for name in (
        "tickets.csv.gz",
        "incumbent.csv.gz",
        "candidate.csv.gz",
        "audits.csv.gz",
        "partial-audits.csv.gz",
        "sanitized-export.csv",
        "intake-schedule.csv",
        "policy.json",
        "staffing-normal.csv",
        "staffing-constrained.csv",
        "taxonomy.json",
        "provenance.json",
        "NOTICE.md",
        "LICENSE-CC-BY-4.0.txt",
    ):
        path = PurePosixPath("switchproof/sample/banking_routing") / name
        items[str(path)] = (ROOT / path).read_bytes()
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
