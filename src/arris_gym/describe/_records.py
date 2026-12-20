"""Validated reconstruction description and grade records."""

from __future__ import annotations

import math
import struct
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from arris_gym.sandbox._frame import BodyFrame
from arris_gym.sandbox.outcome import Measures, Status


class BoundaryGrade(StrEnum):
    """Whether the checked bodies' oriented boundaries agree, differ, or remain unproved."""

    MATCH = "match"
    DIFFERENT = "different"
    UNDECIDED = "undecided"


_Point = tuple[FiniteFloat, FiniteFloat, FiniteFloat]
_Index = Annotated[int, Field(strict=True, ge=0)]
_Kind = Literal["plane", "cylinder", "elliptic_cylinder", "cone", "sphere", "torus", "nurbs"]
_CONFIG = ConfigDict(frozen=True, extra="forbid")
_FIELDS: dict[_Kind, frozenset[str]] = {
    "plane": frozenset(("frame", "origin", "normal")),
    "cylinder": frozenset(("frame", "origin", "axis", "radius")),
    "elliptic_cylinder": frozenset(("frame", "origin", "axis", "major_radius", "minor_radius")),
    "cone": frozenset(("frame", "origin", "axis", "radius", "half_angle")),
    "sphere": frozenset(("frame", "origin", "axis", "radius")),
    "torus": frozenset(("frame", "origin", "axis", "major_radius", "minor_radius")),
    "nurbs": frozenset(),
}
_PARAMETERS = (
    "frame",
    "origin",
    "normal",
    "axis",
    "radius",
    "major_radius",
    "minor_radius",
    "half_angle",
)


class SurfaceFrame(BaseModel):
    """The surface frame's world origin and dimensionless basis vectors."""

    model_config = _CONFIG

    origin: _Point
    x: _Point
    y: _Point
    z: _Point


class SurfaceRecord(BaseModel):
    """One face's finite surface parameters, with absent fields set to None."""

    model_config = _CONFIG

    kind: _Kind
    frame: SurfaceFrame | None = None
    origin: _Point | None = None
    normal: _Point | None = None
    axis: _Point | None = None
    radius: FiniteFloat | None = None
    major_radius: FiniteFloat | None = None
    minor_radius: FiniteFloat | None = None
    half_angle: FiniteFloat | None = None

    @model_validator(mode="after")
    def _fields_agree_with_kind(self) -> Self:
        fields = {name for name in _PARAMETERS if getattr(self, name) is not None}
        if fields != _FIELDS[self.kind]:
            raise ValueError(f"unexpected surface fields for {self.kind}")
        return self

    def order_key(self) -> tuple[str, bytes]:
        """Order by kind and parameter bits, distinguishing the two signed zeros."""
        frame = self.frame
        vectors = (
            *((frame.origin, frame.x, frame.y, frame.z) if frame is not None else ()),
            self.origin,
            self.normal,
            self.axis,
        )
        scalars = (self.radius, self.major_radius, self.minor_radius, self.half_angle)
        values = (
            *(component for vector in vectors if vector is not None for component in vector),
            *(scalar for scalar in scalars if scalar is not None),
        )
        return self.kind, struct.pack(f">{len(values)}d", *values)


class FaceGraph(BaseModel):
    """Ordered surface records and unique, sorted pairs of adjacent local face indices."""

    model_config = _CONFIG

    faces: tuple[SurfaceRecord, ...]
    adjacency: tuple[tuple[_Index, _Index], ...]

    @model_validator(mode="after")
    def _consistent_order_and_references(self) -> Self:
        keys = tuple(face.order_key() for face in self.faces)
        if keys != tuple(sorted(keys)):
            raise ValueError("surface records are out of order")
        if any(not low < high < len(self.faces) for low, high in self.adjacency):
            raise ValueError("adjacency must reference two distinct faces in ascending order")
        if self.adjacency != tuple(sorted(set(self.adjacency))):
            raise ValueError("adjacency pairs must be unique and sorted")
        return self


def _check_measures(graph: FaceGraph, measures: Measures) -> None:
    if len(graph.faces) != measures.faces:
        raise ValueError("face count disagrees with the measures")
    values = (
        measures.volume,
        measures.area,
        *measures.centroid,
        *measures.bounds[0],
        *measures.bounds[1],
    )
    if not all(math.isfinite(value) for value in values):
        raise ValueError("description measures must be finite")


class DescriptionFrame(BodyFrame):
    """Private body job frame, with finite measures and a face graph only on success."""

    geometry: FaceGraph | None

    @model_validator(mode="after")
    def _geometry_agrees_with_status_and_measures(self) -> Self:
        if (self.geometry is not None) != (self.status is Status.OK):
            raise ValueError("face geometry is set exactly when status is OK")
        if self.geometry is not None and self.measures is not None:
            _check_measures(self.geometry, self.measures)
        return self
