"""Private UTF-8 JSON format for reconstruction descriptions (ADR-0060)."""

from __future__ import annotations

import json
from typing import Self

from pydantic import Field, model_validator

from arris_gym.describe._records import DescriptionFrame, FaceGraph, _check_measures
from arris_gym.sandbox.outcome import Measures

_VERSION = 1


class ReconstructionDescription(FaceGraph):
    """The version, ordered face graph and whole-body measures visible to a reader."""

    version: int = Field(strict=True, ge=_VERSION, le=_VERSION)
    measures: Measures

    @model_validator(mode="after")
    def _consistent_measures(self) -> Self:
        _check_measures(self, self.measures)
        return self


def encode(frame: DescriptionFrame) -> bytes:
    """Encode the allowlisted fields of a checked result, refusing failures."""
    if frame.geometry is None or frame.measures is None:
        raise ValueError("a reconstruction description requires a checked body")
    return json.dumps(
        {
            "version": _VERSION,
            "faces": [face.model_dump(exclude_none=True) for face in frame.geometry.faces],
            "adjacency": frame.geometry.adjacency,
            "measures": frame.measures.model_dump(),
        },
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def decode(data: bytes) -> ReconstructionDescription:
    """Read the UTF-8 description, validating the version, fields and references."""
    return ReconstructionDescription.model_validate(json.loads(data.decode("utf-8")))
