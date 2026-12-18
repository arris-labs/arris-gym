"""List non-ok stage outcomes in CAD-Recode or Cadrille replay rows.

    python3 tools/replay_failures.py tests/fixtures/cadrille/replay/rows.jsonl

Each JSON line groups one stage, status and exact message across checkpoints.
Examples identify the first three occurrences in replay order.
"""

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

type Failure = tuple[str, str, str]


def _outcomes(node: dict[str, object], path: str = "") -> Iterator[Failure]:
    for key, value in node.items():
        if isinstance(value, dict):
            yield from _outcomes(value, f"{path}{key}.")
        elif key == "status" or key.endswith("_status"):
            prefix = key.removesuffix("status")
            message = node[f"{prefix}message"]
            if not isinstance(value, str) or not isinstance(message, str):
                raise ValueError(f"invalid outcome at {path}{key}")
            yield (path + prefix).rstrip("._"), value, message


def _inventory(path: Path) -> Iterator[dict[str, object]]:
    counts: Counter[Failure] = Counter()
    examples: dict[Failure, list[dict[str, str]]] = defaultdict(list)
    with path.open(encoding="utf-8") as rows:
        for number, line in enumerate(rows, 1):
            try:
                row = json.loads(line)
                source = row["gym"]["input"] if "gym" in row else row.get("capture", row)
                example = {"stem": str(source["stem"])}
                if "checkpoint" in row:
                    example["checkpoint"] = row["checkpoint"]
                outcomes = list(_outcomes(row))
                if not outcomes:
                    raise ValueError("no stage outcomes")
            except (KeyError, TypeError, ValueError, AttributeError) as error:
                raise ValueError(f"{path}:{number}: invalid replay row: {error}") from error
            for outcome in outcomes:
                if outcome[1] != "ok":
                    counts[outcome] += 1
                    if counts[outcome] <= 3:
                        examples[outcome].append(example)
    for stage, status, message in sorted(counts):
        key = stage, status, message
        yield dict(
            stage=stage, status=status, message=message, count=counts[key], examples=examples[key]
        )


def main() -> None:
    """Print the inventory or report the first unreadable row."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rows", type=Path)
    args = parser.parse_args()
    try:
        for group in _inventory(args.rows):
            print(json.dumps(group))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
