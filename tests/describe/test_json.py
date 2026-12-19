"""The private JSON format preserves finite binary64 fields and local references."""

from __future__ import annotations

import math
import os
import struct
import sys
import tempfile
from pathlib import Path

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import ValidationError

from arris_gym.describe._json import decode, encode
from arris_gym.describe._records import DescriptionFrame, FaceGraph, SurfaceFrame, SurfaceRecord
from arris_gym.sandbox._program import write_frame
from arris_gym.sandbox.outcome import Measures, Status

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/reconstruction/description-v1.json"


def test_hand_authored_description() -> None:
    data = _FIXTURE.read_bytes().removesuffix(b"\n")
    description = decode(data)
    expected_faces = (
        SurfaceRecord(
            kind="cylinder",
            frame=SurfaceFrame(
                origin=(-0.0, 0.0, 0.0),
                x=(1.0, 0.0, 0.0),
                y=(0.0, 1.0, 0.0),
                z=(0.0, 0.0, 1.0),
            ),
            origin=(-0.0, 0.0, 0.0),
            axis=(0.0, 0.0, 1.0),
            radius=1.0,
        ),
        SurfaceRecord(kind="nurbs"),
    )
    expected_measures = Measures(
        volume=1.0,
        area=2.0,
        centroid=(0.0, 0.0, 0.0),
        bounds=((-1.0, -1.0, 0.0), (1.0, 1.0, 1.0)),
        faces=2,
        shells=1,
        solids=1,
        genus=0,
        face_kinds=(("cylinder", 1), ("nurbs", 1)),
    )
    assert description.version == 1
    assert description.faces == expected_faces
    assert description.adjacency == ((0, 1),)
    assert description.measures == expected_measures
    frame = DescriptionFrame(
        status=Status.OK,
        message="private worker message",
        geometry=FaceGraph(faces=expected_faces, adjacency=((0, 1),)),
        measures=expected_measures,
        violations=(),
    )
    assert encode(frame) == data


@pytest.mark.parametrize(
    ("expected_field", "bad_field"),
    [
        (b'"version":1', b'"version":2'),
        (b'"version":1', b'"version":true'),
        (b'"version":1', b'"status":"ok","version":1'),
        (b'"version":1', b'"body":"private","version":1'),
        (b'"version":1', b'"program":"private","version":1'),
        (b'"version":1', b'"provenance":{},"version":1'),
        (b'"kind":"nurbs"', b'"kind":"nurbs","id":43'),
        (b'"kind":"nurbs"', b'"kind":"nurbs","radius":1.0'),
        (b'"kind":"nurbs"', b'"kind":"nurbs","radius":null'),
        (b'"radius":1.0', b'"radius":true'),
        (b'"radius":1.0', b'"radius":"1.0"'),
        (b'"radius":1.0', b'"radius":null'),
        (b'"radius":1.0', b'"radius":NaN'),
        (b'"radius":1.0', b'"radius":Infinity'),
        (b'"radius":1.0', b'"radius":-Infinity'),
        (b'"volume":1.0', b'"volume":NaN'),
        (b'"volume":1.0', b'"volume":Infinity'),
        (b'"volume":1.0', b'"volume":-Infinity'),
        (b'"volume":1.0', b'"volume":1e999'),
        (b'"faces":2', b'"faces":1'),
        (b'"adjacency":[[0,1]]', b'"adjacency":[[0,2]]'),
        (b'"adjacency":[[0,1]]', b'"adjacency":[[-1,1]]'),
        (b'"adjacency":[[0,1]]', b'"adjacency":[[1,0]]'),
        (b'"adjacency":[[0,1]]', b'"adjacency":[[0,0]]'),
        (b'"adjacency":[[0,1]]', b'"adjacency":[[0,1],[0,1]]'),
    ],
)
def test_reader_rejects_bad_fields_and_references(expected_field: bytes, bad_field: bytes) -> None:
    data = _FIXTURE.read_bytes()
    assert data.count(expected_field) == 1
    with pytest.raises(ValidationError):
        decode(data.replace(expected_field, bad_field))


@pytest.mark.parametrize(
    ("expected_field", "bad_field"),
    [
        (b'"version":1', b'"version":2,"version":1'),
        (b'"radius":1.0', b'"radius":NaN,"radius":1.0'),
        (b'"x":[1.0,0.0,0.0]', b'"x":[1.0,0.0,0.0],"x":[1.0,0.0,0.0]'),
    ],
)
def test_reader_rejects_duplicate_keys(expected_field: bytes, bad_field: bytes) -> None:
    data = _FIXTURE.read_bytes()
    assert data.count(expected_field) == 1
    with pytest.raises(ValueError, match="duplicate description key"):
        decode(data.replace(expected_field, bad_field))


def test_encoder_refuses_failed_worker_frame() -> None:
    frame = DescriptionFrame(
        status=Status.RUNTIME, message="unreadable", geometry=None, measures=None, violations=()
    )
    with pytest.raises(ValueError, match="requires a checked body"):
        encode(frame)


@given(value=st.floats(allow_nan=False, allow_infinity=False, width=64))
@example(value=0.0)
@example(value=-0.0)
@example(value=math.ulp(0.0))
@example(value=-math.ulp(0.0))
@example(value=1.0)
@example(value=math.nextafter(1.0, math.inf))
@example(value=sys.float_info.max)
@example(value=-sys.float_info.max)
def test_binary64_bits_survive_worker_transport_and_description(value: float) -> None:
    point = (value, value, value)
    surface_frame = SurfaceFrame(origin=point, x=point, y=point, z=point)
    cone = SurfaceRecord(
        kind="cone",
        frame=surface_frame,
        origin=point,
        axis=point,
        radius=value,
        half_angle=value,
    )
    plane = SurfaceRecord(kind="plane", frame=surface_frame, origin=point, normal=point)
    torus = SurfaceRecord(
        kind="torus",
        frame=surface_frame,
        origin=point,
        axis=point,
        major_radius=value,
        minor_radius=value,
    )
    measures = Measures(
        volume=value,
        area=value,
        centroid=point,
        bounds=(point, point),
        faces=3,
        shells=1,
        solids=1,
        genus=0,
        face_kinds=(("cone", 1), ("plane", 1), ("torus", 1)),
    )
    frame = DescriptionFrame(
        status=Status.OK,
        message="",
        measures=measures,
        violations=(),
        geometry=FaceGraph(faces=(cone, plane, torus), adjacency=()),
    )
    with tempfile.TemporaryFile() as result:
        write_frame(result.fileno(), frame, os.getpid())
        result.seek(0)
        data = result.read()
    worker_result = DescriptionFrame.model_validate_json(data)
    assert worker_result.geometry is not None
    assert worker_result.measures is not None
    description = decode(encode(worker_result))
    for recovered, recovered_measures in (
        (worker_result.geometry.faces, worker_result.measures),
        (description.faces, description.measures),
    ):
        for face, kind, n in zip(recovered, ("cone", "plane", "torus"), (20, 18, 20), strict=True):
            assert face.order_key() == (kind, struct.pack(f">{n}d", *((value,) * n)))
        assert recovered[0].normal is None
        assert recovered[0].major_radius is None
        assert recovered[0].minor_radius is None
        actual = (
            recovered_measures.volume,
            recovered_measures.area,
            *recovered_measures.centroid,
            *recovered_measures.bounds[0],
            *recovered_measures.bounds[1],
        )
        assert struct.pack(">11d", *actual) == struct.pack(">11d", *((value,) * 11))
