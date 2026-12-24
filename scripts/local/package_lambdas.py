"""Build source-only API/publisher artifacts offline, without installing packages.

Python 3.12 Lambda supplies boto3/botocore. Review runtime SDK versions before
release; no credentials, SQL outputs, test fixtures or local environments copied.
"""
import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHARED = ["src/__init__.py", "src/publishing/__init__.py", "src/publishing/config.py",
          "src/publishing/validation.py", "src/publishing/policy.py", "src/publishing/snapshot_contract.json"]


def artifact_files(target):
    files = set(SHARED)
    directories = ["src/api"] if target == "api" else ["src/publishing", "src/processing/runtime"]
    for directory in directories:
        files.update(str(p.relative_to(ROOT)) for p in (ROOT / directory).rglob("*.py"))
    if target == "publisher":
        files.update(["src/processing/__init__.py", "src/processing/athena/__init__.py",
                      "src/processing/athena/query_executor.py", "src/ingestion/__init__.py",
                      "src/ingestion/producer/__init__.py", "src/ingestion/producer/regions.py"])
    return sorted(files)


def package(target, output):
    destination = Path(output) / target
    # Overlay only enumerated source paths; never delete an existing build tree.
    for name in artifact_files(target):
        source = ROOT / name
        if not source.is_file():
            raise FileNotFoundError(name)
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build")
    args = parser.parse_args()
    for target in ("api", "publisher"):
        print(f"{target}: {package(target, args.output)} ({len(artifact_files(target))} files)")
