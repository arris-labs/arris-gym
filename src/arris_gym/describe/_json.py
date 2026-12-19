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
    def _consistent_fields_and_measures(self) -> Self:
        for face in self.faces:
            if any(getattr(face, field) is None for field in face.model_fields_set):
                raise ValueError(f"unavailable surface fields must be omitted for {face.kind}")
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


def _array_as_tuple(value: object) -> object:
    if isinstance(value, list):
        return tuple(_array_as_tuple(item) for item in value)
    return value


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    record: dict[str, object] = {}
    for key, value in pairs:
        if key in record:
            raise ValueError(f"duplicate description key: {key}")
        # Strict validation expects tuples for the schema's JSON arrays.
        record[key] = _array_as_tuple(value)
    return record


def decode(data: bytes) -> ReconstructionDescription:
    """Read the UTF-8 description, validating the version, fields and references."""
    document = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object)
    return ReconstructionDescription.model_validate(document, strict=True)
