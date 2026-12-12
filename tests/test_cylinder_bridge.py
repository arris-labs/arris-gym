"""Check the cylinder bridge expectation independently of either kernel."""

import json
from math import pi

import fixture_cases


def test_bridge_area_and_centroid_follow_from_exposed_arcs_and_lens_moments() -> None:
    path = fixture_cases.ROOT / "regression" / "cq-fuse-cylinder-bridge" / "expected.json"
    measures = json.loads(path.read_text(encoding="utf-8"))["measures"]
    radius, height = 0.25, 0.74
    # Two lenses each hide a quarter-circle on both disks.
    section = radius**2 * (2 * pi + 2)
    perimeter = 4 * pi * radius
    assert measures["area"] == 2 * section + height * perimeter
    # Both lens centroids lie at half the height of the raised disk's centre.
    moment = radius**3 * (pi / 2 + 1)
    assert measures["centroid"] == [0, moment / section, height / 2]
