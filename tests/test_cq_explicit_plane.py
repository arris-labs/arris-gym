"""Explicit drawing planes place geometry and seed independent Workplanes."""

import doctest
import itertools
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import arris_gym as ag
import fixture_cases
from arris_gym.cq import _plane
from arris_gym.fidelity import FidelityOutcome, OracleReport, compare

_FIXTURE = fixture_cases.ROOT / "regression" / "cq-explicit-plane"
_PRISM = (_FIXTURE / "program.py").read_text()


@pytest.mark.parametrize(
    ("both", "filename"),
    [(False, "oracle.json"), (True, "oracle-both.json")],
)
def test_tilted_prism_agrees_with_the_oracle(both: bool, filename: str) -> None:
    program = _PRISM.replace(".extrude(5)", ".extrude(5, both=True)") if both else _PRISM
    result = ag.run(program, dialect="cq")
    report = OracleReport.model_validate_json((_FIXTURE / filename).read_text())
    assert result.program_sha256 == report.program_sha256
    assert compare(result, report).outcome is FidelityOutcome.AGREE
    assert result.violations == ()
    if both:
        expected: dict[str, object] = {
            "dialect": "cq",
            "status": "ok",
            "measures": {
                "volume": 240,
                "area": 248,
                "centroid": (2.8, 5, 4.4),
                "bounds": ((-2.6, 3, -1.4), (8.2, 7, 10.2)),
                "faces": 6,
                "face_kinds": [["plane", 6]],
                "shells": 1,
                "solids": 1,
                "genus": 0,
            },
        }
        assert fixture_cases.check(result, expected) == []


@settings(max_examples=35, deadline=None)
@given(
    direction=st.tuples(st.integers(1, 5), st.integers(-5, 5), st.integers(-5, 5)),
    exponents=st.tuples(st.integers(-600, 600), st.integers(-600, 600)),
    origin=st.tuples(st.integers(-5, 5), st.integers(-5, 5), st.integers(-5, 5)),
    offset=st.tuples(st.integers(-4, 4), st.integers(-4, 4)),
    depth=st.integers(1, 8),
    sign=st.sampled_from((-1, 1)),
    show_first=st.booleans(),
)
def test_scaled_axes_place_independent_branches(
    direction: tuple[int, int, int],
    exponents: tuple[int, int],
    origin: tuple[int, int, int],
    offset: tuple[int, int],
    depth: int,
    sign: int,
    show_first: bool,
) -> None:
    a, b, c = direction
    normal = (b, -a, 0)
    x_dir = tuple(math.ldexp(v, exponents[0]) for v in direction)
    z_dir = tuple(math.ldexp(v, exponents[1]) for v in normal)
    u, v = offset
    program = (
        "import cadquery as cq\n"
        f"plane = cq.Plane(normal={z_dir}, origin={origin}, xDir={x_dir})\n"
        f"first = cq.Workplane(plane).center({u}, {v}).rect(4, 6)\n"
        f"second = cq.Workplane(plane).center({u + 8}, {v - 3}).rect(2, 3)\n"
        f"first = first.extrude({sign * depth})\n"
        f"second = second.extrude({-sign * depth})\n"
        f"result = {'first' if show_first else 'second'}\n"
    )
    result = ag.run(program, dialect="cq")

    x_norm = math.hypot(*direction)
    z_norm = math.hypot(a, b)

    def point(u: float, v: float, w: float) -> tuple[float, float, float]:
        # The cross product of Z and X has components (-ac, -bc, a²+b²).
        return (
            origin[0] + u * a / x_norm - v * a * c / (x_norm * z_norm) + w * b / z_norm,
            origin[1] + u * b / x_norm - v * b * c / (x_norm * z_norm) - w * a / z_norm,
            origin[2] + u * c / x_norm + v * z_norm / x_norm,
        )

    width, length, signed_depth = (4, 6, sign * depth) if show_first else (2, 3, -sign * depth)
    if not show_first:
        u += 8
        v -= 3
    corners = [
        point(i, j, k)
        for i, j, k in itertools.product(
            (u - width / 2, u + width / 2), (v - length / 2, v + length / 2), (0, signed_depth)
        )
    ]
    axes = tuple(zip(*corners, strict=True))
    expected: dict[str, object] = {
        "dialect": "cq",
        "status": "ok",
        "measures": {
            "volume": width * length * depth,
            "area": 2 * (width * length + (width + length) * depth),
            "centroid": point(u, v, signed_depth / 2),
            "bounds": (tuple(map(min, axes)), tuple(map(max, axes))),
            "faces": 6,
            "face_kinds": [["plane", 6]],
            "shells": 1,
            "solids": 1,
            "genus": 0,
        },
    }
    assert fixture_cases.check(result, expected) == [], ag.dump_text(result)


