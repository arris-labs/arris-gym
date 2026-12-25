"""Reconcile world trim evidence with the pinned native body inventory."""

from __future__ import annotations

import json
from dataclasses import dataclass

import arris

_TABLES = ("bodies", "shells", "faces", "edges", "vertices", "surfaces", "curves", "curve2s")
type _Position = tuple[int, int, int, int]
type _Handle = arris.Body | arris.Shell | arris.Face | arris.Edge | arris.Vertex


class _Unproved(ValueError):
    """The native inventory and the world trim evidence do not reconcile."""


def _require(condition: bool) -> None:
    if not condition:
        raise _Unproved


def _record(value: object, *fields: str) -> dict[str, object]:
    if not isinstance(value, dict) or value.keys() != set(fields):
        raise _Unproved
    return value


def _array(value: object) -> tuple[object, ...]:
    if not isinstance(value, list):
        raise _Unproved
    return tuple(value)


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    _require(len(fields) == len(pairs))
    return fields


@dataclass(frozen=True)
class _Id:
    index: int
    generation: int


def _id(value: object) -> _Id:
    fields = _record(value, "index", "generation")
    index, generation = fields["index"], fields["generation"]
    if type(index) is not int or type(generation) is not int or index < 0 or generation < 0:
        raise _Unproved
    return _Id(index, generation)


def _reversed(value: object) -> bool:
    if value == "Reversed":
        return True
    if value == "Forward":
        return False
    raise _Unproved


def _oriented(value: object) -> tuple[_Id, bool]:
    fields = _record(value, "id", "orientation")
    return _id(fields["id"]), _reversed(fields["orientation"])


class _Inventory:
    """Resolve the body graph, retaining the writer's source IDs only for incidence."""

    def __init__(self, data: str) -> None:
        try:
            document: object = json.loads(data, object_pairs_hook=_unique)
        except (ValueError, RecursionError) as error:
            raise _Unproved from error
        fields = _record(document, "magic", "version", "model", "body", "provenance", "map")
        version = fields["version"]
        _require(fields["magic"] == "ARRISBDY" and type(version) is int and version == 1)
        # Precision and provenance make no boundary claims.
        model = _record(fields["model"], "precision", *_TABLES)
        self._tables = {table: _array(model[table]) for table in _TABLES}
        self._seen: dict[str, set[_Id]] = {table: set() for table in _TABLES}
        self._source_ids: dict[str, dict[_Id, _Id]] = {}
        maps = _record(fields["map"], *_TABLES)
        for table in _TABLES:
            sources: set[_Id] = set()
            dense_to_source: dict[_Id, _Id] = {}
            for entry in _array(maps[table]):
                pair = _array(entry)
                _require(len(pair) == 2)
                source, dense = _id(pair[0]), _id(pair[1])
                _require(source not in sources and dense not in dense_to_source)
                sources.add(source)
                dense_to_source[dense] = source
            self._source_ids[table] = dense_to_source
        self.body, self.body_reversed = _oriented(fields["body"])

    def resolve(self, table: str, ref: _Id, *, occurrence: bool = False) -> object:
        entries = self._tables[table]
        _require(ref.index < len(entries))
        slot = _record(entries[ref.index], "generation", "value")
        generation = slot["generation"]
        _require(type(generation) is int and generation == ref.generation)
        seen = self._seen[table]
        _require(not occurrence or ref not in seen)
        seen.add(ref)
        return slot["value"]

    def check_handle(
        self, table: str, ref: _Id, reversed_: bool, handle: _Handle, model: arris.Model
    ) -> None:
        _require(
            self._source_ids[table].get(ref) == _Id(handle.index, handle.generation)
            and handle.reversed == reversed_
            and handle.model == model
        )

    def check_complete(self) -> None:
        for table, seen in self._seen.items():
            _require(
                len(seen) == len(self._tables[table]) and seen == self._source_ids[table].keys()
            )


def _check_curve(record: object, *, circle: bool, chart: bool) -> None:
    if circle:
        curve = _record(_record(record, "Circle")["Circle"], "frame", "radius")
        axes = ("x", "y") if chart else ("x", "y", "z")
        _record(curve["frame"], "origin", *axes)
    else:
        _record(_record(record, "Line")["Line"], "origin", "direction")


