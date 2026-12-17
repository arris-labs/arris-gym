"""Offline volumetric mesh IoU and scaled squared Chamfer for ADR-0053."""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable
from fractions import Fraction
from importlib.metadata import version
from typing import Final, Literal

import manifold3d as mf  # type: ignore[import-not-found]
import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, FiniteFloat

from _cadrecode_capture import ReferenceMesh, Sha256, Stage
from _cadrecode_sampling import (
    CADRECODE_CLOUD_RECIPE,
    CadrilleCloudRecipe,
    CloudSamplingRecipe,
    CloudTransform,
    _draw_surface,
    _surface_areas,
)
from arris_gym.reward._surface import nearest_squared

_CONFIG = ConfigDict(frozen=True, extra="forbid")
_V1_RECIPE_ID: Final = "cadrecode-v1-demo-mesh-v1"
_RECIPE_ID: Final = "cadrecode-v1-demo-mesh-v2"
_CADRILLE_RECIPE_ID: Final = "cadrille-shared-frame-mesh-v1"
_SAMPLES: Final = 8192
_SEED_BYTES = 8  # unsigned 64-bit prefix of SHA-256
_CLOUD_DIVISOR = 2.0  # cloud [-1, 1] maps to the metric unit cube
_OFFSET = 0.5
_CD_MULTIPLIER = 1000.0  # ADR-0053 reports squared metric units scaled by 1000
_WELD_DECIMALS: Final = 8
_WELD_MULTIPLIER = 10**_WELD_DECIMALS
type _Side = Literal["reference", "prediction"]
type _Points = npt.NDArray[np.float64]
type _Triangles = npt.NDArray[np.intp]
type _Solid = tuple[tuple[_Points, _Triangles], ...]
type _Mesh = tuple[_Solid, ...]


class MeshRecipe(BaseModel):
    """Pins the mesh measurement recipe and its dependency versions."""

    model_config = _CONFIG

    id: Literal[
        "cadrecode-v1-demo-mesh-v1", "cadrecode-v1-demo-mesh-v2", "cadrille-shared-frame-mesh-v1"
    ] = _RECIPE_ID
    demo_revision: str = CADRECODE_CLOUD_RECIPE.demo_revision
    demo_sha256: Sha256 = CADRECODE_CLOUD_RECIPE.demo_sha256
    numpy_version: str = np.__version__
    manifold_version: str = version("manifold3d")
    points_per_mesh: Literal[8192] = _SAMPLES
    weld_decimals: Literal[8] = _WELD_DECIMALS


class MeshGrade(BaseModel):
    """The two independent metric outcomes bound to the recipe and both mesh hashes."""

    model_config = _CONFIG

    recipe: MeshRecipe
    reference_mesh_sha256: Sha256 | None
    prediction_mesh_sha256: Sha256 | None
    iou: Stage[FiniteFloat]
    chamfer: Stage[FiniteFloat]


def _coordinates(mesh: ReferenceMesh, mapping: Callable[[_Points], _Points]) -> _Mesh:
    return tuple(
        tuple(
            (mapping(np.asarray(face.vertices, dtype=np.float64)), np.asarray(face.triangles))
            for face in solid.faces
        )
        for solid in mesh.solids
    )


def _reference_coordinates(points: _Points, transform: CloudTransform) -> _Points:
    return transform.to_cloud(points) / _CLOUD_DIVISOR + _OFFSET


def _prediction_coordinates(
    points: _Points, recipe: CloudSamplingRecipe = CADRECODE_CLOUD_RECIPE
) -> _Points:
    return points / (_CLOUD_DIVISOR * recipe.prediction_units_per_cloud_unit) + _OFFSET


def _seed(revision: str, stem: str, side: _Side) -> int:
    # Keep the ADR-0053 Chamfer samples when the volume calculation changes.
    key = f"{_V1_RECIPE_ID}:{revision}/{stem}/{side}".encode()
    return int.from_bytes(hashlib.sha256(key).digest()[:_SEED_BYTES], "big")


def _surface_points(mesh: _Mesh, seed: int) -> _Points:
    triangles = np.concatenate([vertices[indices] for solid in mesh for vertices, indices in solid])
    _, _, twice_areas = _surface_areas(triangles)
    _, points = _draw_surface(triangles, twice_areas, _SAMPLES, seed)
    return points


def _chamfer(reference: _Points, prediction: _Points) -> float:
    forward = math.fsum(nearest_squared(reference, prediction).tolist()) / len(reference)
    backward = math.fsum(nearest_squared(prediction, reference).tolist()) / len(prediction)
    return _CD_MULTIPLIER * (forward + backward)


def _require_oriented_manifold(triangles: _Triangles) -> None:
    # Each triangle relates two neighbors around each of its vertices. A
    # closed oriented 2-manifold has one circular link at every vertex.
    links: dict[tuple[int, int], int] = {}
    for a, b, c in triangles.tolist():
        for vertex, neighbor, following in ((a, b, c), (b, c, a), (c, a, b)):
            edge = (vertex, neighbor)
            if edge in links:
                raise ValueError("the mesh has repeated directed edges")
            links[edge] = following
    if any((b, a) not in links for a, b in links):
        raise ValueError("the mesh has an open boundary")
    visited: set[tuple[int, int]] = set()
    vertices: set[int] = set()
    for vertex, neighbor in links:
        if (vertex, neighbor) in visited:
            continue
        if vertex in vertices:
            raise ValueError("the mesh has a non-manifold vertex")
        vertices.add(vertex)
        while (vertex, neighbor) not in visited:
            visited.add((vertex, neighbor))
            neighbor = links[vertex, neighbor]


