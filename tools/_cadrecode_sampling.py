"""Freeze validation clouds for CAD-Recode and Cadrille (ADRs 0051 and 0058)."""

from __future__ import annotations

import hashlib
import itertools
from typing import Annotated, Final, Literal

import numpy as np
import numpy.typing as npt
from pydantic import BaseModel, ConfigDict, Field

from _cadrecode_capture import Point, ReferenceMesh, Sha256
from arris_gym.census import cadrecode

_CONFIG = ConfigDict(frozen=True, extra="forbid")
_DEMO_REVISION: Final = "3d51f94d06fc602e155b332b162e31a93f678bab"
_DEMO_SHA256 = "73c91363a39d82ab50f241990fc179cd712e8c374db5d0b98ad1b98db19f5367"
_POINTS: Final = 256
_BYTES_PER_SEED = 8
_RECIPE_ID: Final = "cadrecode-v1-area-pcg64-v1"
_CADRILLE_RECIPE_ID: Final = "cadrille-area-farthest-pcg64-v1"
_CADRILLE_REVISION: Final = "07f396735f8a225f3a0ecae27caab0791f5244c0"
_CANDIDATES: Final = 8192
_DTYPE: Final = "<f4"
type _Points = npt.NDArray[np.float64]


class CloudRecipe(BaseModel):
    """The pinned demo, conventions and encoding of every cloud in a capture."""

    model_config = _CONFIG

    id: Literal["cadrecode-v1-area-pcg64-v1"] = _RECIPE_ID
    demo_revision: Literal["3d51f94d06fc602e155b332b162e31a93f678bab"] = _DEMO_REVISION
    demo_sha256: Sha256 = _DEMO_SHA256
    numpy_version: str = np.__version__
    seed_rule: Literal["sha256-utf8:recipe-id:revision/stem:first-8-bytes:big-endian"] = (
        "sha256-utf8:recipe-id:revision/stem:first-8-bytes:big-endian"
    )
    rng: Literal["PCG64"] = "PCG64"
    world_units: Literal["mm"] = "mm"
    cloud_units: Literal["dimensionless"] = "dimensionless"
    axes: tuple[Literal["x"], Literal["y"], Literal["z"]] = ("x", "y", "z")
    columns: tuple[
        Literal["x"], Literal["y"], Literal["z"], Literal["nx"], Literal["ny"], Literal["nz"]
    ] = ("x", "y", "z", "nx", "ny", "nz")
    sort: tuple[Literal["z"], Literal["y"], Literal["x"]] = ("z", "y", "x")
    shape: tuple[Literal[256], Literal[6]] = (_POINTS, 6)
    dtype: Literal["<f4"] = _DTYPE
    order: Literal["C"] = "C"
    prediction_units_per_cloud_unit: Literal[50] = 50


class CadrilleCloudRecipe(BaseModel):
    """Pin the source, seed, encoding and generated units of a Cadrille validation cloud."""

    model_config = _CONFIG

    id: Literal["cadrille-area-farthest-pcg64-v1"] = _CADRILLE_RECIPE_ID
    upstream_revision: str = _CADRILLE_REVISION
    loader_sha256: Sha256 = "d4ab5f9d0f6e6fc84ec1d9b63ad6807150ffd6e844fccea37936913a18183e23"
    inference_sha256: Sha256 = "cbc3c96bcadb68ff632ce04e168340112640636d69dd860e9039b07b31ebb409"
    coordinates_revision: str = "03e3262119b38939feaa44b8368ad8db99243d47"
    coordinates_sha256: Sha256 = "7742e3f581994f9f9d9b4c8cf59364d8c5a4e79ce9aea93016f1c315943cc0ee"
    numpy_version: str = np.__version__
    seed_rule: Literal["sha256-utf8:recipe-id:revision/stem:first-8-bytes:big-endian"] = (
        "sha256-utf8:recipe-id:revision/stem:first-8-bytes:big-endian"
    )
    rng: Literal["PCG64"] = "PCG64"
    world_units: Literal["mm"] = "mm"
    cloud_units: Literal["dimensionless"] = "dimensionless"
    columns: tuple[Literal["x"], Literal["y"], Literal["z"]] = ("x", "y", "z")
    candidate_count: Literal[8192] = _CANDIDATES
    shape: tuple[Literal[256], Literal[3]] = (_POINTS, 3)
    dtype: Literal["<f4"] = _DTYPE
    order: Literal["C"] = "C"
    prediction_units_per_cloud_unit: Literal[100] = 100


type CloudSamplingRecipe = CloudRecipe | CadrilleCloudRecipe
CADRECODE_CLOUD_RECIPE: Final = CloudRecipe()


class CloudTransform(BaseModel):
    """Invertible uniform scale about the world-space mesh bounds midpoint, in XYZ."""

    model_config = _CONFIG

    center_mm: Point
    cloud_units_per_mm: Annotated[float, Field(gt=0, allow_inf_nan=False)]

    def to_cloud(self, points: _Points) -> _Points:
        """Map world points in mm to dimensionless cloud points, in XYZ order."""
        return (points - self.center_mm) * self.cloud_units_per_mm

    def to_world(self, points: _Points) -> _Points:
        """Map dimensionless cloud points back to world points in mm, in XYZ order."""
        return points / self.cloud_units_per_mm + self.center_mm


