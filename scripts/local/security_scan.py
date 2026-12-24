"""Redacted repository/history pattern audit; never emits matching values.

Heuristic, not a proof that no secrets exist. Fixtures/placeholders need review.
Does not read system credential stores or contact a network service.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATTERNS = {
    "AWS access key": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "private key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "credential assignment": re.compile(rb"(?im)(?:aws_secret_access_key|aws_session_token|airlabs_api_key|api_key)\s*[=:]\s*[\"']?([A-Za-z0-9/+_=-]{20,})"),
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def inspect(content, location):
    return [{"location": location, "line": content[:m.start()].count(b"\n") + 1, "kind": kind}
            for kind, pattern in PATTERNS.items() for m in pattern.finditer(content)]


def main():
    paths = git("ls-files", "--cached", "--others", "--exclude-standard", "-z").decode().split("\0")
    # Deliberately include local environment files, but print only their locations.
    paths += [str(p.relative_to(ROOT)) for p in ROOT.glob(".env*") if p.is_file()]
    paths += [str(p.relative_to(ROOT)) for p in (ROOT / "frontend").glob(".env*") if p.is_file()]
    current = []
    for name in sorted(set(paths) - {""}):
        path = ROOT / name
        if path.is_file():
            current += inspect(path.read_bytes(), name)
    history = []
    count = 0
    for row in git("rev-list", "--objects", "--all").decode().splitlines():
        oid, _, name = row.partition(" ")
        if git("cat-file", "-t", oid).strip() != b"blob":
            continue
        count += 1
        history += inspect(git("cat-file", "blob", oid), f"history:{oid[:12]}:{name}")
    print(json.dumps({"current_candidates": current, "history_candidates": history,
                      "history_blobs_scanned": count, "values_redacted": True}, indent=2))


if __name__ == "__main__":
    main()
