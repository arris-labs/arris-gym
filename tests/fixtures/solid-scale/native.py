"""Supply the proposed shape operations to a single isolated cq control."""

from dataclasses import replace

import cadquery as cq

_named_plane = cq.Workplane.__init__


def _transform(source, built, point, radius):
    records = source._seams
    seams = None if records is None else tuple(
        replace(seam, point=point(seam.point), radius=radius(seam.radius))
        for seam in records
    )
    return cq.Solid._from_solid(built, seams, standalone_cylinder=source._standalone_cylinder)


def _scale(source, factor):
    solid = source._solid
    scaled = solid.apply(solid.model.scale_body(solid.body, factor))
    value = _transform(
        source, scaled, lambda p: tuple(x * factor for x in p), lambda r: r * factor
    )
    if _inspect_stage == "before_scale":
        show_object(source)
    if _inspect_stage == "scale":
        show_object(value)
    return value


def _translate(source, value):
    displacement = value._xyz if isinstance(value, cq.Vector) else value
    moved = source._solid.moved(displacement)
    return _transform(
        source,
        moved,
        lambda p: tuple(x + dx for x, dx in zip(p, displacement, strict=True)),
        lambda r: r,
    )


def _workplane(self, *args, **kwargs):
    if kwargs.keys() == {"obj"}:
        _named_plane(self, "XY")
        value = kwargs["obj"]
        object.__setattr__(self, "_stack", (value._solid,))
        object.__setattr__(self, "_seams", value._seams)
    else:
        _named_plane(self, *args, **kwargs)


cq.Solid.scale = _scale
cq.Solid.translate = _translate
cq.Vector.__neg__ = lambda v: cq.Vector(*(-x for x in v._xyz))
cq.Workplane.__init__ = _workplane
