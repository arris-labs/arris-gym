"""Placement, separation and readback of the frozen STEP controls."""

from __future__ import annotations

import json
import math
from typing import Any

import arris
import pytest

from benchcad.compound_targets import _BALL_KNOB, _CONTROLS, _HINGE, _capture_geometry

_GEOMETRY = _CONTROLS.parent / "geometry.json"
_COHORT = _CONTROLS.parent / "manifest.json"
_GRIDFINITY = "gridfinity_bin_003403_s20260505"
_HOLLOW_TUBE = "hollow_tube_013566_s20260505"
_IDENTITY = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
# Half the last displayed digit, plus one float rounding at that magnitude.
_DISPLAY_ERROR = 0.50001e-9
# The relative bound for volume and area in ADR-0048.
_PRESERVATION_REL = 1e-12


@pytest.fixture(scope="module")
def geometry(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Any]:
    path = tmp_path_factory.mktemp("compound-geometry") / _GEOMETRY.name
    _capture_geometry(path)
    regenerated: dict[str, Any] = json.loads(path.read_bytes())
    # The strict regressions below check the desired kernel behavior against
    # these fresh worker observations even when regeneration changes.
    return regenerated


def test_regenerate_geometry_evidence(
    tmp_path_factory: pytest.TempPathFactory, geometry: dict[str, Any]
) -> None:
    assert geometry["arris"] == arris.__version__
    assert geometry["decimal_places"] == 9
    path = tmp_path_factory.getbasetemp() / "geometry-replay.json"
    _capture_geometry(path)
    assert path.read_bytes() == _GEOMETRY.read_bytes()
    assert json.loads(path.read_bytes()) == geometry


def test_occurrence_indices_are_independent_of_product_traversal(
    geometry: dict[str, Any],
) -> None:
    cases = geometry["cases"]
    for case, indices, volumes in (
        ("boxes", [[0], [1]], [1, 12]),
        ("boxes-reordered", [[1], [0]], [12, 1]),
    ):
        row = cases[case]
        (root,) = row["products"]
        assert root["placement"] == _IDENTITY
        assert root["solids"] == []
        assert [leaf["product"] for leaf in root["children"]] == [31, 380]
        assert [leaf["solids"] for leaf in root["children"]] == indices
        assert all(leaf["placement"] == _IDENTITY for leaf in root["children"])
        assert [solid["geometry"]["measures"]["volume"] for solid in row["solids"]] == volumes
    assert cases["boxes"]["combined"] == cases["boxes-reordered"]["combined"]

    # arris's own file places both bodies directly on one product.
    (root,) = cases["two-cubes"]["products"]
    assert root["placement"] == _IDENTITY
    assert root["solids"] == [0, 1]
    assert root["children"] == []


def test_nonidentity_ancestor_is_already_applied_to_the_descendant_body(
    geometry: dict[str, Any],
) -> None:
    row = geometry["cases"]["box-occurrence"]
    (root,) = row["products"]
    small, large = root["children"]
    assert small["placement"] == _IDENTITY
    assert large["placement"] == [[1, 0, 0, 4], [0, 1, 0, -2], [0, 0, 1, 3], [0, 0, 0, 1]]
    (small_leaf,) = small["children"]
    (large_leaf,) = large["children"]
    assert small_leaf["placement"] == large_leaf["placement"] == _IDENTITY
    assert small_leaf["solids"] == [0]
    assert large_leaf["solids"] == [1]
    large_body = row["solids"][1]["geometry"]
    assert large_body["tight_bounds"] == [[4, -2, 3], [7, 0, 5]]
    assert large_body["measures"]["centroid"] == [5.5, -1, 4]


def test_reused_definition_has_two_instances_even_when_both_body_indices_are_unique(
    geometry: dict[str, Any],
) -> None:
    row = geometry["cases"]["reuse"]
    (root,) = row["products"]
    first, second = [branch["children"][0] for branch in root["children"]]
    assert first["product"] == second["product"] == 54
    assert [first["solids"], second["solids"]] == [[0], [1]]
    assert [(solid["file_id"], solid["instance"]) for solid in row["solids"]] == [(60, 0), (60, 1)]
    assert row["solids"][1]["geometry"]["tight_bounds"] == [[4, -2, 3], [5, -1, 4]]
    assert row["pairs"][0]["kind"] == "apart"
    assert row["body_worker"]["measures"]["solids"] == 2