def _visit_edge(
    inventory: _Inventory, ref: _Id, handle: arris.Edge, model: arris.Model, *, arc: bool
) -> None:
    edge = _record(inventory.resolve("edges", ref), "geometry", "start", "end", "tolerance")
    start, end = _id(edge["start"]), _id(edge["end"])
    refs = (end, start) if handle.reversed else (start, end)
    for vertex_ref, vertex_handle in zip(refs, model.vertices_of(handle), strict=True):
        inventory.check_handle("vertices", vertex_ref, False, vertex_handle, model)
        vertex = inventory.resolve("vertices", vertex_ref)
        _record(vertex, "point", "tolerance")
    geometry = _record(edge["geometry"], "Curve")
    curve = _record(geometry["Curve"], "curve", "range")
    _record(curve["range"], "lo", "hi")
    _check_curve(inventory.resolve("curves", _id(curve["curve"])), circle=arc, chart=False)


def _position(position: arris.TrimPosition) -> _Position:
    _require(isinstance(position, arris.TrimPosition))
    return position.shell, position.face, position.loop_index, position.coedge


def _opposing_images(
    left: arris.TrimLine | arris.TrimArc, right: arris.TrimLine | arris.TrimArc
) -> bool:
    if left.start != right.end or left.end != right.start:
        return False
    if isinstance(left, arris.TrimArc) and isinstance(right, arris.TrimArc):
        return (
            left.center == right.center
            and left.radius == right.radius
            and left.sweep == -right.sweep
        )
    return isinstance(left, arris.TrimLine) and isinstance(right, arris.TrimLine)


def _check_pairs(uses_by_edge: dict[_Id, list[arris.TrimUse]]) -> None:
    for uses in uses_by_edge.values():
        _require(len(uses) == 2)
        first, second = uses
        first_pos, second_pos = _position(first.position), _position(second.position)
        _require(
            first_pos != second_pos
            and first_pos[0] == second_pos[0]
            and _position(first.opposite) == second_pos
            and _position(second.opposite) == first_pos
            and first.edge.reversed != second.edge.reversed
            and _opposing_images(first.image, second.image)
        )


def _visit_face(
    inventory: _Inventory,
    region: arris.TrimRegion,
    face: _Id,
    face_reversed: bool,
    location: tuple[int, int],
    model: arris.Model,
    uses_by_edge: dict[_Id, list[arris.TrimUse]],
    *,
    plate: bool,
) -> None:
    inventory.check_handle("faces", face, face_reversed, region.face, model)
    native_face = _record(
        inventory.resolve("faces", face, occurrence=True), "surface", "loops", "tolerance"
    )
    surface = inventory.resolve("surfaces", _id(native_face["surface"]))
    kind = region.kind
    planar = isinstance(kind, arris.TrimPlanar | arris.TrimVerticalPlanar)
    disc = isinstance(kind, arris.TrimDisc)
    if (plate and planar) or (not plate and disc):
        plane = _record(_record(surface, "Plane")["Plane"], "frame")
        _record(plane["frame"], "origin", "x", "y", "z")
    elif isinstance(kind, arris.TrimWall):
        cylinder = _record(_record(surface, "Cylinder")["Cylinder"], "frame", "radius")
        _record(cylinder["frame"], "origin", "x", "y", "z")
    else:
        raise _Unproved
    native_loops, loops = _array(native_face["loops"]), region.loops
    _require(len(native_loops) == len(loops))
    _require(sum(loop.role == "outer" for loop in loops) == 1)
    horizontal_plate = isinstance(kind, arris.TrimPlanar)
    _require(horizontal_plate or len(loops) == 1)
    for loop_index, (native_loop, loop) in enumerate(zip(native_loops, loops, strict=True)):
        _require(loop.role == "outer" or (horizontal_plate and loop.role == "inner"))
        _visit_loop(
            inventory,
            native_loop,
            loop,
            face_reversed,
            (*location, loop_index),
            model,
            uses_by_edge,
            planar=planar or disc,
            circle=disc or loop.role == "inner",
        )


