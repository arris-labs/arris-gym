"""Rebuild the authored parts from description bytes alone, through the sandbox."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from test_extract import _axis_offsets, _plate_adjacency

from arris_gym import run
from arris_gym.describe._extract import extract
from arris_gym.describe._json import decode, encode
from arris_gym.describe._records import DescriptionFrame, FaceGraph
from arris_gym.sandbox._zygote import Zygote
from arris_gym.sandbox.outcome import ExecResult, Status

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/reconstruction"
_PLATES = (("plate-4001", 4.001), ("plate-4002", 4.002))
_Z = (0.0, 0.0, 1.0)
_IMPORT = "from arris.build import Solid\n"


def _plane_positions(graph: FaceGraph, axis: int) -> list[float]:
    positions = []
    for face in graph.faces:
        if face.kind == "plane":
            assert face.normal is not None
            assert face.origin is not None
            if abs(face.normal[axis]) == 1.0:
                positions.append(face.origin[axis])
    return sorted(positions)


def _rebuild_program(data: bytes) -> str:
    """Recover an axis-aligned plate with two through bores or a vertical cylinder."""
    description = decode(data)
    cylinders = [face for face in description.faces if face.kind == "cylinder"]
    z0, z1 = _plane_positions(description, 2)
    height = z1 - z0
    calls = []
    if len(cylinders) == 1:
        (cylinder,) = cylinders
        assert cylinder.origin is not None
        assert cylinder.axis == _Z
        assert cylinder.radius is not None
        x, y, _ = cylinder.origin
        return (
            _IMPORT
            + f"result = Solid.cylinder({(x, y, z0)!r}, {_Z!r}, {cylinder.radius!r}, {height!r})\n"
        )

    assert len(cylinders) == 2
    x0, x1 = _plane_positions(description, 0)
    y0, y1 = _plane_positions(description, 1)
    calls.append(f"plate = Solid.box({(x0, y0, z0)!r}, {(x1, y1, z1)!r})")
    for index, cylinder in enumerate(sorted(cylinders, key=lambda face: face.origin or ())):
        assert cylinder.origin is not None
        assert cylinder.axis == _Z
        assert cylinder.radius is not None
        x, y, _ = cylinder.origin
        # Extend one plate thickness past each cap to make a through cut.
        start = (x, y, z0 - height)
        calls.append(
            f"bore{index} = Solid.cylinder({start!r}, {_Z!r}, {cylinder.radius!r}, {3 * height!r})"
        )
    calls.append("result = plate.cut(bore0, bore1)")
    return _IMPORT + "\n".join(calls) + "\n"


def _frame(worker: Zygote, result: ExecResult) -> DescriptionFrame:
    assert result.status is Status.OK, result.message
    assert result.body is not None
    frame = extract(worker, result.body.data)
    assert frame.status is Status.OK, frame.message
    assert isinstance(frame, DescriptionFrame)
    return frame


def _check_plate(frame: DescriptionFrame, offset: float) -> None:
    assert frame.geometry is not None
    assert frame.measures is not None
    graph = frame.geometry
    assert tuple(face.kind for face in graph.faces) == ("cylinder",) * 2 + ("plane",) * 6
    assert [_plane_positions(graph, axis) for axis in range(3)] == [
        [-10.0, 10.0],
        [-10.0, 10.0],
        [-1.0, 1.0],
    ]
    assert _axis_offsets(graph) == (
        struct.pack(">d", -offset),
        struct.pack(">d", offset),
    )
    assert graph.adjacency == _plate_adjacency(graph)
    assert len(graph.adjacency) == 16
    assert frame.measures.genus == 2
    assert frame.measures.volume == pytest.approx(800 - 4 * math.pi)
    assert frame.measures.area == pytest.approx(960 + 4 * math.pi)


def _check_cylinder(frame: DescriptionFrame) -> None:
    assert frame.geometry is not None
    assert frame.measures is not None
    graph = frame.geometry
    assert tuple(face.kind for face in graph.faces) == ("cylinder", "plane", "plane")
    cylinder = graph.faces[0]
    assert cylinder.origin == (0.0, 0.0, 0.0)
    assert cylinder.axis == _Z
    assert cylinder.radius == 2.0
    assert _plane_positions(graph, 2) == [0.0, 3.0]
    assert graph.adjacency == ((0, 1), (0, 2))
    assert frame.measures.genus == 0
    assert frame.measures.volume == pytest.approx(12 * math.pi)
    assert frame.measures.area == pytest.approx(20 * math.pi)


def _outcome_row(
    slug: str, result: ExecResult, adjacency: tuple[tuple[int, int], ...] | None
) -> bytes:
    return json.dumps(
        {
            "fixture": slug,
            "source": f"{slug}/program.py",
            "licence": "MIT",
            "program_sha256": result.program_sha256,
            "dialect": result.dialect.value,
            "status": result.status.value,
            "message": result.message,
            "arris": result.versions.arris,
            "numpy": result.versions.numpy,
            "measures": result.measures.model_dump() if result.measures is not None else None,
            "adjacency": adjacency,
        },
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _fixture_digests() -> dict[str, str]:
    descriptions = []
    outcome_rows = []
    with Zygote() as worker, Zygote() as repeat_worker:
        for slug, offset in (*_PLATES, ("cylinder", None)):
            program = (_FIXTURES / slug / "program.py").read_text(encoding="utf-8")
            target = run(program)
            frame = _frame(worker, target)
            data = encode(frame)
            assert encode(_frame(repeat_worker, target)) == data
            rebuilt = run(_rebuild_program(data))
            rebuilt_frame = _frame(worker, rebuilt)
            if offset is None:
                _check_cylinder(frame)
                _check_cylinder(rebuilt_frame)
            else:
                assert round(offset, 2) == 4.0
                _check_plate(frame, offset)
                _check_plate(rebuilt_frame, offset)
            assert rebuilt_frame.geometry is not None
            descriptions.append(data)
            outcome_rows.append(_outcome_row(slug, rebuilt, rebuilt_frame.geometry.adjacency))

    invalid = run((_FIXTURES / "syntax/program.py").read_text(encoding="utf-8"))
    assert invalid.status is Status.SYNTAX
    assert invalid.body is None
    assert invalid.measures is None
    outcome_rows.append(_outcome_row("syntax", invalid, None))
    assert len(descriptions) == len(set(descriptions)) == 3
    # The boundary distinction survives removal of all measured values.
    left, right = (decode(data).faces for data in descriptions[:2])
    assert left != right
    assert len(outcome_rows) == 4
    return {
        "descriptions_sha256": hashlib.sha256(b"\n".join(descriptions) + b"\n").hexdigest(),
        "outcomes_sha256": hashlib.sha256(b"\n".join(outcome_rows) + b"\n").hexdigest(),
    }


def test_frozen_reconstructions_and_outcome_digests() -> None:
    actual = _fixture_digests()
    pinned = json.loads((_FIXTURES / "digests.json").read_bytes())
    assert actual == {
        "descriptions_sha256": pinned["descriptions_sha256"],
        "outcomes_sha256": pinned["outcomes_sha256"],
    }


# Leave at least a quarter millimetre of material to the other bore and to
# the box's edge. Both endpoints fit without approaching kernel tolerances.
@given(offset=st.floats(1.25, 8.75, width=64))
@settings(max_examples=30, deadline=None)
def test_rebuild_preserves_generated_hole_offsets(offset: float) -> None:
    program = _IMPORT + (
        "plate = Solid.box((-10, -10, -1), (10, 10, 1))\n"
        f"left = Solid.cylinder({(-offset, 0, -2)!r}, (0, 0, 1), 1, 4)\n"
        f"right = Solid.cylinder({(offset, 0, -2)!r}, (0, 0, 1), 1, 4)\n"
        "result = plate.cut(left, right)\n"
    )
    with Zygote() as worker:
        data = encode(_frame(worker, run(program)))
        rebuilt_frame = _frame(worker, run(_rebuild_program(data)))
        _check_plate(rebuilt_frame, offset)
