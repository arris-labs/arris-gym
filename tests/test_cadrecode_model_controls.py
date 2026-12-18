"""Verify the hand-computed frame, distance and volume controls for ADR-0053."""

from __future__ import annotations

import hashlib
import json
import math
import platform
from collections import Counter
from fractions import Fraction
from importlib.metadata import distribution
from itertools import pairwise
from pathlib import Path
from typing import TypedDict, cast

import numpy as np
import pytest

from _cadrecode_capture import FaceMesh, Point, ReferenceMesh, SolidMesh, Stage
from _cadrecode_metrics import (
    _chamfer,
    _coordinates,
    _mesh_iou,
    _prediction_coordinates,
    _reference_coordinates,
    _seed,
    _surface_points,
    grade_meshes,
)
from _cadrecode_sampling import CadrilleCloudRecipe, CloudTransform
from arris_gym.reward._surface import nearest_squared

type _Box = tuple[Point, Point]


class _Frame(TypedDict):
    world_bounds_mm: _Box
    center_mm: Point
    cloud_units_per_mm: float
    generated_bounds: _Box
    metric_bounds: _Box


class _Chamfer(TypedDict):
    reference: list[Point]
    prediction: list[Point]
    directional_means: list[float]
    distance_times_1000: float


class _Iou(TypedDict):
    reference: list[_Box]
    prediction: list[_Box]
    intersection_volume: float
    union_volume: float
    iou_ratio: tuple[int, int]


class _Validity(TypedDict):
    vertices: list[Point]
    triangles: list[tuple[int, int, int]]
    unpaired_edges: int
    signed_volume_times_6: float
    has_surface_area: bool
    valid_for_iou: bool


class _Controls(TypedDict):
    frame: _Frame
    chamfer: list[_Chamfer]
    iou: list[_Iou]
    validity: list[_Validity]


_PATH = Path(__file__).parent / "fixtures" / "cadrecode-model" / "metric-controls.json"
_CONTROLS = cast(_Controls, json.loads(_PATH.read_bytes()))
_CADRILLE_BOX = _PATH.parent.parent / "cadrille" / "frames" / "displaced-box"


def _triangulated_box(bounds: _Box) -> SolidMesh:
    lo, hi = bounds
    x, y, z = lo
    u, v, w = hi
    vertices = (
        (x, y, z),
        (u, y, z),
        (u, v, z),
        (x, v, z),
        (x, y, w),
        (u, y, w),
        (u, v, w),
        (x, v, w),
    )
    quads = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    return SolidMesh(
        faces=tuple(
            FaceMesh(
                vertices=(vertices[a], vertices[b], vertices[c], vertices[d]),
                triangles=((0, 1, 2), (0, 2, 3)),
                triangle_count=2,
            )
            for a, b, c, d in quads
        ),
        face_count=6,
    )


def _box_mesh(boxes: list[_Box]) -> ReferenceMesh:
    return ReferenceMesh(solids=tuple(_triangulated_box(box) for box in boxes))


def test_reference_scale_and_translation_agree_in_both_frames() -> None:
    """The same prediction lands on all bounds in world and metric coordinates."""
    frame = _CONTROLS["frame"]
    cx, cy, cz = frame["center_mm"]
    transform = CloudTransform(
        center_mm=(cx, cy, cz), cloud_units_per_mm=frame["cloud_units_per_mm"]
    )
    world = np.array(frame["world_bounds_mm"])
    generated = np.array(frame["generated_bounds"])
    metric = np.array(frame["metric_bounds"])
    np.testing.assert_array_equal(world, transform.to_world(generated / 50))
    np.testing.assert_array_equal(metric, _reference_coordinates(world, transform))
    np.testing.assert_array_equal(metric, _prediction_coordinates(generated))


