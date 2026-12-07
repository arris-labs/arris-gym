"""Construct boundary programs for the locked oracle and the pinned wheel."""

from math import inf, nan, nextafter

RECTANGLE = [(0, 5, 0), (3, 5, 0), (3, 5, 4), (0, 5, 4)]
CONCAVE = [(0, 5, 0), (3, 5, 0), (3, 5, 1), (1, 5, 1), (1, 5, 4), (0, 5, 4)]
BOX_LIMIT = 1e-7


def closed(points):
    return [*points, points[0]]


def polygon(name, points, *, dy=-2, measure_wire=True):
    prefix = f"""import cadquery as cq
nan = float("nan")
inf = float("inf")
vertices = {points!r}
wire = cq.Wire.makePolygon([cq.Vector(*point) for point in vertices])
"""
    # With nonfinite inputs use a known solid to check that construction returned.
    result = "wire" if measure_wire else "cq.Workplane('XY').box(1, 1, 1)"
    yield f"{name}.make-polygon", prefix + f"result = {result}\n"
    yield (
        f"{name}.extrude",
        prefix + f"result = cq.Solid.extrudeLinear(wire, [], cq.Vector(0, {dy!r}, 0))\n",
    )
    if len(points) >= 3 and points[0] == points[-1]:
        yield (
            f"{name}.native-extrude",
            f"""from arris import Loop
from arris.build import Sketch, Workplane
nan = float("nan")
inf = float("inf")
vertices = {points!r}
plane = Workplane.of((0, vertices[0][1], 0), (0, -1, 0), (1, 0, 0))
outline = Loop.polygon([(x, z) for x, _, z in vertices[:-1]])
result = Sketch(plane, outline).extrude(-({dy!r}))
""",
        )


def box(name, length, *, corner=(-3, 5, 7)):
    yield (
        f"{name}.make-box",
        f"""import cadquery as cq
nan = float("nan")
inf = float("inf")
result = cq.Solid.makeBox({length!r}, 3, 4, cq.Vector{corner!r})
""",
    )
    yield (
        f"{name}.native-box",
        f"""from arris.build import Solid
nan = float("nan")
inf = float("inf")
corner = {corner!r}
x, y, z = corner
result = Solid.box(corner, (x + ({length!r}), y + 3, z + 4))
""",
    )


def programs():
    """Yield the probe ID and program text in the report order."""
    yield from polygon("rectangle-negative", closed(RECTANGLE))
    yield from polygon("rectangle-reversed", closed(list(reversed(RECTANGLE))))
    yield from polygon("rectangle-positive", closed(RECTANGLE), dy=2)
    yield from polygon("concave", closed(CONCAVE))
    yield from polygon("open", RECTANGLE)
    yield from polygon("too-few-distinct", closed(RECTANGLE[:2]))
    yield from polygon("one-point", closed(RECTANGLE[:1]))
    yield from polygon("duplicate-neighbor", closed([*RECTANGLE[:2], *RECTANGLE[1:]]))
    yield from polygon("duplicate-corner", closed([*RECTANGLE, RECTANGLE[1]]))
    yield from polygon("collinear-corner", closed([RECTANGLE[0], (1, 5, 0), *RECTANGLE[1:]]))
    yield from polygon("collinear-outline", closed([RECTANGLE[0], (1, 5, 0), RECTANGLE[1]]))
    yield from polygon("self-crossing", closed([RECTANGLE[0], (3, 5, 4), (0, 5, 4), (2, 5, 0)]))
    yield from polygon(
        "zero-area-self-crossing", closed([RECTANGLE[0], (3, 5, 4), (0, 5, 4), RECTANGLE[1]])
    )
    yield from polygon("varying-y", closed([*RECTANGLE[:2], (3, 6, 4), RECTANGLE[3]]))
    yield from polygon(
        "infinite-vertex", closed([*RECTANGLE[:2], (inf, 5, 4), RECTANGLE[3]]), measure_wire=False
    )
    yield from polygon(
        "nan-vertex", closed([*RECTANGLE[:2], (nan, 5, 4), RECTANGLE[3]]), measure_wire=False
    )
    yield from polygon("zero-normal", closed(RECTANGLE), dy=0)
    yield from polygon("short-normal", closed(RECTANGLE), dy=1e-7)
    yield from polygon("nan-normal", closed(RECTANGLE), dy=nan)
    yield from polygon("infinite-normal", closed(RECTANGLE), dy=inf)
    yield from box("box-positive", 2)
    yield from box("box-negative", -2)
    yield from box("box-zero", 0)
    yield from box("box-negative-limit", -BOX_LIMIT, corner=(0, 0, 0))
    yield from box("box-below-limit", nextafter(BOX_LIMIT, 0), corner=(0, 0, 0))
    yield from box("box-at-limit", BOX_LIMIT, corner=(0, 0, 0))
    yield from box("box-above-limit", nextafter(BOX_LIMIT, inf), corner=(0, 0, 0))
    yield from box("box-nan", nan)
    yield from box("box-infinite", inf)
    yield from box("box-infinite-corner", 2, corner=(inf, 5, 7))