def _solid_manifold(solid: _Solid) -> tuple[mf.Manifold, Fraction]:
    indices: dict[tuple[float, ...], int] = {}
    points: list[list[float]] = []
    triangles: list[_Triangles] = []
    for vertices, face in solid:
        welded = []
        for vertex, xyz in zip(
            np.rint(vertices * _WELD_MULTIPLIER).tolist(), vertices.tolist(), strict=True
        ):
            key = tuple(vertex)
            index = indices.get(key)
            if index is None:
                index = len(points)
                indices[key] = index
                points.append(xyz)
            welded.append(index)
        triangles.append(np.asarray(welded, dtype=np.intp)[face])

    coords = np.asarray(points, dtype=np.float64)
    faces = np.concatenate(triangles)
    a, b, c = np.moveaxis(coords[faces], 1, 0)
    faces = faces[np.any(np.cross(b - a, c - a) != 0, axis=1)]
    if not len(faces):
        raise ValueError("the mesh solid collapsed during welding")
    _require_oriented_manifold(faces)
    manifold = mf.Manifold(mf.Mesh(coords.astype(np.float32), faces.astype(np.uint32)))
    return manifold, _positive_volume(manifold, "mesh solid")


def _operation_volume(manifold: mf.Manifold, operation: str) -> Fraction:
    status = manifold.status()
    if status != mf.Error.NoError:
        raise ValueError(f"{operation}: {status.name}")
    mesh = manifold.to_mesh64()
    coordinates = np.asarray(mesh.vert_properties[:, :3], dtype=np.float64)
    if not np.isfinite(coordinates).all():
        raise ValueError(f"{operation} has a nonfinite volume")

    # Binary floats are exact rationals with power-of-two denominators.
    # Lift all coordinates to one integer lattice before summing the
    # signed tetrahedra formed by the oriented triangles and the origin.
    ratios = [tuple(value.as_integer_ratio() for value in point) for point in coordinates.tolist()]
    denominator = max((d for point in ratios for _, d in point), default=1)
    vertices = [tuple(n * (denominator // d) for n, d in point) for point in ratios]
    six_volume = 0
    for a, b, c in mesh.tri_verts.tolist():
        ax, ay, az = vertices[a]
        bx, by, bz = vertices[b]
        cx, cy, cz = vertices[c]
        six_volume += ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx)
    return Fraction(six_volume, 6 * denominator**3)


def _positive_volume(manifold: mf.Manifold, operation: str) -> Fraction:
    volume = _operation_volume(manifold, operation)
    if volume <= 0:
        raise ValueError(f"{operation} has nonpositive signed volume")
    return volume


def _union(mesh: _Mesh) -> tuple[mf.Manifold, Fraction]:
    first, *rest = mesh
    result, volume = _solid_manifold(first)
    for solid in rest:
        addition, _ = _solid_manifold(solid)
        result = result + addition
        volume = _positive_volume(result, "mesh union")
    return result, volume


def _mesh_iou(reference: _Mesh, prediction: _Mesh) -> float:
    a, a_volume = _union(reference)
    b, b_volume = _union(prediction)
    intersection = _operation_volume(a ^ b, "mesh intersection")
    union = a_volume + b_volume - intersection
    if union <= 0:
        raise ValueError("the mesh pair has an invalid union volume")
    ratio = intersection / union
    if not 0 <= ratio <= 1:
        raise ValueError("the mesh pair has an IoU outside [0, 1]")
    return float(ratio)


def _metric(measure: Callable[[], float]) -> Stage[FiniteFloat]:
    try:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            return Stage[FiniteFloat](status="ok", payload=measure())
    except (ValueError, RuntimeError, ArithmeticError) as exc:
        return Stage[FiniteFloat](status="failed", message=str(exc) or type(exc).__name__)


def grade_meshes(
    reference: Stage[ReferenceMesh],
    prediction: Stage[ReferenceMesh],
    *,
    reference_sha256: Sha256 | None,
    prediction_sha256: Sha256 | None,
    transform: CloudTransform | None,
    revision: str,
    stem: str,
    cloud_recipe: CloudSamplingRecipe = CADRECODE_CLOUD_RECIPE,
) -> MeshGrade:
    """Grade complete meshes in the verified cloud recipe's frame with independent outcomes."""

    recipe = (
        MeshRecipe(id=_CADRILLE_RECIPE_ID)
        if isinstance(cloud_recipe, CadrilleCloudRecipe)
        else MeshRecipe()
    )

    def result(iou: Stage[FiniteFloat], chamfer: Stage[FiniteFloat]) -> MeshGrade:
        return MeshGrade(
            recipe=recipe,
            reference_mesh_sha256=reference_sha256,
            prediction_mesh_sha256=prediction_sha256,
            iou=iou,
            chamfer=chamfer,
        )

    missing = []
    if reference.payload is None:
        missing.append(f"reference mesh {reference.status}")
    if prediction.payload is None:
        missing.append(f"prediction mesh {prediction.status}")
    if transform is None:
        missing.append("reference transform unavailable")
    if reference.payload is None or prediction.payload is None or transform is None:
        unavailable = Stage[FiniteFloat](status="unavailable", message=", ".join(missing))
        return result(unavailable, unavailable)

    try:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            a = _coordinates(
                reference.payload, lambda points: _reference_coordinates(points, transform)
            )
            b = _coordinates(
                prediction.payload, lambda points: _prediction_coordinates(points, cloud_recipe)
            )
    except FloatingPointError as exc:
        failed = Stage[FiniteFloat](status="failed", message=str(exc))
        return result(failed, failed)

    def chamfer() -> float:
        reference_points = _surface_points(a, _seed(revision, stem, "reference"))
        prediction_points = _surface_points(b, _seed(revision, stem, "prediction"))
        return _chamfer(reference_points, prediction_points)

    return result(_metric(lambda: _mesh_iou(a, b)), _metric(chamfer))
