"""`box` uses the workplane's own axes and an origin or `moveTo` point.

Read on the oracle (CadQuery 2.3.0, `ok-box-at-point-*`): `box` places one box
at each point of the stack with `centered=True`, so a box after `moveTo(x, y)`
is centred on that point; after `workplane(offset=…)` the point is on the
moved plane, and a solid in the chain is fused with it (`combine=True`).
ADR-0038 checks per-axis flags on named and oblique planes and in a fuse.
"""

from itertools import product

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import arris_gym as ag
import arris_gym.cq as cq
import fixture_cases
from arris_gym.fidelity import FidelityOutcome, OracleReport, compare

PLANES = ["XY", "YZ", "XZ", "ZX"]
PRE_LIFT_BOXES = [
    ("shifted-xz", "8dac36844bc2d9ec44fa919f4e75ecc4572ddb4ef909e56a668cfdff23ad213f"),
    ("oblique", "e8f9563e09f3e29b6a1eb583547edec6a8bd914b7c5e0ab4c9bf68ba85aca54f"),
    ("fused", "66c99e26e58d390dfb7c404b6aa5653cca0e87d55583685f427ef46a2b8c5453"),
]


@pytest.mark.parametrize(
    "slug", ["ok-box-at-point-xz", "ok-box-at-point-offset-yz", "ok-box-at-point-fused-xy"]
)
def test_box_at_point_fixtures_agree_with_the_recorded_oracle(slug: str) -> None:
    case = next(c for c in fixture_cases.load("cq") if c.slug == slug)
    path = fixture_cases.ROOT / "cq" / slug / "oracle.json"
    report = OracleReport.model_validate_json(path.read_text())
    assert compare(fixture_cases.run(case), report).outcome is FidelityOutcome.AGREE


@pytest.mark.parametrize(("control", "pre_lift_digest"), PRE_LIFT_BOXES)
def test_box_centering_controls_agree_with_closed_form_and_oracle(
    control: str, pre_lift_digest: str
) -> None:
    slug = f"ok-box-centered-{control}"
    case = next(c for c in fixture_cases.load("cq") if c.slug == slug)
    report = OracleReport.model_validate_json(
        (fixture_cases.ROOT / "cq" / slug / "oracle.json").read_text()
    )
    result = fixture_cases.run(case)
    assert fixture_cases.check(result, case.expected) == []
    assert result.measures is not None
    assert result.measures.solids == 1
    assert not result.violations
    assert report.measures is not None
    assert report.measures.solids == 1
    assert report.measures.faces == 6
    assert result.program_sha256 == report.program_sha256
    assert compare(result, report).outcome is FidelityOutcome.AGREE

    # Compare all three spellings of the historical placement with the
    # pre-lift body bytes, including the fuse into existing stock.
    prefix, separator, _ = case.program.rpartition(", centered=")
    assert separator
    for argument in ("", ", centered=True", ", centered=(True, True, True)"):
        baseline = ag.run(prefix + argument + ")\n)\n", dialect="cq")
        assert baseline.status is ag.Status.OK
        assert baseline.body is not None
        assert baseline.body.sha256 == pre_lift_digest


def test_false_scalar_and_uniform_false_tuple_build_identical_bodies() -> None:
    prefix = 'import cadquery as cq\nresult = cq.Workplane("XZ").moveTo(3, -1).box(4, 5, 6'
    scalar = ag.run(prefix + ", centered=False)", dialect="cq")
    uniform = ag.run(prefix + ", centered=(False, False, False))", dialect="cq")
    assert scalar.status is uniform.status is ag.Status.OK
    assert scalar.body is not None
    assert uniform.body is not None
    assert scalar.body.sha256 == uniform.body.sha256


@pytest.mark.parametrize(
    ("argument", "message"),
    [
        (", centered=()", "Workplane.box(centered must be a bool or tuple of three bools)"),
        (
            ", centered=(False, True)",
            "Workplane.box(centered must be a bool or tuple of three bools)",
        ),
        (
            ", centered=(True, False, True, False)",
            "Workplane.box(centered must be a bool or tuple of three bools)",
        ),
        (
            ", centered=(True, 0, False)",
            "Workplane.box(centered must be a bool or tuple of three bools)",
        ),
        (", centered=[True, False, True]", "Workplane.box(num, num, num; centered=list)"),
        (", centered=0", "Workplane.box(num, num, num; centered=num)"),
        (", False", "Workplane.box(num, num, num, bool)"),
        (", (True, False, True)", "Workplane.box(num, num, num, tuple)"),
        (", clean=False", "Workplane.box(num, num, num; clean=bool)"),
    ],
)
def test_box_refuses_malformed_flags_and_out_of_subset_arguments(
    argument: str, message: str
) -> None:
    program = f'import cadquery as cq\nresult = cq.Workplane("XY").box(2, 3, 4{argument})'
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == message


