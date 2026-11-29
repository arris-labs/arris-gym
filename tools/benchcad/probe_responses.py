"""Check the selected Vision2Code Responses API configurations on a synthetic PNG."""

from __future__ import annotations

import argparse
import os
import struct
import sys
import zlib
from decimal import Decimal
from pathlib import Path

if __name__ == "__main__" and __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchcad._budget import (
    _EXPANSION_MODELS,
    _EXPANSION_TASKS_PER_ARM,
    _append_reservation,
    _check_input_estimate,
    _RateSnapshot,
    _sync_directory,
    _write,
)
from benchcad._responses import _MODELS, _reserve_cost, _respond

_SYSTEM = "Describe the image. Answer with the color only."
_USER = "What color fills this image?"
_SIZE = 64


def _red_png() -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", _SIZE, _SIZE, 8, 2, 0, 0, 0)
    scanlines = (b"\x00" + b"\xff\x00\x00" * _SIZE) * _SIZE
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(scanlines))
        + chunk(b"IEND", b"")
    )


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new directory for the PNG and response records")
    parser.add_argument("--budget-usd", required=True, type=Decimal, help="approved budget in USD")
    parser.add_argument("--cohort", choices=("matched", "expansion"), default="matched")
    parser.add_argument("--rate-snapshot", type=Path, help="dated Standard pricing for expansion")
    args = parser.parse_args()
    snapshot_bytes = None
    if args.cohort == "expansion":
        if args.rate_snapshot is None:
            parser.error("expansion requires --rate-snapshot")
        try:
            snapshot_bytes = args.rate_snapshot.read_bytes()
            snapshot = _RateSnapshot.model_validate_json(snapshot_bytes)
            snapshot._check_budget(args.budget_usd, Decimal(0), _EXPANSION_TASKS_PER_ARM + 1)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    else:
        if args.rate_snapshot is not None:
            parser.error("--rate-snapshot requires --cohort expansion")
        reserved = sum(_reserve_cost(model) for model in _MODELS)
        if not args.budget_usd.is_finite() or args.budget_usd < reserved:
            parser.error(f"the four probes require an estimated ${reserved:.6f} reservation")
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        parser.error("OPENAI_API_KEY is required")

    out: Path = args.out
    try:
        out.mkdir()
    except FileExistsError:
        parser.error("probe output already exists and may contain charged attempts")
    png = _red_png()
    _write(out / "probe.png", png)
    if snapshot_bytes is not None:
        _write(out / "rates.json", snapshot_bytes)
        _sync_directory(out.parent)
        with (out / "reservations.jsonl").open("x", encoding="utf-8", newline="\n") as journal:
            _sync_directory(out)
            for model in _EXPANSION_MODELS:
                _append_reservation(journal, "probe", model, snapshot.models[model]._reserve_cost())
                attempt = _respond(model, _SYSTEM, _USER, png, api_key=api_key)
                _write(out / f"{model}.json", (attempt.model_dump_json(indent=2) + "\n").encode())
                try:
                    _check_input_estimate(attempt)
                except ValueError as exc:
                    parser.error(str(exc))
        return
    for model in _MODELS:
        attempt = _respond(model, _SYSTEM, _USER, png, api_key=api_key)
        (out / f"{model}.json").write_text(
            attempt.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    _main()