def test_a_refused_or_missing_placement_has_insufficient_evidence(
    geometry: dict[str, Any],
) -> None:
    cases = geometry["cases"]
    row = cases["refused-placement"]
    refusal = {
        "kind": "Malformed",
        "message": "#20: is CARTESIAN_POINT, where AXIS2_PLACEMENT_3D belongs",
        "entities": ["#20"],
    }
    (root,) = row["products"]
    branch = root["children"][1]
    assert branch["placement"] is None
    assert branch["placement_refusal"] == refusal
    assert row["solids"][0]["refusal"] is None
    assert row["solids"][1]["refusal"] == refusal
    assert row["combined"] is None

    # Dropping the representation relationship produces two independent
    # roots. Dropping only the transformation puts the second box on the
    # root itself. Both variants still have two valid boxes that are apart.
    row = cases["missing-placement"]
    root, orphan = row["products"]
    (leaf,) = root["children"]
    assert root["solids"] == []
    assert root["placement"] == _IDENTITY
    assert leaf["solids"] == [0]
    assert leaf["placement"] == _IDENTITY
    assert orphan["solids"] == [1]
    assert orphan["children"] == []

    (root,) = cases["mixed-placement"]["products"]
    assert root["solids"] == [1]
    assert root["placement"] == _IDENTITY
    assert [leaf["solids"] for leaf in root["children"]] == [[0]]
    for rejected in (row, cases["mixed-placement"]):
        assert rejected["solids"] == cases["boxes"]["solids"]
        assert rejected["pairs"] == cases["boxes"]["pairs"]


@pytest.mark.parametrize(
    ("case", "kind", "contact", "volume"),
    [
        ("touching", "touching", "face", None),
        ("overlap", "overlapping", None, 0.5),
        ("duplicate", "overlapping", None, 1),
    ],
)
def test_interference_identifies_contact_and_overlap(
    geometry: dict[str, Any], case: str, kind: str, contact: str | None, volume: float | None
) -> None:
    row = geometry["cases"][case]
    (pair,) = row["pairs"]
    assert pair["operands"] == [0, 1]
    assert (pair["kind"], pair["contact"], pair["volume"]) == (kind, contact, volume)
    assert row["combined"] is None


@pytest.mark.parametrize(
    ("case", "volume", "area", "centroid", "maximum", "shells"),
    [
        ("two-cubes", 2, 12, (2, 0.5, 0.5), (4, 1, 1), 2),
        ("boxes", 13, 38, (66.5 / 13, 12.5 / 13, 12.5 / 13), (7, 2, 2), 2),
        ("bounds-overlap", 8, 36, (1.5, 1.5, 0.5), (4, 4, 1), 2),
        ("sealed-cavity", 68, 152, (202 / 68, 124 / 68, 124 / 68), (9, 4, 4), 3),
    ],
)
def test_combination_and_readback_preserve_closed_form_geometry(
    geometry: dict[str, Any],
    case: str,
    volume: float,
    area: float,
    centroid: tuple[float, float, float],
    maximum: tuple[float, float, float],
    shells: int,
) -> None:
    row = geometry["cases"][case]
    assert [pair["kind"] for pair in row["pairs"]] == ["apart"]
    combined = row["combined"]
    assert combined["violations"] == []
    assert combined["tight_bounds"] == [[0, 0, 0], list(maximum)]
    readback = row["body_worker"]
    assert readback["status"] == "ok"
    assert readback["violations"] == []
    assert row["readback_equal"] is True
    assert row["residual_ceiling_units"] == {"volume": 1, "area": 1, "centroid": 1, "bounds": 1}
    after = readback["measures"]
    assert after["volume"] == volume
    assert after["area"] == area
    assert after["centroid"] == pytest.approx(centroid, abs=_DISPLAY_ERROR, rel=0)
    assert (after["solids"], after["shells"]) == (2, shells)
    padding = 2 * row["model_tolerance"]
    assert after["bounds"][0] == pytest.approx([-padding] * 3, abs=_DISPLAY_ERROR, rel=0)
    assert after["bounds"][1] == pytest.approx(
        [coordinate + padding for coordinate in maximum], abs=_DISPLAY_ERROR, rel=0
    )
    if case == "sealed-cavity":
        parts = [solid["geometry"]["measures"] for solid in row["solids"]]
        assert [(part["solids"], part["shells"]) for part in parts] == [(1, 2), (1, 1)]


def test_apart_bodies_can_have_overlapping_bounds(geometry: dict[str, Any]) -> None:
    row = geometry["cases"]["bounds-overlap"]
    angle, box = [solid["geometry"]["tight_bounds"] for solid in row["solids"]]
    assert angle == [[0, 0, 0], [4, 4, 1]]
    assert box == [[2, 2, 0], [3, 3, 1]]
    assert row["pairs"][0]["distance"] == 1


