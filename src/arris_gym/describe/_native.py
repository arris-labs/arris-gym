"""Read the geometric records of the pinned arris native body JSON format."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from fractions import Fraction


class Unproved(ValueError):
    """The native evidence falls outside the proof's domain."""


def require(condition: bool) -> None:
    """Stop the proof when a required geometric or format claim fails."""
    if not condition:
        raise Unproved


def record(value: object, *fields: str) -> dict[str, object]:
    """Require exactly the named fields of a native object."""
    if not isinstance(value, dict) or value.keys() != set(fields):
        raise Unproved
    return value


def array(value: object) -> tuple[object, ...]:
    """Require a native array."""
    if not isinstance(value, list):
        raise Unproved
    return tuple(value)


def real(value: object) -> Fraction:
    """Interpret a finite stored number as an exact rational."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise Unproved
    if isinstance(value, float) and not math.isfinite(value):
        raise Unproved
    return Fraction(value)


type Point2 = tuple[Fraction, Fraction]
type Point3 = tuple[Fraction, Fraction, Fraction]


def point2(value: object) -> Point2:
    """Read an exact pair of chart coordinates."""
    points = array(value)
    require(len(points) == 2)
    return real(points[0]), real(points[1])


def point3(value: object) -> Point3:
    """Read an exact triple of world coordinates."""
    points = array(value)
    require(len(points) == 3)
    return real(points[0]), real(points[1]), real(points[2])


@dataclass(frozen=True)
class Handle:
    """A local native table reference with its generation."""

    index: int
    generation: int


def handle(value: object) -> Handle:
    """Read a local reference."""
    reference = record(value, "index", "generation")
    index, generation = reference["index"], reference["generation"]
    if type(index) is not int or type(generation) is not int:
        raise Unproved
    require(index >= 0 and generation >= 0)
    return Handle(index, generation)


def sense(value: object) -> int:
    """Return the orientation sign for a known native orientation."""
    if value == "Forward":
        return 1
    if value == "Reversed":
        return -1
    raise Unproved


def oriented(value: object) -> tuple[Handle, int]:
    """Read an oriented native reference."""
    reference = record(value, "id", "orientation")
    return handle(reference["id"]), sense(reference["orientation"])


_TABLES = ("vertices", "edges", "faces", "shells", "bodies", "curves", "surfaces", "curve2s")


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    values = dict(pairs)
    require(len(values) == len(pairs))
    return values


class NativeBody:
    """Resolve geometric references and require every native entity to be visited."""

    def __init__(self, data: str) -> None:
        try:
            document: object = json.loads(data, object_pairs_hook=_unique)
        except (ValueError, RecursionError) as error:
            raise Unproved from error
        data_record = record(document, "magic", "version", "model", "body", "provenance", "map")
        version = data_record["version"]
        require(data_record["magic"] == "ARRISBDY" and type(version) is int and version == 1)
        # Precision, provenance and write-time handle maps carry no boundary claims.
        model = record(data_record["model"], "precision", *_TABLES)
        self._tables = {table: array(model[table]) for table in _TABLES}
        self._seen: set[tuple[str, Handle]] = set()
        self.body, orientation = oriented(data_record["body"])
        require(orientation == 1)

    def get(self, table: str, ref: Handle, *, unique: bool = False) -> object:
        """Resolve a live handle and record that the proof used its entity."""
        entries = self._tables[table]
        require(ref.index < len(entries))
        slot = record(entries[ref.index], "generation", "value")
        generation = slot["generation"]
        require(type(generation) is int and slot["generation"] == ref.generation)
        key = table, ref
        require(not unique or key not in self._seen)
        self._seen.add(key)
        return slot["value"]

    def complete(self) -> None:
        """Require that no extra topology or unreferenced geometry remains."""
        require(len(self._seen) == sum(map(len, self._tables.values())))
