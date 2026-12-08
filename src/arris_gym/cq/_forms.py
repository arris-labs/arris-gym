"""API forms: a call's arguments checked against the census's form for it.

ADR-0007. A call the subset implements still refuses an argument form the
census does not write, as `UnsupportedApi` naming the form the census's way
(`Workplane.box(num, num, num; combine=bool)`), never as `TypeError`.
Private.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping, Sequence
from typing import Concatenate

from arris_gym.cq._subset import CensusForm
from arris_gym.cq._unsupported import UnsupportedApi

__all__ = ["census_form", "kind_of", "numbers_of", "shape_of"]

# The census writes "call" for `Vector`, `Workplane` and `Sketch` values.
# Use class names since these classes decorate methods with this module.
_CALL = "call"
_CALL_CLASSES = ("Vector", "Workplane", "Sketch")
type _RuntimeAlias = tuple[type[object] | Callable[[], type[object]], str]


def kind_of(value: object, *, aliases: Sequence[_RuntimeAlias] = ()) -> str:
    """The census's kind of a runtime value: `num`, `bool`, `str`, `none`, `tuple`,
    `list` or `call` (a `Vector`, `Workplane` or `Sketch`); any other value is its type's name.
    An alias can give a class and its subclasses a kind for a particular form.

    >>> kind_of(1.5), kind_of(True), kind_of((1, 2)), kind_of({})
    ('num', 'bool', 'tuple', 'dict')
    """
    for resolve, kind in aliases:
        cls = resolve if isinstance(resolve, type) else resolve()
        if issubclass(type(value), cls):
            return kind
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int | float):
        return "num"
    if isinstance(value, str):
        return "str"
    if value is None:
        return "none"
    if isinstance(value, tuple):
        return "tuple"
    if isinstance(value, list):
        return "list"
    if type(value).__name__ in _CALL_CLASSES:
        return _CALL
    return type(value).__name__


def _form_text(
    name: str,
    args: Sequence[object],
    kwargs: Mapping[str, object],
    argument_kind: Callable[[object], str],
) -> str:
    """`name(kind, ...; keyword=kind, ...)`, keywords sorted: the census's spelling."""
    positional = ", ".join(argument_kind(a) for a in args)
    named = ", ".join(f"{k}={argument_kind(v)}" for k, v in sorted(kwargs.items()))
    inside = f"{positional}; {named}" if positional and named else positional or named
    return f"{name}({inside})"


def census_form[**P, R, S](
    name: str,
    positional: Sequence[Sequence[str] | None] | None = None,
    keywords: Mapping[str, Sequence[str]] | None = None,
    *,
    alternatives: Sequence[Sequence[Sequence[str] | None]] = (),
    keyword_alternatives: Sequence[Mapping[str, Sequence[str]]] = (),
    keyword_only: Mapping[str, Sequence[str]] | None = None,
    positional_only: Sequence[Sequence[str] | None] | None = None,
    runtime_aliases: Sequence[_RuntimeAlias] = (),
    runtime_kind: Callable[[object], str] | None = None,
) -> Callable[[Callable[Concatenate[S, P], R]], Callable[Concatenate[S, P], R]]:
    """Decorate a method so that only the census's form of it runs.

    `positional` holds, for each positional argument, the kinds it may be
    (`None` for any); the call must give exactly that many. `keywords` maps
    each keyword the call may give to the kinds it may be; any subset of
    them is accepted, in any order. `alternatives` are further positional
    shapes of the same call (`edges()` beside `edges(str)`).
    `keyword_alternatives` gives further independent sets of keywords.
    Each positional shape and keyword set produces its own declaration for
    `subset()`. `keyword_only` declares a form with all its keywords required.
    `positional_only` declares a form without keywords. With neither ordinary
    arguments nor separate forms specified, the decorator declares a call
    without arguments. `runtime_aliases` lets classes and their subclasses
    match declared kinds. A callable can resolve the class at validation
    time, for methods declared within the aliased class. `runtime_kind`
    supplies a classifier for both validation and refusal messages,
    overriding the usual classifier and its aliases. These checks use the
    stored text of keyword names. Any other form raises `UnsupportedApi`
    before the method runs.
    """
    separate = keyword_only is not None or positional_only is not None
    ordinary = (
        positional is not None or keywords is not None or alternatives or keyword_alternatives
    )
    shapes = (positional or (), *alternatives) if ordinary or not separate else ()
    forms = tuple(
        CensusForm(
            name,
            tuple(None if kinds is None else tuple(kinds) for kinds in slots),
            tuple((key, tuple(kinds)) for key, kinds in named.items()),
        )
        for slots in shapes
        for named in (keywords or {}, *keyword_alternatives)
    )
    if positional_only is not None:
        forms += (
            CensusForm(name, tuple(None if k is None else tuple(k) for k in positional_only)),
        )
    if keyword_only is not None:
        forms += (
            CensusForm(
                name,
                keywords=tuple((key, tuple(kinds)) for key, kinds in keyword_only.items()),
                required_keywords=tuple(keyword_only),
            ),
        )
    checks = tuple((form.positional, dict(form.keywords), form.required_keywords) for form in forms)
    check_kind = runtime_kind or functools.partial(kind_of, aliases=runtime_aliases)
    describe_kind = runtime_kind or kind_of

    def decorate(
        method: Callable[Concatenate[S, P], R],
    ) -> Callable[Concatenate[S, P], R]:
        @functools.wraps(method)
        def checked(self: S, /, *args: P.args, **kwargs: P.kwargs) -> R:
            checked_kwargs: Mapping[str, object] = kwargs
            if runtime_kind is not None and kwargs:
                checked_kwargs = {str.__str__(key): value for key, value in kwargs.items()}
            fits = any(
                len(args) == len(slots)
                and all(
                    kinds is None or check_kind(arg) in kinds
                    for arg, kinds in zip(args, slots, strict=True)
                )
                and all(key in checked_kwargs for key in required)
                and all(
                    key in allowed and check_kind(value) in allowed[key]
                    for key, value in checked_kwargs.items()
                )
                for slots, allowed, required in checks
            )
            if not fits:
                raise UnsupportedApi(_form_text(name, args, checked_kwargs, describe_kind))
            return method(self, *args, **kwargs)

        checked.__census_form__ = forms[0]  # type: ignore[attr-defined]
        checked.__census_alternatives__ = forms[1:]  # type: ignore[attr-defined]
        return checked

    return decorate


def shape_of(value: object) -> str:
    """What `value` is for a message: `3 numbers` for a tuple or list of numbers,
    `tuple of non-numbers` for one of other things, else its kind.

    >>> shape_of((1, 2, 3)), shape_of("a"), shape_of([1, "a"])
    ('3 numbers', 'str', 'list of non-numbers')
    """
    kind = kind_of(value)
    if isinstance(value, tuple | list):
        if all(kind_of(n) == "num" for n in value):
            return f"{len(value)} numbers"
        return f"{kind} of non-numbers"
    return kind


def numbers_of(value: object, count: Sequence[int]) -> tuple[float, ...] | None:
    """`value` as floats when it is a tuple or list of `count` numbers, else `None`.

    >>> numbers_of((1, 2), (2, 3)), numbers_of((1, 2, 3, 4), (2, 3))
    ((1.0, 2.0), None)
    """
    if (
        isinstance(value, tuple | list)
        and len(value) in count
        and all(kind_of(n) == "num" for n in value)
    ):
        return tuple(float(n) for n in value)
    return None
