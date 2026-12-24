"""Compare frozen BenchCAD compound, CAD-Recode or Cadrille replay rows.

    python3 tools/replay_diff.py OLD/rows.jsonl NEW/rows.jsonl --details changes.jsonl

Use replay.json for compound targets. Field counts overlap. A newly present
stage counts once at its own path. Details omit the absent side of a field.
"""

import argparse
import json
from collections import Counter
from collections.abc import Iterator
from itertools import zip_longest
from pathlib import Path

type Row = dict[str, object]


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _rows(path: Path) -> Iterator[Row]:
    with path.open(encoding="utf-8") as stream:
        if path.suffix == ".json":
            rows = json.load(stream)["rows"]
            if not isinstance(rows, list):
                raise ValueError(f"{path}: expected a rows array")
            yield from rows
        else:
            for line in stream:
                yield json.loads(line)


def _identity(row: Row) -> Row:
    if not isinstance(row, dict):
        raise ValueError("expected a replay object")
    if "gym" in row:
        source = row["gym"]
        if not isinstance(source, dict):
            raise ValueError("invalid gym row")
        key = {
            "kind": "prediction",
            "stem": source["input"]["stem"],
            "program_sha256": source["program_sha256"],
        }
        if "checkpoint" in row:
            key["checkpoint"] = row["checkpoint"]
    elif isinstance(capture := row.get("capture"), dict):
        key = {
            "kind": "reference",
            "stem": capture["stem"],
            "program_sha256": capture["program_sha256"],
        }
    elif isinstance(reference := row.get("reference"), dict):
        key = {
            "kind": "compound",
            "record_id": reference["record_id"],
            "program_sha256": reference["program_sha256"],
        }
    else:
        raise ValueError("unknown replay row")
    if not (key.get("record_id") or key.get("stem")):
        raise ValueError("missing input identifier")
    return key


def _payload(value: object) -> object:
    if isinstance(value, dict):
        return {k: _payload(v) for k, v in value.items() if k != "versions"}
    if isinstance(value, list):
        return [_payload(v) for v in value]
    return value


def _changes(old: object, new: object, path: str = "") -> Iterator[tuple[str, Row]]:
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            field = f"{path}.{key}" if path else key
            if key not in old:
                yield field, {"after": new[key]}
            elif key not in new:
                yield field, {"before": old[key]}
            else:
                yield from _changes(old[key], new[key], field)
    elif _canonical(old) != _canonical(new):
        yield path, {"before": old, "after": new}


def _compare(control: Path, candidate: Path) -> tuple[Row, list[Row]]:
    seen: set[str] = set()
    fields: Counter[str] = Counter()
    details: list[Row] = []
    versions_only = 0
    pairs = zip_longest(_rows(control), _rows(candidate))
    for number, (old, new) in enumerate(pairs, 1):
        if old is None or new is None:
            raise ValueError(f"missing row at position {number}")
        identity = _identity(old)
        candidate_id = _identity(new)
        token = _canonical(identity)
        if token != _canonical(candidate_id):
            raise ValueError(f"input mismatch at row {number}: {identity} vs {candidate_id}")
        if token in seen:
            raise ValueError(f"duplicate input at row {number}: {identity}")
        seen.add(token)
        changes = dict(_changes(_payload(old), _payload(new)))
        if changes:
            fields.update(changes.keys())
            details.append({"input": identity, "changes": changes})
        elif _canonical(old) != _canonical(new):
            versions_only += 1
    if not seen:
        raise ValueError("empty replay")
    return {
        "rows": len(seen),
        "unchanged": len(seen) - versions_only - len(details),
        "versions_only": versions_only,
        "payload_changed": len(details),
        "fields": dict(fields),
    }, details


def main() -> None:
    """Summarize differences after checking all ordered inputs."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--details", type=Path, help="write changed payloads as JSONL")
    args = parser.parse_args()
    try:
        summary, details = _compare(args.control, args.candidate)
        if args.details:
            with args.details.open("x", encoding="utf-8") as stream:
                for row in details:
                    print(_canonical(row), file=stream)
        print(_canonical(summary))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