def test_cadrille_displaced_box_scores_exact_mesh_iou_in_shared_metric_coordinates() -> None:
    expected = json.loads((_CADRILLE_BOX / "expected.json").read_bytes())
    recipe = CadrilleCloudRecipe()
    transform = CloudTransform(
        center_mm=expected["center_mm"], cloud_units_per_mm=expected["cloud_units_per_mm"]
    )
    world = np.array(expected["world_bounds_mm"])
    generated = np.array(expected["generated_bounds"])
    np.testing.assert_array_equal(
        world, transform.to_world(generated / recipe.prediction_units_per_cloud_unit)
    )
    metric = np.array(expected["metric_bounds"])
    np.testing.assert_array_equal(metric, _reference_coordinates(world, transform))
    np.testing.assert_array_equal(metric, _prediction_coordinates(generated, recipe))
    grade = grade_meshes(
        Stage(status="ok", payload=_box_mesh([expected["world_bounds_mm"]])),
        Stage(status="ok", payload=_box_mesh([expected["generated_bounds"]])),
        reference_sha256="1" * 64,
        prediction_sha256="2" * 64,
        transform=transform,
        revision="controls",
        stem="0",
        cloud_recipe=recipe,
    )
    assert grade.recipe.id == "cadrille-shared-frame-mesh-v1"
    assert grade.chamfer.status == "ok", grade.chamfer.message
    assert grade.iou.status == "ok", grade.iou.message
    assert grade.iou.payload == expected["mesh_iou"]


def test_chamfer_controls_sum_means_of_squared_distances() -> None:
    """Coincident, displaced and unequal samples exercise both directions."""
    for control in _CONTROLS["chamfer"]:
        a = np.array(control["reference"], dtype=np.float64)
        b = np.array(control["prediction"], dtype=np.float64)
        forward = math.fsum(nearest_squared(a, b).tolist()) / len(a)
        backward = math.fsum(nearest_squared(b, a).tolist()) / len(b)
        assert [forward, backward] == control["directional_means"]
        assert 1000 * (forward + backward) == control["distance_times_1000"]
        assert _chamfer(a, b) == control["distance_times_1000"]


def test_box_controls_cover_overlap_and_complete_union() -> None:
    """All footprints agree in YZ, so intersect and unite their X intervals."""
    for control in _CONTROLS["iou"]:
        reference = control["reference"]
        prediction = control["prediction"]
        bounds = reference + prediction
        x_sections = sorted({point[0] for box in bounds for point in box})
        lo, hi = reference[0]
        assert all((lo[1:], hi[1:]) == (a[1:], b[1:]) for a, b in bounds)
        yz_area = Fraction(hi[1] - lo[1]) * Fraction(hi[2] - lo[2])
        intersection = Fraction()
        union = Fraction()
        for start, end in pairwise(x_sections):
            in_reference = any(lo[0] <= start and end <= hi[0] for lo, hi in reference)
            in_prediction = any(lo[0] <= start and end <= hi[0] for lo, hi in prediction)
            section_volume = Fraction(end - start) * yz_area
            if in_reference or in_prediction:
                union += section_volume
            if in_reference and in_prediction:
                intersection += section_volume
        assert intersection == control["intersection_volume"]
        assert union == control["union_volume"]
        assert intersection / union == Fraction(*control["iou_ratio"])
        ref_mesh = _coordinates(_box_mesh(reference), lambda xyz: xyz)
        pred_mesh = _coordinates(_box_mesh(prediction), lambda xyz: xyz)
        assert _mesh_iou(ref_mesh, pred_mesh) == pytest.approx(float(intersection / union))


def test_nested_cube_mesh_grade_is_exact() -> None:
    """Concentric dyadic cubes give an exact IoU of the cube of their side ratio."""
    path = _PATH.parent.parent / "regression" / "cadrecode-mesh-volume" / "expected.json"
    expected = json.loads(path.read_bytes())
    outer = float(expected["reference_half_side"])
    inner = float(expected["prediction_half_side"])
    reference = _box_mesh([((-outer, -outer, -outer), (outer, outer, outer))])
    prediction = _box_mesh([((-inner, -inner, -inner), (inner, inner, inner))])
    measure = grade_meshes(
        Stage[ReferenceMesh](status="ok", payload=reference),
        Stage[ReferenceMesh](status="ok", payload=prediction),
        reference_sha256="1" * 64,
        prediction_sha256="2" * 64,
        transform=CloudTransform(
            center_mm=(0, 0, 0), cloud_units_per_mm=expected["cloud_units_per_mm"]
        ),
        revision="controls",
        stem="0",
    )
    iou = Fraction(*expected["iou"])
    assert iou == (Fraction(inner) / Fraction(outer)) ** 3
    assert measure.iou.status == "ok", measure.iou.message
    assert measure.iou.payload == float(iou)


