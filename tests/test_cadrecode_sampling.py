"""Closed-form controls for the original CAD-Recode model's frozen cloud."""

from __future__ import annotations

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from _cadrecode_capture import FaceMesh, Point, ReferenceMesh, SolidMesh
from _cadrecode_sampling import CloudRecipe, cloud_seed, sample_cloud

# Three rounded float32 components determine the normal's reconstructed length.
_FLOAT32_ROUNDING = 4 * float(np.finfo(np.float32).eps)
_FLOAT64_ROUNDING = 4 * float(np.finfo(np.float64).eps)


def _box(lo: Point, hi: Point) -> SolidMesh:
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    vertices = (
        (x0, y0, z0),
        (x1, y0, z0),
        (x1, y1, z0),
        (x0, y1, z0),
        (x0, y0, z1),
        (x1, y0, z1),
        (x1, y1, z1),
        (x0, y1, z1),
    )
    faces = tuple(
        FaceMesh(
            vertices=tuple(vertices[i] for i in corners),
            triangles=((0, 1, 2), (0, 2, 3)),
            triangle_count=2,
        )
        for corners in (
            (0, 3, 2, 1),  # -Z
            (4, 5, 6, 7),  # +Z
            (0, 1, 5, 4),  # -Y
            (3, 7, 6, 2),  # +Y
            (0, 4, 7, 3),  # -X
            (1, 2, 6, 5),  # +X
        )
    )
    return SolidMesh(faces=faces, face_count=len(faces))


def _cloud(payload: bytes) -> np.ndarray[tuple[int, int], np.dtype[np.float32]]:
    recipe = CloudRecipe()
    return np.frombuffer(payload, dtype=recipe.dtype).reshape(recipe.shape)


def test_translated_boxes_keep_world_axes_placement_and_scale() -> None:
    pieces: tuple[tuple[Point, Point], ...] = (
        ((7, -13, 19), (9, -10, 24)),
        ((13, -17, 27), (19, -6, 35)),
    )
    mesh = ReferenceMesh(solids=tuple(_box(lo, hi) for lo, hi in pieces))
    seed = cloud_seed("166")
    transform, frozen = sample_cloud(mesh, seed)
    assert sample_cloud(mesh, seed) == (transform, frozen)
    assert sample_cloud(mesh, cloud_seed("167"))[1] != frozen
    assert len(frozen) == 256 * 6 * 4
    cloud = _cloud(frozen)
    assert np.isfinite(cloud).all()

    vertices = np.array([v for s in mesh.solids for face in s.faces for v in face.vertices])
    norm_vertices = transform.to_cloud(vertices)
    assert tuple(norm_vertices.min(axis=0)) == (-0.75, -0.6875, -1.0)
    assert tuple(norm_vertices.max(axis=0)) == (0.75, 0.6875, 1.0)
    np.testing.assert_array_equal(transform.to_world(norm_vertices), vertices)
    assert transform.center_mm == (13.0, -11.5, 27.0)
    assert transform.cloud_units_per_mm == 0.125
    assert CloudRecipe().prediction_units_per_cloud_unit == 50
    assert list(map(tuple, cloud[:, :3])) == sorted(
        map(tuple, cloud[:, :3]), key=lambda xyz: (xyz[2], xyz[1], xyz[0])
    )

    world = transform.to_world(cloud[:, :3].astype(np.float64))
    normals = cloud[:, 3:]
    memberships = []
    for lo, hi in pieces:
        inside = ((world >= lo) & (world <= hi)).all(axis=1)
        assert inside.any()
        memberships.append(inside)
        on_face = ((world == lo) & (normals == -1)) | ((world == hi) & (normals == 1))
        assert on_face[inside].sum(axis=1).tolist() == [1] * int(inside.sum())
    assert np.logical_or.reduce(memberships).all()
    np.testing.assert_array_equal(np.count_nonzero(normals, axis=1), np.ones(len(cloud)))


@given(
    st.tuples(*(st.integers(-1000, 1000) for _ in range(3))),
    st.tuples(*(st.integers(1, 1000) for _ in range(3))),
)
def test_transform_round_trips_translated_mesh_vertices(
    lo: tuple[int, int, int], lengths: tuple[int, int, int]
) -> None:
    hi = tuple(start + length for start, length in zip(lo, lengths, strict=True))
    mesh = ReferenceMesh(solids=(_box(lo, (hi[0], hi[1], hi[2])),))
    transform, _ = sample_cloud(mesh, cloud_seed("0"))
    vertices = np.array([v for face in mesh.solids[0].faces for v in face.vertices])
    bound = _FLOAT64_ROUNDING * max(abs(vertices).max(), max(lengths))
    normalized = transform.to_cloud(vertices)
    np.testing.assert_allclose(transform.to_world(normalized), vertices, atol=bound, rtol=0)


def test_area_weights_and_oblique_unit_normals() -> None:
    # Parallel triangles have areas in ratio 1:9 and are separated along X.
    # One duplicate-coordinate triangle has zero weight. An unreferenced
    # vertex beyond the large triangle has no effect on the bounds or cloud.
    small = FaceMesh(
        vertices=((0, 0, 0), (1, 1, 0), (0, 1, 1), (0, 0, 0), (100, 100, 100)),
        triangles=((0, 1, 2), (0, 1, 3)),
        triangle_count=2,
    )
    large = FaceMesh(
        vertices=((8, 0, 0), (11, 3, 0), (8, 3, 3)),
        triangles=((0, 1, 2),),
        triangle_count=1,
    )
    mesh = ReferenceMesh(solids=tuple(SolidMesh(faces=(f,), face_count=1) for f in (small, large)))
    seed = cloud_seed("152")
    transform, payload = sample_cloud(mesh, seed)
    assert transform.center_mm == (5.5, 1.5, 1.5)
    data = _cloud(payload)
    first_draws = np.random.Generator(np.random.PCG64(seed)).random(256)
    assert np.count_nonzero(data[:, 0] < 0) == np.count_nonzero(first_draws < 0.1)
    expected = np.tile([1, -1, 1], (256, 1)) / np.sqrt(3.0)
    np.testing.assert_allclose(data[:, 3:], expected, atol=_FLOAT32_ROUNDING, rtol=0)
    normals = data[:, 3:].astype(np.float64)
    lengths = np.sqrt((normals * normals).sum(axis=1))
    np.testing.assert_allclose(lengths, 1.0, atol=_FLOAT32_ROUNDING, rtol=0)


def test_a_mesh_face_with_no_area_withholds_the_cloud() -> None:
    collinear = FaceMesh(
        vertices=((7, 0, 0), (8, 0, 0), (9, 0, 0)),
        triangles=((0, 1, 2),),
        triangle_count=1,
    )
    mesh = ReferenceMesh(
        solids=(_box((0, 0, 0), (2, 3, 5)), SolidMesh(faces=(collinear,), face_count=1))
    )
    with pytest.raises(ValueError, match="face has no area"):
        sample_cloud(mesh, cloud_seed("0"))


def test_mesh_with_no_extent_withholds_the_cloud() -> None:
    point = FaceMesh(vertices=((1, 1, 1),) * 3, triangles=((0, 1, 2),), triangle_count=1)
    mesh = ReferenceMesh(solids=(SolidMesh(faces=(point,), face_count=1),))
    with pytest.raises(ValueError, match="mesh has no extent"):
        sample_cloud(mesh, cloud_seed("0"))
