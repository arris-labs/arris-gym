#!/usr/bin/env python3
"""Check that ADR status declarations agree with the index."""

import argparse
import re
import subprocess
from pathlib import Path

_ADR = re.compile(r"docs/adr/\d{4}-[^/]+\.md")
_ENTRY = re.compile(r"^\| \[\d{4}\]\(([^)]+)\) \| .* \| ([^|]+) \|$", re.MULTILINE)
_STATUS = re.compile(r"^- Status: (.+)$", re.MULTILINE)


def _read(path: str, *, staged: bool) -> str:
    if staged:
        return subprocess.check_output(["git", "show", f":{path}"], text=True)
    return Path(path).read_text(encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="check the Git index")
    args = parser.parse_args()

    index = _read("docs/adr/README.md", staged=args.staged)
    entries: dict[str, list[str]] = {}
    for filename, status in _ENTRY.findall(index):
        entries.setdefault(f"docs/adr/{filename}", []).append(status.strip())

    if args.staged:
        paths = subprocess.check_output(["git", "ls-files", "-z", "docs/adr"], text=True)
        records = {path for path in paths.split("\0") if _ADR.fullmatch(path)}
    else:
        records = {
            path.as_posix()
            for path in Path("docs/adr").glob("*.md")
            if _ADR.fullmatch(path.as_posix())
        }

    failed = False
    for path in sorted(records | entries.keys()):
        indexed = entries.get(path, [])
        declared = _STATUS.findall(_read(path, staged=args.staged)) if path in records else []
        statuses = [status.partition(" (")[0].strip().casefold() for status in declared]
        if len(declared) != 1 or indexed != statuses:
            print(f"{path}: index={indexed}, decision={declared}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