@pytest.mark.parametrize(
    ("length", "status"), [(-1, ag.Status.RUNTIME), (0, ag.Status.ARRIS_REFUSAL)]
)
def test_box_centering_keeps_dimension_errors(length: int, status: ag.Status) -> None:
    prefix = f'import cadquery as cq\nresult = cq.Workplane("XY").box({length}, 2, 3'
    omitted = ag.run(prefix + ")", dialect="cq")
    mixed = ag.run(prefix + ", centered=(False, True, False))", dialect="cq")
    assert mixed.status is omitted.status is status
    assert mixed.message == omitted.message
    assert mixed.refusal == omitted.refusal


def _world(plane: str, u: float, v: float, w: float) -> list[float]:
    """Local (u, v, w) on a named plane at the world origin, in world coordinates."""
    if plane == "XY":
        return [u, v, w]
    if plane == "YZ":
        return [w, u, v]
    if plane == "XZ":
        return [u, -w, v]
    assert plane == "ZX"
    return [v, w, u]


@settings(max_examples=30, deadline=None)
@given(
    plane=st.sampled_from(PLANES),
    origin=st.tuples(*(st.integers(-9, 9) for _ in range(3))),
    offset=st.integers(-8, 8),
    point=st.tuples(st.integers(-6, 6), st.integers(-6, 6)),
    size=st.tuples(*(st.integers(1, 5) for _ in range(3))),
)
def test_a_box_on_a_moveto_point_is_centred_on_it(
    plane: str,
    origin: tuple[int, int, int],
    offset: int,
    point: tuple[int, int],
    size: tuple[int, int, int],
) -> None:
    (x, y), (length, width, height) = point, size
    program = (
        "import cadquery as cq\n"
        f"r = cq.Workplane('{plane}', origin={origin}).workplane(offset={offset})"
        f".moveTo({x}, {y}).box({length}, {width}, {height})\n"
    )
    result = ag.run(program, dialect="cq")

    def at(u: float, v: float, w: float) -> list[float]:
        return [o + c for o, c in zip(origin, _world(plane, u, v, w), strict=True)]

    near = at(x - length / 2, y - width / 2, offset - height / 2)
    far = at(x + length / 2, y + width / 2, offset + height / 2)
    expected: dict[str, object] = {
        "dialect": "cq",
        "status": "ok",
        "measures": {
            "volume": length * width * height,
            "area": 2 * (length * width + length * height + width * height),
            "centroid": at(x, y, offset),
            "bounds": [
                [min(a, b) for a, b in zip(near, far, strict=True)],
                [max(a, b) for a, b in zip(near, far, strict=True)],
            ],
            "faces": 6,
            "face_kinds": [["plane", 6]],
            "shells": 1,
            "genus": 0,
        },
    }
    assert fixture_cases.check(result, expected) == [], result.message


