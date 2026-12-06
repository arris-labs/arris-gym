"""Transient standalone probes loaded only inside the Gym program worker."""

import cadquery as cq

_original_cut = cq.Solid.cut
_original_scale = cq.Solid.scale
_original_translate = cq.Solid.translate
_original_workplane_init = cq.Workplane.__init__


class _CleanedSolid(cq.Solid):
    __slots__ = ()


def _mark_cleaned(solid):
    return _CleanedSolid._from_solid(
        solid._solid, solid._seams, standalone_cylinder=solid._standalone_cylinder
    )


def _binary_cut(self, *tools):
    if len(tools) == 1:
        (tool,) = tools
        return self._boolean_result(self._solid.cut(tool._solid), tools)
    return _original_cut(self, *tools)


def _clean(self):
    return _mark_cleaned(self)


def _scale(self, factor):
    moved = _original_scale(self, factor)
    return _mark_cleaned(moved) if isinstance(self, _CleanedSolid) else moved


def _translate(self, vec):
    moved = _original_translate(self, vec)
    return _mark_cleaned(moved) if isinstance(self, _CleanedSolid) else moved


def _workplane_init(self, *args, **kwargs):
    _original_workplane_init(self, *args, **kwargs)
    solid = kwargs.get("obj")
    if isinstance(solid, _CleanedSolid):
        object.__setattr__(self, "_unified_edge_solid", solid._solid)


cq.Solid.cut = _binary_cut


def _install_cleanup():
    cq.Solid.clean = _clean
    cq.Solid.translate = _translate
    cq.Solid.scale = _scale
    cq.Workplane.__init__ = _workplane_init
