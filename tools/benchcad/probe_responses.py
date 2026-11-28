"""Check the four Vision2Code Responses API configurations on a synthetic PNG."""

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
    parser.add_argument("--budget-usd", required=True, type=Decimal, help="approved probe budget")
    args = parser.parse_args()
    reserved = sum(_reserve_cost(model) for model in _MODELS)
    if not args.budget_usd.is_finite() or args.budget_usd < reserved:
        parser.error(f"the four probes require an estimated ${reserved:.6f} reservation")
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        parser.error("OPENAI_API_KEY is required")

    out: Path = args.out
    out.mkdir()
    png = _red_png()
    (out / "probe.png").write_bytes(png)
    for model in _MODELS:
        attempt = _respond(model, _SYSTEM, _USER, png, api_key=api_key)
        (out / f"{model}.json").write_text(
            attempt.model_dump_json(indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    _main()