def _visit_loop(
    inventory: _Inventory,
    native_loop: object,
    loop: arris.TrimLoop,
    face_reversed: bool,
    location: tuple[int, int, int],
    model: arris.Model,
    uses_by_edge: dict[_Id, list[arris.TrimUse]],
    *,
    planar: bool,
    circle: bool,
) -> None:
    coedges = _array(_record(native_loop, "coedges")["coedges"])
    uses = loop.uses
    _require(len(coedges) == len(uses) and bool(uses))
    # Evidence traverses the oriented loop and retains the native coedge indices.
    ordered_uses = reversed(uses) if face_reversed else iter(uses)
    for coedge_index, (coedge, use) in enumerate(zip(coedges, ordered_uses, strict=True)):
        _require(_position(use.position) == (*location, coedge_index))
        fields = _record(coedge, "edge", "orientation", "pcurve")
        edge = _id(fields["edge"])
        edge_reversed = _reversed(fields["orientation"]) ^ face_reversed
        inventory.check_handle("edges", edge, edge_reversed, use.edge, model)
        image = use.image
        _require(isinstance(image, arris.TrimLine | arris.TrimArc))
        arc = isinstance(image, arris.TrimArc)
        _require(not planar or arc == circle)
        _visit_edge(inventory, edge, use.edge, model, arc=arc)
        _check_curve(inventory.resolve("curve2s", _id(fields["pcurve"])), circle=circle, chart=True)
        uses_by_edge.setdefault(edge, []).append(use)


def _reconcile(
    model: arris.Model,
    body: arris.Body,
    inventory: _Inventory,
    regions: tuple[arris.TrimRegion, ...],
    *,
    plate: bool,
) -> tuple[tuple[arris.TrimRegion, ...], ...]:
    inventory.check_handle("bodies", inventory.body, inventory.body_reversed, body, model)
    root = _record(
        inventory.resolve("bodies", inventory.body),
        "kind",
        "shells",
        "free_edges",
        "free_vertices",
    )
    _require(
        root["kind"] == "Solid"
        and not _array(root["free_edges"])
        and not _array(root["free_vertices"])
    )
    shells = _array(root["shells"])
    _require(len(shells) == 1 if plate else bool(shells))
    groups: list[tuple[arris.TrimRegion, ...]] = []
    uses_by_edge: dict[_Id, list[arris.TrimUse]] = {}
    offset = 0
    for shell_index, shell_occurrence in enumerate(shells):
        shell, shell_reversed = _oriented(shell_occurrence)
        shell_reversed ^= inventory.body_reversed
        fields = _record(inventory.resolve("shells", shell, occurrence=True), "faces")
        faces = _array(fields["faces"])
        _require(bool(faces) and offset + len(faces) <= len(regions))
        group = regions[offset : offset + len(faces)]
        for face_index, (face_occurrence, region) in enumerate(zip(faces, group, strict=True)):
            inventory.check_handle("shells", shell, shell_reversed, region.shell, model)
            face, face_reversed = _oriented(face_occurrence)
            _visit_face(
                inventory,
                region,
                face,
                face_reversed ^ shell_reversed,
                (shell_index, face_index),
                model,
                uses_by_edge,
                plate=plate,
            )
        groups.append(group)
        offset += len(faces)
    _require(offset == len(regions))
    inventory.check_complete()
    _check_pairs(uses_by_edge)
    return tuple(groups)


def _reconcile_evidence(
    model: arris.Model,
    body: arris.Body,
    native_json: str,
    evidence: arris.TrimEvidence,
    *,
    plate: bool,
) -> tuple[tuple[arris.TrimRegion, ...], ...] | None:
    if not evidence.complete or evidence.reason is not None or evidence.entity is not None:
        return None
    try:
        return _reconcile(model, body, _Inventory(native_json), evidence.regions, plate=plate)
    except _Unproved:
        return None


def reconcile_cylinder_regions(
    model: arris.Model, body: arris.Body, native_json: str, evidence: arris.TrimEvidence
) -> tuple[tuple[arris.TrimRegion, ...], ...] | None:
    """Group cylinder regions by shell if they account for the checked body's native inventory."""
    return _reconcile_evidence(model, body, native_json, evidence, plate=False)


def reconcile_plate_regions(
    model: arris.Model, body: arris.Body, native_json: str, evidence: arris.TrimEvidence
) -> tuple[arris.TrimRegion, ...] | None:
    """Return the sole shell's regions if they account for the checked plate's native inventory."""
    groups = _reconcile_evidence(model, body, native_json, evidence, plate=True)
    return groups[0] if groups is not None else None