@settings(max_examples=48, deadline=None)
@given(
    plane=st.sampled_from(PLANES),
    origin=st.tuples(*(st.integers(-9, 9) for _ in range(3))),
    offset=st.integers(-8, 8),
    point=st.none() | st.tuples(st.integers(-6, 6), st.integers(-6, 6)),
    size=st.lists(st.integers(1, 9), min_size=3, max_size=3, unique=True),
    flags=st.tuples(st.booleans(), st.booleans(), st.booleans()),
)
def test_box_flags_place_the_intervals_along_each_local_axis(
    plane: str,
    origin: tuple[int, int, int],
    offset: int,
    point: tuple[int, int] | None,
    size: list[int],
    flags: tuple[bool, bool, bool],
) -> None:
    length, width, height = size
    x, y = point if point is not None else (0, 0)
    move = f".moveTo({x}, {y})" if point is not None else ""
    program = (
        "import cadquery as cq\n"
        f"result = cq.Workplane('{plane}', origin={origin}).workplane(offset={offset})"
        f"{move}.box({length}, {width}, {height}, centered={flags})\n"
    )
    result = ag.run(program, dialect="cq")

    def at(u: float, v: float, w: float) -> list[float]:
        return [o + c for o, c in zip(origin, _world(plane, u, v, w), strict=True)]

    starts = [
        p - d / 2 if flag else p for p, d, flag in zip((x, y, offset), size, flags, strict=True)
    ]
    u, v, w = [(lo, lo + d) for lo, d in zip(starts, size, strict=True)]
    axis_values = list(zip(*(at(*corner) for corner in product(u, v, w)), strict=True))
    assert result.status is ag.Status.OK
    assert result.measures is not None
    assert result.measures.solids == 1
    expected: dict[str, object] = {
        "dialect": "cq",
        "status": "ok",
        "measures": {
            "volume": length * width * height,
            "area": 2 * (length * width + length * height + width * height),
            "centroid": at(sum(u) / 2, sum(v) / 2, sum(w) / 2),
            "bounds": [[min(axis) for axis in axis_values], [max(axis) for axis in axis_values]],
            "faces": 6,
            "face_kinds": [["plane", 6]],
            "shells": 1,
            "genus": 0,
        },
    }
    assert fixture_cases.check(result, expected) == [], result.message


@pytest.mark.parametrize(
    "drawn",
    [
        cq.Workplane("XY").moveTo(1, 0).lineTo(2, 0),
        cq.Workplane("XY").polyline([(0, 0), (1, 0), (1, 1)]).close(),
        cq.Workplane("XY").moveTo(1, 0).circle(1),
    ],
)
def test_a_box_on_a_drawn_path_or_sketch_is_unsupported(drawn: cq.Workplane) -> None:
    with pytest.raises(cq.UnsupportedApi, match=r"^Workplane\.box on a pending wire$"):
        drawn.box(1, 1, 1)
    with pytest.raises(cq.UnsupportedApi, match=r"^Workplane\.box on a pending wire$"):
        drawn.box(1, 1, 1, centered=(False, True, False))


@pytest.mark.parametrize(
    "solid",
    [
        cq.Workplane("XY").moveTo(5, 0).circle(1).extrude(2),
        cq.Workplane("XY").circle(1).extrude(2),
        cq.Workplane("YZ").box(4, 2, 2),
        cq.Workplane("XZ", origin=(1, 2, 3)).box(2, 2, 2),
        cq.Workplane("ZX").box(1, 1, 1).union(cq.Workplane("ZX").box(2, 1, 1)),
        cq.Workplane("XY").box(4, 4, 4).cut(cq.Workplane("XY").box(1, 1, 6)),
    ],
)
def test_a_box_on_a_stack_holding_a_solid_is_unsupported(solid: cq.Workplane) -> None:
    # Read on the oracle (CadQuery 2.3.0): `eachpoint` centres the box on the
    # solid's `Center()`, its centre of mass, not on the plane's origin: after
    # `moveTo(5, 0).circle(1).extrude(2)` a unit box lands inside the cylinder
    # at (5, 0, 1), V = 2π, and a 1 x 1 x 10 one spans z from -4 to 6. The
    # subset does not model that placement.
    with pytest.raises(cq.UnsupportedApi, match=r"^Workplane\.box on a stack holding a solid$"):
        solid.box(1, 1, 1)
    with pytest.raises(cq.UnsupportedApi, match=r"^Workplane\.box on a stack holding a solid$"):
        solid.box(1, 1, 1, centered=(False, True, False))


@pytest.mark.parametrize(
    ("stack", "message"),
    [
        ("pushPoints([(1, 2), (3, 4)])", "Workplane.box on a stack of points"),
        ("box(2, 3, 4).faces('>Z')", "Workplane.box on selected faces"),
        ("box(2, 3, 4).edges('|Z')", "Workplane.box on selected edges"),
    ],
)
def test_box_flags_keep_the_stack_context_refusals(stack: str, message: str) -> None:
    program = (
        'import cadquery as cq\nresult = cq.Workplane("XY").'
        f"{stack}.box(2, 3, 4, centered=(False, True, False))"
    )
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == message