@pytest.mark.xfail(
    platform.machine() == "aarch64"
    and distribution("manifold3d").read_text("direct_url.json") is None,
    reason="the aarch64 Manifold wheel moves the Cadrille prism intersection by one ULP",
)
def test_cadrille_prism_intersection_has_exact_section_iou() -> None:
    """Two prisms over the same x interval have the IoU of their yz sections."""
    path = _PATH.parent.parent / "regression" / "cadrille-mesh-intersection" / "expected.json"
    expected = json.loads(path.read_bytes())
    meshes = []
    for side in ("reference", "prediction"):
        vertices = np.asarray(expected[side]["vertices"], dtype=np.float64)
        triangles = np.asarray(expected[side]["triangles"], dtype=np.intp)
        solid = ((vertices, triangles),)
        meshes.append((solid,))
    reference, prediction = meshes
    assert _mesh_iou(reference, prediction) == float(Fraction(expected["exact_iou"]))


def test_invalidity_controls_preserve_surface_and_volume_evidence() -> None:
    """A missing face or inward winding invalidates volume even with surface area."""
    for control in _CONTROLS["validity"]:
        triangles = np.array(control["triangles"])
        vertices = np.array(control["vertices"])
        a, b, c = np.moveaxis(vertices[triangles], 1, 0)
        directed_edges = Counter(
            (start, end)
            for i, j, k in control["triangles"]
            for start, end in ((i, j), (j, k), (k, i))
        )
        unpaired = directed_edges - Counter({(j, i): n for (i, j), n in directed_edges.items()})
        volume_times_6 = float(np.sum(a * np.cross(b, c)))
        has_surface = bool(np.any(np.cross(b - a, c - a)))
        assert unpaired.total() == control["unpaired_edges"]
        assert volume_times_6 == control["signed_volume_times_6"]
        assert has_surface is control["has_surface_area"]
        assert (not unpaired and volume_times_6 > 0) is control["valid_for_iou"]
        face = FaceMesh(
            vertices=tuple(control["vertices"]),
            triangles=tuple(control["triangles"]),
            triangle_count=len(control["triangles"]),
        )
        reference = ReferenceMesh(solids=(SolidMesh(faces=(face,), face_count=1),))
        grade = grade_meshes(
            Stage[ReferenceMesh](status="ok", payload=reference),
            Stage[ReferenceMesh](status="ok", payload=reference),
            reference_sha256="1" * 64,
            prediction_sha256="2" * 64,
            transform=CloudTransform(center_mm=(0, 0, 0), cloud_units_per_mm=0.02),
            revision="controls",
            stem="0",
        )
        if control["valid_for_iou"]:
            assert grade.iou.status == "ok", grade.iou.message
            assert grade.iou.payload == 1
        else:
            assert grade.iou.status == "failed"
        assert (grade.chamfer.status == "ok") is has_surface


def test_solid_union_preserves_inner_shell_and_refuses_vertex_contact() -> None:
    outer, inner = _box_mesh(
        [((0, 0, 0), (1, 1, 1)), ((0.25, 0.25, 0.25), (0.75, 0.75, 0.75))]
    ).solids
    inner_reversed = tuple(
        face.model_copy(update={"triangles": tuple((a, c, b) for a, b, c in face.triangles)})
        for face in inner.faces
    )
    hollow = ReferenceMesh(solids=(SolidMesh(faces=outer.faces + inner_reversed, face_count=12),))
    solid = ReferenceMesh(solids=(outer,))
    assert _mesh_iou(
        _coordinates(hollow, lambda xyz: xyz), _coordinates(solid, lambda xyz: xyz)
    ) == pytest.approx(7 / 8)

    touching = _triangulated_box(((1, 1, 1), (2, 2, 2)))
    pinched = ReferenceMesh(solids=(SolidMesh(faces=outer.faces + touching.faces, face_count=12),))
    with pytest.raises(ValueError, match="non-manifold vertex"):
        _mesh_iou(_coordinates(pinched, lambda xyz: xyz), _coordinates(solid, lambda xyz: xyz))


