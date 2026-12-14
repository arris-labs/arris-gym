"""Freeze the original CAD-Recode model's six-channel surface input (ADR-0051)."""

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


def cloud_seed(stem: str) -> int:
    """Give one stable unsigned 64-bit PCG64 seed for a pinned validation stem."""
    identity = f"{_RECIPE_ID}:{cadrecode.REVISION}/{stem}".encode()
    return int.from_bytes(hashlib.sha256(identity).digest()[:_BYTES_PER_SEED], "big")


def sample_cloud(mesh: ReferenceMesh, seed: int) -> tuple[CloudTransform, bytes]:
    """Return the transform and (256, 6) cloud bytes for a complete mesh and seed.

    Raises ValueError for a mesh with an unusable extent or a face with no area.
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
                transform.to_cloud(triangles), [len(b) for b in blocks], seed
            )
        except FloatingPointError as exc:
            raise ValueError("the mesh exceeds the numeric range for cloud sampling") from exc
    return transform, points


def _sample_triangles(triangles: _Points, face_sizes: list[int], seed: int) -> bytes:
    scaled, lengths, twice_areas = _surface_areas(triangles)
    first = 0
    for size in face_sizes:
        end = first + size
        if not np.any(twice_areas[first:end] > 0):
            raise ValueError("a mesh face has no area to sample")
        first = end
    selected, xyz = _draw_surface(triangles, twice_areas, _POINTS, seed)
    normals = scaled[selected] / lengths[selected, None]
    order = np.lexsort((xyz[:, 0], xyz[:, 1], xyz[:, 2]))
    data = np.asarray(np.concatenate((xyz, normals), axis=1)[order], dtype=np.dtype(_DTYPE))
    return data.tobytes(order="C")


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