@pytest.mark.parametrize(
    ("x_dir", "normal"),
    [
        ("(0, 2**-538, 0)", "(2**512 * 0.75, 0, 2**512)"),
        ("(0, math.ulp(0.0), 0)", "(0.75 * sys.float_info.max, 0, sys.float_info.max)"),
        ("(0, sys.float_info.max, 0)", "(3*math.ulp(0.0), 0, 4*math.ulp(0.0))"),
    ],
)
def test_extreme_finite_scales_preserve_the_tilted_prism(x_dir: str, normal: str) -> None:
    program = "import math\nimport sys\n" + _PRISM.replace("(0, 2, 0)", x_dir)
    program = program.replace("(3, 0, 4)", normal)
    case = next(c for c in fixture_cases.load("regression") if c.slug == "cq-explicit-plane")
    result = ag.run(program, dialect="cq")
    assert fixture_cases.check(result, case.expected) == [], ag.dump_text(result)


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize(
    ("skew", "accepted"),
    [
        (math.nextafter(2**-49, 0), True),
        (2**-49, True),
        (math.nextafter(2**-49, math.inf), False),
        (0.125, False),
    ],
)
def test_plane_perpendicularity_boundary(sign: int, skew: float, accepted: bool) -> None:
    program = (
        "import cadquery as cq\n"
        f"result = cq.Workplane(cq.Plane(origin=(0, 0, 0), xDir=(1, 0, {sign * skew}), "
        "normal=(0, 0, 1))).rect(4, 6).extrude(5)\n"
    )
    result = ag.run(program, dialect="cq")
    if accepted:
        assert result.status is ag.Status.OK, result.message
        assert result.measures is not None
        assert fixture_cases.close(result.measures.volume, 120)
        assert fixture_cases.close(result.measures.area, 148)
    else:
        assert result.status is ag.Status.RUNTIME
        assert "ValueError: cq.Plane xDir and normal must be perpendicular" in result.message


_ARGUMENTS = {"origin": "(2, 3, 5)", "xDir": "(0, 2, 0)", "normal": "(3, 0, 4)"}


@pytest.mark.parametrize("key", _ARGUMENTS)
@pytest.mark.parametrize("value", ['float("nan")', 'float("inf")', '-float("inf")', "10**400"])
def test_plane_requires_finite_tuple_components(key: str, value: str) -> None:
    arguments = {**_ARGUMENTS, key: f"(0, {value}, 1)"}
    call = ", ".join(f"{k}={v}" for k, v in arguments.items())
    result = ag.run(f"import cadquery as cq\nplane = cq.Plane({call})", dialect="cq")
    assert result.status is ag.Status.RUNTIME
    assert f"ValueError: cq.Plane {key} requires finite components" in result.message