def test_face_local_welding_uses_eight_decimal_places_with_ties_to_even() -> None:
    box = _triangulated_box(((0, 0, 0), (1, 1, 1)))
    unchanged = _coordinates(ReferenceMesh(solids=(box,)), lambda xyz: xyz)

    def offset_side(offset: float) -> ReferenceMesh:
        side = box.faces[-1]
        shifted_side = side.model_copy(
            update={"vertices": tuple((x + offset, y, z) for x, y, z in side.vertices)}
        )
        return ReferenceMesh(
            solids=(box.model_copy(update={"faces": (*box.faces[:-1], shifted_side)}),)
        )

    at_tie = _coordinates(offset_side(0.5e-8), lambda xyz: xyz)
    assert _mesh_iou(at_tie, unchanged) == 1
    outside_key = _coordinates(offset_side(0.6e-8), lambda xyz: xyz)
    with pytest.raises(ValueError, match="open boundary"):
        _mesh_iou(outside_key, unchanged)


def test_seeded_reference_and_prediction_samples_repeat_and_are_independent() -> None:
    path = "cadrecode-v1-demo-mesh-v1:controls/0/reference"
    seed = int.from_bytes(hashlib.sha256(path.encode()).digest()[:8], "big")
    assert _seed("controls", "0", "reference") == seed
    assert _seed("controls", "1", "reference") != seed
    mesh = _coordinates(_box_mesh([((0, 0, 0), (1, 1, 1)), ((3, 0, 0), (4, 1, 1))]), lambda p: p)
    reference = _surface_points(mesh, seed)
    assert reference.shape == (8192, 3)
    assert np.any(reference[:, 0] <= 1)
    assert np.any(reference[:, 0] >= 3)
    np.testing.assert_array_equal(reference, _surface_points(mesh, seed))
    prediction = _surface_points(mesh, _seed("controls", "0", "prediction"))
    assert not np.array_equal(reference, prediction)


@pytest.mark.xfail(
    strict=True, reason="Manifold 3.1.1 makes the intersection larger than the coincident inputs"
)
def test_cadrille_coincident_prism_mesh_iou_is_one() -> None:
    """A split side and different triangle diagonals preserve the prism's volume."""
    path = _PATH.parent.parent / "regression" / "cadrille-mesh-coincident-prism" / "expected.json"
    expected = json.loads(path.read_bytes())
    recipe = CadrilleCloudRecipe()
    meshes: list[Stage[ReferenceMesh]] = []
    for side, scale in (
        ("reference", 2),
        ("prediction", 2 * recipe.prediction_units_per_cloud_unit),
    ):
        vertices = tuple(
            ((x - 0.5) * scale, (y - 0.5) * scale, (z - 0.5) * scale)
            for x, y, z in expected[side]["vertices"]
        )
        triangles = tuple(tuple(face) for face in expected[side]["triangles"])
        face = FaceMesh(vertices=vertices, triangles=triangles, triangle_count=len(triangles))
        mesh = ReferenceMesh(solids=(SolidMesh(faces=(face,), face_count=1),))
        meshes.append(Stage[ReferenceMesh](status="ok", payload=mesh))
    reference, prediction = meshes
    grade = grade_meshes(
        reference,
        prediction,
        reference_sha256=None,
        prediction_sha256=None,
        transform=CloudTransform(center_mm=(0, 0, 0), cloud_units_per_mm=1),
        revision="controls",
        stem="685",
        cloud_recipe=recipe,
    )
    assert grade.iou.status == "ok", grade.iou.message
    assert grade.iou.payload == expected["iou"]
