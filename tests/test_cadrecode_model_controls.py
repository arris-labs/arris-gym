"""Verify the hand-computed frame, distance and volume controls for ADR-0053."""

from __future__ import annotations

import json
import math
from collections import Counter
from fractions import Fraction
from itertools import pairwise
from pathlib import Path
from typing import TypedDict, cast

import numpy as np

from _cadrecode_capture import Point
from _cadrecode_sampling import CloudTransform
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
    np.testing.assert_array_equal(metric, transform.to_cloud(world) / 2 + 0.5)
    np.testing.assert_array_equal(metric, generated / 100 + 0.5)


def test_chamfer_controls_sum_means_of_squared_distances() -> None:
    """Coincident, displaced and unequal samples exercise both directions."""
    for control in _CONTROLS["chamfer"]:
        a = np.array(control["reference"], dtype=np.float64)
        b = np.array(control["prediction"], dtype=np.float64)
        forward = math.fsum(nearest_squared(a, b).tolist()) / len(a)
        backward = math.fsum(nearest_squared(b, a).tolist()) / len(b)
        assert [forward, backward] == control["directional_means"]
        assert 1000 * (forward + backward) == control["distance_times_1000"]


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