@pytest.mark.parametrize("key", ["xDir", "normal"])
def test_plane_requires_two_nonzero_directions(key: str) -> None:
    arguments = {**_ARGUMENTS, key: "(0, 0, 0)"}
    call = ", ".join(f"{k}={v}" for k, v in arguments.items())
    result = ag.run(f"import cadquery as cq\nplane = cq.Plane({call})", dialect="cq")
    assert result.status is ag.Status.RUNTIME
    assert f"ValueError: cq.Plane {key} requires a nonzero direction" in result.message


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ("", "cq.Plane()"),
        ("origin=(2, 3, 5), normal=(0, 0, 1)", "cq.Plane(normal=tuple, origin=tuple)"),
        ("(2, 3, 5), (1, 0, 0), (0, 0, 1)", "cq.Plane(tuple, tuple, tuple)"),
        (
            "origin=[2, 3, 5], xDir=(1, 0, 0), normal=(0, 0, 1)",
            "cq.Plane(normal=tuple, origin=list, xDir=tuple)",
        ),
        (
            "origin=(2, 3, 5), xDir=cq.Vector(1, 0, 0), normal=(0, 0, 1)",
            "cq.Plane(normal=tuple, origin=tuple, xDir=call)",
        ),
        (
            "origin=(2, 3), xDir=(1, 0, 0), normal=(0, 0, 1)",
            "cq.Plane origin requires three numbers, got 2 numbers",
        ),
        (
            "origin=(2, 3, 5), xDir=(True, 0, 0), normal=(0, 0, 1)",
            "cq.Plane xDir requires three numbers, got tuple of non-numbers",
        ),
        (
            "origin=(2, 3, 5), xDir=(1, 0, 0), normal=('x', 0, 1)",
            "cq.Plane normal requires three numbers, got tuple of non-numbers",
        ),
    ],
)
def test_plane_unsupported_argument_forms_name_the_refusal(arguments: str, message: str) -> None:
    result = ag.run(f"import cadquery as cq\nplane = cq.Plane({arguments})", dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == message


def test_plane_rejects_a_nonnumeric_member_named_num_without_conversion() -> None:
    program = """\
import cadquery as cq

class num:
    pass

plane = cq.Plane(origin=(num(), 0, 0), xDir=(1, 0, 0), normal=(0, 0, 1))
"""
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == "cq.Plane origin requires three numbers, got tuple of non-numbers"


def test_plane_accepts_tuple_and_numeric_subclasses() -> None:
    subclasses = """\
class Point(tuple):
    pass

class Integer(int):
    pass

class FloatingPoint(float):
    pass
"""
    program = subclasses + _PRISM.replace("(2, 3, 5)", "Point((Integer(2), FloatingPoint(3), 5))")
    expected = next(
        c.expected for c in fixture_cases.load("regression") if c.slug == "cq-explicit-plane"
    )
    result = ag.run(program, dialect="cq")
    assert fixture_cases.check(result, expected) == [], ag.dump_text(result)


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ("plane, origin=(2, 3, 5)", "cq.Workplane(Plane; origin=tuple)"),
        ("plane, obj=solid", "cq.Workplane(Plane; obj=Solid)"),
        ("inPlane=plane", "cq.Workplane(inPlane=Plane)"),
    ],
)
def test_explicit_workplane_rejects_mixed_forms(arguments: str, message: str) -> None:
    program = (
        _PRISM.split("result = ", 1)[0]
        + "solid = cq.Workplane('XY').box(2, 2, 2).val()\n"
        + f"result = cq.Workplane({arguments})\n"
    )
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.UNSUPPORTED_API
    assert result.message == message


def test_plane_frozen_and_public_members_are_refused() -> None:
    plane = ag.cq.Plane(origin=(2, 3, 5), xDir=(1, 0, 0), normal=(0, 0, 1))
    with pytest.raises(ag.cq.UnsupportedApi, match=r"^setting Plane\.origin$"):
        plane.origin = (0, 0, 0)
    with pytest.raises(ag.cq.UnsupportedApi, match=r"^deleting Plane\.origin$"):
        del plane.origin
    with pytest.raises(ag.cq.UnsupportedApi, match=r"^Plane\.rotated$"):
        _ = plane.rotated


def test_finite_origin_preserves_the_kernel_refusal() -> None:
    cq_program = "import sys\n" + _PRISM.replace("(2, 3, 5)", "(sys.float_info.max, 3, 5)")
    native_program = """
import sys
from arris.build import Workplane

plane = Workplane.of((sys.float_info.max, 3, 5), (0.75, 0, 1), x_axis=(0, 1, 0))
shifted = Workplane(plane.point(2, -1), plane.x, plane.y, plane.z)
result = shifted.rect(4, 6).extrude(5)
"""
    cq_result = ag.run(cq_program, dialect="cq")
    native = ag.run(native_program, dialect="arris")
    assert cq_result.status is native.status is ag.Status.ARRIS_REFUSAL
    assert cq_result.refusal == native.refusal
    assert cq_result.message == native.message


def test_decimal_perpendicular_directions_are_admitted() -> None:
    program = _PRISM.replace("(0, 2, 0)", "(0.1, 0.2, 0.3)")
    program = program.replace("(3, 0, 4)", "(0.2, 0.2, -0.2)")
    result = ag.run(program, dialect="cq")
    assert result.status is ag.Status.OK, result.message
    assert result.measures is not None
    assert fixture_cases.close(result.measures.volume, 120)
    assert fixture_cases.close(result.measures.area, 148)


def test_plane_docstring_examples_run() -> None:
    assert doctest.testmod(_plane).failed == 0
