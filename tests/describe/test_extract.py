"""Reconstruction surface data crosses the isolated body job after a full check."""

from __future__ import annotations

import json
import math
import struct
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

from arris_gym import run
from arris_gym.describe._extract import extract
from arris_gym.describe._records import DescriptionFrame, FaceGraph, SurfaceRecord
from arris_gym.sandbox import _run
from arris_gym.sandbox._zygote import JobKind, Zygote
from arris_gym.sandbox.outcome import Measures, Status

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
_RECONSTRUCTION = _FIXTURES / "reconstruction"


@pytest.fixture
def zygote() -> Iterator[Zygote]:
    worker = Zygote()
    try:
        yield worker
    finally:
        worker.close()


def _body(program: str) -> bytes:
    result = run(program)
    assert result.status is Status.OK, result.message
    assert result.body is not None
    return result.body.data


def _program(slug: str) -> str:
    return (_RECONSTRUCTION / slug / "program.py").read_text()


def _checked(zygote: Zygote, body: bytes) -> tuple[FaceGraph, Measures]:
    result = extract(zygote, body)
    assert result.status is Status.OK, result.message
    assert isinstance(result, DescriptionFrame)
    assert result.geometry is not None
    assert result.measures is not None
    return result.geometry, result.measures


def _axis_offsets(graph: FaceGraph) -> tuple[bytes, ...]:
    offsets = []
    for face in graph.faces:
        if face.kind == "cylinder":
            assert face.origin is not None
            assert face.axis == (0.0, 0.0, 1.0)
            assert face.radius == 1.0
            assert face.origin[1] == 0.0
            assert face.frame is not None
            assert face.frame.origin == face.origin
            assert face.frame.z == face.axis
            offsets.append(face.origin[0])
    return tuple(struct.pack(">d", offset) for offset in sorted(offsets))


def _plate_adjacency(graph: FaceGraph) -> tuple[tuple[int, int], ...]:
    # Two box planes meet when their normals are perpendicular. Each bore
    # meets the two horizontal caps, and the bores never meet one another.
    pairs = []
    for low, face in enumerate(graph.faces):
        for high, other in enumerate(graph.faces[low + 1 :], low + 1):
            if face.normal is not None and other.normal is not None:
                dot = sum(a * b for a, b in zip(face.normal, other.normal, strict=True))
                if dot == 0.0:
                    pairs.append((low, high))
            elif (face.normal is not None and other.kind == "cylinder" and face.normal[2]) or (
                other.normal is not None and face.kind == "cylinder" and other.normal[2]
            ):
                pairs.append((low, high))
    return tuple(pairs)


def test_plate_pair_exposes_exact_axis_offsets_and_incidence(zygote: Zygote) -> None:
    records = []
    for slug, offset in (("plate-4001", 4.001), ("plate-4002", 4.002)):
        source = _program(slug)
        body = _body(source)
        graph, measures = _checked(zygote, body)
        assert tuple(face.kind for face in graph.faces) == ("cylinder",) * 2 + ("plane",) * 6
        assert _axis_offsets(graph) == (struct.pack(">d", -offset), struct.pack(">d", offset))
        assert round(offset, 2) == 4.0
        assert graph.adjacency == _plate_adjacency(graph)
        assert len(graph.adjacency) == 16
        assert measures.genus == 2
        assert measures.faces == 8
        assert measures.volume == pytest.approx(800 - 4 * math.pi)
        assert measures.area == pytest.approx(960 + 4 * math.pi)
        assert measures == run(source).measures
        records.append(graph.faces)
    assert records[0] != records[1]