def cloud_seed(stem: str, *, recipe: CloudSamplingRecipe = CADRECODE_CLOUD_RECIPE) -> int:
    """Give one stable unsigned 64-bit PCG64 seed for a recipe and pinned validation stem."""
    identity = f"{recipe.id}:{cadrecode.REVISION}/{stem}".encode()
    return int.from_bytes(hashlib.sha256(identity).digest()[:_BYTES_PER_SEED], "big")


def sample_cloud(
    mesh: ReferenceMesh, seed: int, *, recipe: CloudSamplingRecipe = CADRECODE_CLOUD_RECIPE
) -> tuple[CloudTransform, bytes]:
    """Return the transform and recipe-encoded cloud bytes for a complete mesh and seed.

    Raises ValueError for a mesh with an unusable extent or a face with no area.

    The Cadrille input is obtained with
    `sample_cloud(mesh, cloud_seed(stem, recipe=recipe), recipe=recipe)`, where
    `recipe = CadrilleCloudRecipe()`.
    """
    blocks = [
        np.asarray(face.vertices, dtype=np.float64)[np.asarray(face.triangles)]
        for solid in mesh.solids
        for face in solid.faces
    ]
    triangles = np.concatenate(blocks)
    vertices = triangles.reshape(-1, 3)
    lo, hi = vertices.min(axis=0), vertices.max(axis=0)
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        try:
            extent = hi - lo
            longest = float(extent.max())
            if longest == 0:
                raise ValueError("the mesh has no extent")
            center = lo + extent / 2.0
            transform = CloudTransform(
                center_mm=(float(center[0]), float(center[1]), float(center[2])),
                cloud_units_per_mm=2.0 / longest,
            )
            points = _sample_triangles(
                transform.to_cloud(triangles), [len(b) for b in blocks], seed, recipe
            )
        except FloatingPointError as exc:
            raise ValueError("the mesh exceeds the numeric range for cloud sampling") from exc
    return transform, points


def _sample_triangles(
    triangles: _Points, face_sizes: list[int], seed: int, recipe: CloudSamplingRecipe
) -> bytes:
    scaled, lengths, twice_areas = _surface_areas(triangles)
    first = 0
    for size in face_sizes:
        end = first + size
        if not np.any(twice_areas[first:end] > 0):
            raise ValueError("a mesh face has no area to sample")
        first = end
    if isinstance(recipe, CadrilleCloudRecipe):
        _, candidates = _draw_surface(triangles, twice_areas, recipe.candidate_count, seed)
        xyz = candidates[_farthest_indices(candidates, _POINTS)]
        return xyz.astype(recipe.dtype).tobytes(order=recipe.order)

    selected, xyz = _draw_surface(triangles, twice_areas, _POINTS, seed)
    normals = scaled[selected] / lengths[selected, None]
    order = np.lexsort((xyz[:, 0], xyz[:, 1], xyz[:, 2]))
    data = np.asarray(np.concatenate((xyz, normals), axis=1)[order], dtype=np.dtype(_DTYPE))
    return data.tobytes(order="C")


def _farthest_indices(points: _Points, count: int) -> npt.NDArray[np.intp]:
    selected = np.empty(count, dtype=np.intp)
    nearest = np.full(len(points), np.inf)
    index = 0
    for step in range(count):
        selected[step] = index
        x, y, z = (points - points[index]).T
        np.minimum(nearest, (x * x + y * y) + z * z, out=nearest)
        # A selected index stays below every squared distance, including zero.
        nearest[index] = -1.0
        index = int(nearest.argmax())
    return selected


def _surface_areas(triangles: _Points) -> tuple[_Points, _Points, _Points]:
    a, b, c = np.moveaxis(triangles, 1, 0)
    cross = np.cross(b - a, c - a)
    # Rescale before taking lengths so squaring cannot underflow a small face.
    largest = np.abs(cross).max(axis=1)
    scaled = cross / np.where(largest > 0, largest, 1.0)[:, None]
    nx, ny, nz = scaled.T
    lengths = np.sqrt(nx * nx + ny * ny + nz * nz)
    return scaled, lengths, largest * lengths


def _draw_surface(
    triangles: _Points, twice_areas: _Points, count: int, seed: int
) -> tuple[npt.NDArray[np.intp], _Points]:
    cumulative = np.asarray(list(itertools.accumulate(twice_areas.tolist())), dtype=np.float64)
    total = cumulative[-1]
    if not np.isfinite(total) or total <= 0.0:
        raise ValueError("the mesh has no finite positive surface area")
    rng = np.random.Generator(np.random.PCG64(seed))
    draws = np.minimum(rng.random(count) * total, np.nextafter(total, 0.0))
    selected = np.searchsorted(cumulative, draws, side="right")
    offsets = rng.random((count, 2))
    u, v = np.where(offsets.sum(axis=1)[:, None] > 1.0, 1.0 - offsets, offsets).T
    a, b, c = np.moveaxis(triangles, 1, 0)
    xyz = a[selected] + u[:, None] * (b - a)[selected] + v[:, None] * (c - a)[selected]
    return selected, xyz