def test_real_exports_keep_their_world_layout_and_report_each_refusal(
    geometry: dict[str, Any],
) -> None:
    upstream = json.loads((_CONTROLS / "evidence.json").read_bytes())["exports"]
    cases = geometry["cases"]
    for stem in upstream:
        row = cases[stem]
        assert row["step_sha256"] == upstream[stem]["step_sha256"]
        assert row["file_sha256"] == upstream[stem]["file_sha256"]
        assert row["provenance"] == upstream[stem]["provenance"]
    knob = cases[_BALL_KNOB]
    (root,) = knob["products"]
    assert root["children"][1]["placement"] == [
        [1, 0, 0, 0],
        [0, 0, -1, 0],
        [0, 1, 0, 0],
        [0, 0, 0, 1],
    ]
    assert len(knob["solids"]) == 2
    assert knob["solids"][0]["geometry"]["tight_bounds"] == [
        [-4.28, 11.27, -4.28],
        [4.28, 54.09, 4.28],
    ]
    assert knob["solids"][1]["refusal"]["kind"] == "Unsupported"
    assert knob["solids"][1]["refusal"]["entities"] == ["#157"]
    assert knob["combined"] is None

    hinge = cases[_HINGE]
    (root,) = hinge["products"]
    assert [leaf["solids"] for leaf in root["children"]] == [[0], [1], [2], [3]]
    assert all(leaf["placement"] == _IDENTITY for leaf in root["children"])
    bounds = [solid["geometry"]["tight_bounds"] for solid in hinge["solids"]]
    want = [piece["bounds"] for piece in upstream[_HINGE]["render_mesh"]["pieces"]]
    assert sorted(bounds) == sorted(want)
    assert len(hinge["pairs"]) == 6
    assert hinge["combined"] is None


def test_frozen_gridfinity_preserves_both_pieces_in_both_graders(geometry: dict[str, Any]) -> None:
    manifest = json.loads(_COHORT.read_bytes())
    entry = next(row for row in manifest["rows"] if row["reference"]["record_id"] == _GRIDFINITY)
    observed = geometry["cases"][_GRIDFINITY]
    assert {key: observed[key] for key in entry["export"]} == entry["export"]
    assert not entry["failures"]
    assert entry["grade"]["failure"] is None
    assert entry["grade"]["iou"] == 1
    (root,) = observed["products"]
    assert root["placement"] == _IDENTITY
    assert root["solids"] == []
    assert [leaf["solids"] for leaf in root["children"]] == [[0], [1]]
    for leaf in root["children"]:
        assert leaf["placement"] == _IDENTITY
        assert leaf["placement_refusal"] is None
        assert leaf["children"] == []
    assert [(solid["file_id"], solid["instance"]) for solid in observed["solids"]] == [
        (37, 0),
        (796, 0),
    ]
    assert all(solid["refusal"] is None for solid in observed["solids"])
    render = entry["render"]["mesh"]
    assert len(entry["grade"]["meshes"]) == 2
    for mesh in [render, *entry["grade"]["meshes"]]:
        assert mesh["unmatched_triangles"] == 0
        assert [piece["matched_triangles"] for piece in mesh["pieces"]] == [32, 12]
        assert [piece["triangles"] for piece in mesh["pieces"]] == [32, 12]
        assert [piece["bounds"] for piece in mesh["pieces"]] == [
            solid["geometry"]["tight_bounds"] for solid in observed["solids"]
        ]
    assert [pair["kind"] for pair in observed["pairs"]] == ["apart"]
    assert observed["readback_equal"] is True
    body = observed["body_worker"]
    assert body["status"] == "ok"
    assert body["violations"] == []
    measures = body["measures"]
    assert (measures["solids"], measures["shells"]) == (2, 2)
    components = [solid["geometry"]["measures"] for solid in observed["solids"]]
    residuals = observed["residual_ceiling_units"]
    for key in ("volume", "area"):
        expected = math.fsum(component[key] for component in components)
        assert residuals[key] * geometry["residual_unit"] <= _PRESERVATION_REL * expected
    assert residuals["centroid"] == residuals["bounds"] == 1


@pytest.mark.xfail(
    reason="the wheel changes the integrated volume when combining the exported chamfered plates",
    raises=AssertionError,
)
def test_step_combination_preserves_the_hollow_tube_plate_volume(
    geometry: dict[str, Any],
) -> None:
    combined = geometry["cases"][_HOLLOW_TUBE]["combined"]["measures"]
    # Two equal plates, each with four 0.52 mm corner chamfers along X.
    closed_form = 2 * 135.26 * (31.21 * 13.525 - 2 * 0.52**2)
    assert combined["volume"] == pytest.approx(closed_form, rel=_PRESERVATION_REL, abs=0)


@pytest.mark.xfail(
    reason="the wheel refuses an exported sphere face bounded by one vertex loop",
    raises=AssertionError,
)
def test_step_sphere_vertex_loops_preserve_the_sphere(geometry: dict[str, Any]) -> None:
    (sphere,) = geometry["cases"]["sphere-vertex-loop"]["solids"]
    assert sphere["refusal"] is None
    measured = sphere["geometry"]["measures"]
    assert measured["volume"] == pytest.approx(4 * math.pi * 11.27**3 / 3)
    assert measured["area"] == pytest.approx(4 * math.pi * 11.27**2)
    assert measured["centroid"] == [0, 0, 0]


@pytest.mark.xfail(
    reason="the wheel fails to classify the plate and tube tangent curve", raises=AssertionError
)
@pytest.mark.parametrize("position", ["middle", "end"])
def test_step_hinge_tangency_is_a_curve(geometry: dict[str, Any], position: str) -> None:
    row = geometry["cases"][f"hinge-{position}-tangency"]
    (pair,) = row["pairs"]
    assert (pair.get("kind"), pair.get("contact")) == ("touching", "curve")