def test_identical_surface_keys_keep_separate_incidence_across_fresh_workers(
    zygote: Zygote,
) -> None:
    body = _body(_program("tied-caps"))
    graph, measures = _checked(zygote, body)
    for height in (0.0, 2.0):
        caps = [
            index for index, face in enumerate(graph.faces) if face.origin == (0.0, 0.0, height)
        ]
        first, second = caps
        assert graph.faces[first].order_key() == graph.faces[second].order_key()
        for cap, side in zip(caps, (-1, 1), strict=True):
            neighbors = [b if a == cap else a for a, b in graph.adjacency if cap in (a, b)]
            assert len(neighbors) == 4
            for neighbor in neighbors:
                origin = graph.faces[neighbor].origin
                assert origin is not None
                assert side * origin[0] > 0
    assert (measures.faces, measures.shells, measures.solids, len(graph.adjacency)) == (
        12,
        2,
        2,
        24,
    )
    fresh_zygote = Zygote()
    try:
        for reader in (zygote, fresh_zygote):
            repeated, _ = _checked(reader, body)
            assert repeated.model_dump_json() == graph.model_dump_json()
    finally:
        fresh_zygote.close()


@pytest.mark.parametrize(
    ("construction", "kind", "parameters"),
    [
        (
            "Sketch(Workplane.XY(), Loop.ellipse((0, 0), (3, 0), 2)).extrude(4)",
            "elliptic_cylinder",
            {"major_radius": 3.0, "minor_radius": 2.0},
        ),
        (
            'Workplane.XZ().polygon([(0, 0), (2, 0), (1, 4), (0, 4)]).revolve("y", pi)',
            "cone",
            {"radius": 2.0, "half_angle": math.atan(1 / 4)},
        ),
        (
            'Workplane.XZ().start((0, -3)).arc_to((0, 3), tangent=(1, 0)).close().revolve("y", pi)',
            "sphere",
            {"radius": 3.0},
        ),
        (
            'Workplane.XZ().circle(1, center=(5, 0)).revolve("y", pi / 2)',
            "torus",
            {"major_radius": 5.0, "minor_radius": 1.0},
        ),
    ],
)
def test_curved_surface_fields(
    zygote: Zygote, construction: str, kind: str, parameters: dict[str, float]
) -> None:
    body = _body(
        "from math import pi\nfrom arris import Loop\nfrom arris.build import Sketch, Workplane\n"
        f"result = {construction}\n"
    )
    graph, _ = _checked(zygote, body)
    (face,) = (face for face in graph.faces if face.kind == kind)
    assert face.frame is not None
    assert face.origin == face.frame.origin == (0.0, 0.0, 0.0)
    assert face.axis == face.frame.z
    assert face.normal is None
    for name in ("radius", "major_radius", "minor_radius", "half_angle"):
        value = getattr(face, name)
        expected = parameters.get(name)
        if expected is None:
            assert value is None
        else:
            assert value == pytest.approx(expected)


def test_nurbs_exposes_only_kind(zygote: Zygote) -> None:
    program = (_FIXTURES / "lofts/disc-three-sections/program.py").read_text()
    graph, _ = _checked(zygote, _body(program))
    assert tuple(face for face in graph.faces if face.kind == "nurbs") == (
        SurfaceRecord(kind="nurbs"),
    )


@pytest.mark.parametrize("status", [Status.RUNTIME, Status.CHECKER_FAIL])
def test_failed_job_has_no_description_and_preserves_diagnostics(
    zygote: Zygote, status: Status
) -> None:
    if status is Status.CHECKER_FAIL:
        box = _body((_FIXTURES / "sandbox/ok-box/program.py").read_text())
        # Same displaced vertex as the existing checker fixture, submitted
        # directly as a CAD document for validation.
        body = box.replace(struct.pack("<d", 6.0), struct.pack("<d", 7.0), 1)
    else:
        body = b"not a body"
    frame = extract(zygote, body)
    assert isinstance(frame, DescriptionFrame)
    assert frame.status is status
    assert frame.geometry is None
    assert frame.measures is None

    ordinary = zygote.execute(
        JobKind.BODY,
        body,
        deadline=time.monotonic() + _run.DEFAULT_TIMEOUT,
        memory=_run.DEFAULT_MEMORY,
    )
    verdict = _run.body_verdict(ordinary, body, _run.DEFAULT_TIMEOUT)
    assert frame.status is verdict.status
    assert frame.message == verdict.message
    assert frame.violations == verdict.violations
    if status is Status.CHECKER_FAIL:
        expected = _FIXTURES / "sandbox/checker-fail-forged-vertex/expected.json"
        assert frame.violations == tuple(json.loads(expected.read_text())["violations"])
