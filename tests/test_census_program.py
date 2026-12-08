"""`census_program` counts what a program writes and never raises (ADR-0003).

The fixtures under `tests/fixtures/census/` were counted by hand from each
program; the properties build programs whose counts are known by construction.
"""

from __future__ import annotations

import ast
import doctest
import keyword
import subprocess
import sys
import warnings
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

import fixture_cases
from arris_gym.census import (
    NON_LITERAL,
    SELECTOR_METHODS,
    CorpusProgram,
    ProgramCensus,
    Unparsable,
    _program,
    census_program,
)

CASES = fixture_cases.load("census")


def census(text: str, stem: str = "p") -> ProgramCensus | Unparsable:
    """The census of `text`, with every warning raised as an error around it."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return census_program(CorpusProgram(stem=stem, family="fixture", text=text))


def counts(c: ProgramCensus) -> dict[str, object]:
    """A census as its fixture's `expected.json` writes it."""
    return {
        "calls": dict(c.calls),
        "forms": dict(c.forms),
        "selectors": dict(c.selectors),
        "unknown": dict(c.unknown),
        "end_form": c.end_form,
    }


@pytest.mark.parametrize("case", CASES, ids=[c.slug for c in CASES])
def test_a_census_fixture_counts_what_its_program_writes(case: fixture_cases.Case) -> None:
    got = census(case.program, stem=case.slug)
    assert got.stem == case.slug
    if "kind" in case.expected:
        assert isinstance(got, Unparsable), counts(got) if isinstance(got, ProgramCensus) else got
        assert (got.kind, got.message) == (case.expected["kind"], case.expected["message"])
    else:
        assert isinstance(got, ProgramCensus), got
        assert counts(got) == case.expected


def test_the_fixtures_cover_every_unparsable_kind_the_plan_names() -> None:
    kinds = {str(c.expected["kind"]) for c in CASES if "kind" in c.expected}
    assert kinds == {"SyntaxError", "RecursionError", "MemoryError"}


def test_a_count_out_of_key_order_is_refused() -> None:
    with pytest.raises(ValidationError, match="sorted"):
        ProgramCensus(
            stem="p",
            calls=(("b", 1), ("a", 1)),
            forms=(),
            selectors=(),
            unknown=(),
            foreign=(),
            end_form="other",
        )
    with pytest.raises(ValidationError, match="below 1"):
        ProgramCensus(
            stem="p", calls=(("a", 0),), forms=(), selectors=(), unknown=(), foreign=(), end_form=""
        )


def test_the_doctests_of_the_census_run() -> None:
    assert doctest.testmod(_program).failed == 0


# Fragments that put drawn text near Python, so many draws parse and many do not.
FRAGMENTS = (
    "import cadquery as cq\n",
    "from cadquery import Workplane as W\n",
    "cq.Workplane(",
    "W(",
    ".faces(",
    ".sketch()",
    ".finalize()",
    ".union(",
    "'>Z'",
    '"\\d"',
    ")",
    "(",
    "[",
    "]",
    ",",
    "*",
    "**",
    "=",
    " = ",
    "x",
    "result",
    "1",
    "-",
    ".",
    ":",
    "lambda: ",
    "def f(a):\n    ",
    "return ",
    "for p in x:\n    ",
    "match x:\n    case [*r]:\n        ",
    "show_object(",
    "\n",
    "\x00",
    "\ud800",
    "\\",
    "#",
)


@given(st.text() | st.lists(st.sampled_from(FRAGMENTS), max_size=40).map("".join))
def test_census_program_never_raises_on_any_text(text: str) -> None:
    got = census(text)
    assert isinstance(got, ProgramCensus | Unparsable)
    assert got.stem == "p"


IDENTIFIER = st.from_regex(r"[a-z][A-Za-z0-9_]{0,7}", fullmatch=True).filter(
    lambda name: not keyword.iskeyword(name)
)


@dataclass(frozen=True)
class Arg:
    """An argument's source text, its kind, the calls its text makes itself, and
    the string a `str` literal holds."""

    text: str
    kind: str
    calls: tuple[tuple[str, str], ...] = ()  # (call, form) pairs
    string: str | None = None

    @property
    def selector(self) -> str:
        return self.string if self.string is not None else NON_LITERAL


ARGS = st.one_of(
    st.text(max_size=8).map(lambda s: Arg(repr(s), "str", string=s)),
    st.integers(-(10**12), 10**12).map(lambda n: Arg(repr(n), "num")),
    st.floats(allow_nan=False, allow_infinity=False).map(lambda f: Arg(repr(f), "num")),
    st.booleans().map(lambda b: Arg(repr(b), "bool")),
    st.just(Arg("None", "none")),
    st.just(Arg("(1, 2)", "tuple")),
    st.just(Arg("[0, 1]", "list")),
    st.just(Arg("x", "name")),
    st.just(Arg("x + 1", "expr")),
    st.just(
        Arg(
            "cq.Vector(1, 2, 3)",
            "call",
            (("cq.Vector", "cq.Vector(num, num, num)"),),
        )
    ),
)


@dataclass(frozen=True)
class Link:
    """One drawn method call of a chain."""

    method: str
    args: tuple[Arg, ...]
    keywords: tuple[tuple[str, Arg], ...]  # sorted by name

    def text(self) -> str:
        parts = [a.text for a in self.args] + [f"{k}={a.text}" for k, a in self.keywords]
        return f".{self.method}({', '.join(parts)})"

    def form(self, receiver: str) -> str:
        positional = ", ".join(a.kind for a in self.args)
        named = ", ".join(f"{k}={a.kind}" for k, a in self.keywords)
        inside = f"{positional}; {named}" if positional and named else positional or named
        return f"{receiver}.{self.method}({inside})"

    def selector(self) -> str | None:
        if self.method not in SELECTOR_METHODS:
            return None
        if self.args:
            return self.args[0].selector
        return next((a.selector for k, a in self.keywords if k == "selector"), None)


LINKS = st.builds(
    Link,
    st.one_of(IDENTIFIER, st.sampled_from((*SELECTOR_METHODS, "sketch", "finalize"))),
    st.lists(ARGS, max_size=3).map(tuple),
    st.dictionaries(st.one_of(IDENTIFIER, st.just("selector")), ARGS, max_size=3).map(
        lambda d: tuple(sorted(d.items()))
    ),
)


@given(st.lists(LINKS, max_size=8), st.booleans())
def test_a_chain_built_from_drawn_calls_counts_exactly_those_calls(
    links: list[Link], one_statement_per_call: bool
) -> None:
    lines = ["import cadquery as cq", "x = 1", "result = cq.Workplane('XY')"]
    if one_statement_per_call and any(link.method == "sketch" for link in links):
        lines[-1] = "base = cq.Workplane('XY')"
        name = "base"
        for i, link in enumerate(links):
            lines.append(f"p{i} = {name}{link.text()}")
            name = f"p{i}"
        lines.append(f"result = {name}")
    elif one_statement_per_call:
        lines += [f"result = result{link.text()}" for link in links]
    else:
        lines[-1] += "".join(link.text() for link in links)
    calls: Counter[str] = Counter({"cq.Workplane": 1})
    forms: Counter[str] = Counter({"cq.Workplane(str)": 1})
    selectors: Counter[str] = Counter()
    receiver = "Workplane"
    for link in links:
        calls[f"{receiver}.{link.method}"] += 1
        forms[link.form(receiver)] += 1
        if link.method == "sketch":
            receiver = "Sketch"
        elif link.method == "finalize":
            receiver = "Workplane"
        for arg in (*link.args, *(a for _, a in link.keywords)):
            for call, form in arg.calls:
                calls[call] += 1
                forms[form] += 1
        selector = link.selector()
        if selector is not None:
            selectors[selector] += 1

    got = census("\n".join(lines) + "\n")

    assert isinstance(got, ProgramCensus), got
    assert dict(got.calls) == calls
    assert dict(got.forms) == forms
    assert dict(got.selectors) == selectors
    assert got.unknown == ()
    assert got.end_form == "result = …"


@pytest.mark.parametrize(
    "body",
    [
        "r = w.sketch().rect(1, 2, mode='a').finalize().extrude(3)",
        "s = w.sketch()\ns = s.rect(1, 2, mode='a')\np = s.finalize()\nr = p.extrude(3)",
    ],
)
def test_sketch_receivers_survive_bindings_and_finalize_restores_workplane(body: str) -> None:
    got = census(f"import cadquery as cq\nw = cq.Workplane()\n{body}\n")
    assert isinstance(got, ProgramCensus), got
    assert dict(got.forms) == {
        "cq.Workplane()": 1,
        "Workplane.sketch()": 1,
        "Sketch.rect(num, num; mode=str)": 1,
        "Sketch.finalize()": 1,
        "Workplane.extrude(num)": 1,
    }
    assert not got.unknown


def test_bindings_with_different_receivers_leave_a_name_unplaced() -> None:
    got = census("import cadquery as cq\nw = cq.Workplane()\nw = w.sketch()\nw.rect(1, 2)\n")
    assert isinstance(got, ProgramCensus), got
    assert dict(got.unknown) == {"w.sketch": 1, "w.rect": 1}


def test_foreign_calls_are_those_on_builtin_and_other_modules() -> None:
    case = next(c for c in CASES if c.slug == "aliased-import")
    got = census(case.program, stem=case.slug)
    assert isinstance(got, ProgramCensus)
    assert dict(got.foreign) == {"builtin.show_object": 1, "math.sqrt": 1}


@pytest.mark.parametrize(
    ("segment", "expected"),
    [
        (".b()", {"Workplane.b": 1}),
        (
            ".sketch().b().finalize().b()",
            {"Workplane.sketch": 1, "Sketch.b": 1, "Sketch.finalize": 1, "Workplane.b": 1},
        ),
    ],
)
def test_counting_a_chain_is_linear_in_its_length(
    monkeypatch: pytest.MonkeyPatch, segment: str, expected: dict[str, int]
) -> None:
    # The work is counted, not timed: each call node of a chain is placed once.
    repetitions = 2000 // sum(expected.values())
    n = repetitions * sum(expected.values())
    text = "import cadquery as cq\nx = cq.Workplane()" + segment * repetitions + "\n"
    steps = 0
    dotted = _program._Program.dotted

    def counted(self: _program._Program, node: ast.expr) -> str | None:
        nonlocal steps
        steps += 1
        return dotted(self, node)

    monkeypatch.setattr(_program._Program, "dotted", counted)
    got = census(text)
    assert isinstance(got, ProgramCensus), got
    assert dict(got.calls) == {
        "cq.Workplane": 1,
        **{call: count * repetitions for call, count in expected.items()},
    }
    assert steps <= 4 * (n + 1)


def _under_c_frames[T](depth: int, then: Callable[[], T]) -> T:
    """`then()` called under `depth` more C-level frames (each `map` one)."""
    if depth == 0:
        return then()
    return next(map(lambda _: _under_c_frames(depth - 1, then), [0]))


def test_whether_a_deep_program_parses_does_not_depend_on_the_callers_stack() -> None:
    # Chains around the parser's limit (about 5,000 calls on 3.12), each counted
    # at this depth and under 200 more C frames, which used to move the limit by 200.
    texts = [
        f"import cadquery as cq\nx = cq.Workplane(){'.b()' * n}\n" for n in range(4700, 5101, 25)
    ]
    here = [census(text) for text in texts]
    deep = _under_c_frames(200, lambda: [census(text) for text in texts])
    assert deep == here
    kinds = {type(got).__name__ for got in here}
    assert kinds == {"ProgramCensus", "Unparsable"}, "the chains no longer straddle the limit"


def test_the_builtins_are_those_of_the_interpreter_without_site() -> None:
    # `-S` leaves out what `site` adds (`exit`, `help`, `copyright`), `-I` the
    # caller's environment; a module's own attributes are not callables.
    names = subprocess.run(
        [sys.executable, "-I", "-S", "-c", "import builtins; print(*sorted(vars(builtins)))"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split()
    module_attributes = {"__doc__", "__loader__", "__name__", "__package__", "__spec__"}
    assert frozenset(names) - module_attributes == _program._PYTHON_BUILTINS


def test_wire_receiver_survives_import_alias_assignment_and_chain() -> None:
    row = census(
        "from cadquery import Wire as Path\n"
        "polygon = Path.makePolygon\n"
        "wire = polygon(vertices)\n"
        "wire.edges()\n"
        "result = Path.makePolygon(vertices).close()\n"
    )
    assert isinstance(row, ProgramCensus)
    assert dict(row.forms) == {
        "cq.Wire.makePolygon(name)": 2,
        "Wire.close()": 1,
        "Wire.edges()": 1,
    }
    assert not row.unknown


def test_extrusion_result_is_a_solid_through_aliases_and_chains() -> None:
    row = census(
        "from cadquery import Solid as Shape, Wire as Path, Vector as Vec\n"
        "extrude = Shape.extrudeLinear\n"
        "wire = Path.makePolygon(vertices)\n"
        "solid = extrude(wire, [], Vec(0, 2, 0))\n"
        "solid.clean()\n"
        "result = Shape.extrudeLinear(wire, [], Vec(0, 2, 0)).BoundingBox()\n"
    )
    assert isinstance(row, ProgramCensus)
    assert dict(row.forms) == {
        "Solid.BoundingBox()": 1,
        "Solid.clean()": 1,
        "cq.Solid.extrudeLinear(name, list, call)": 2,
        "cq.Vector(num, num, num)": 2,
        "cq.Wire.makePolygon(name)": 1,
    }
    assert not row.unknown


def test_placed_box_result_is_a_solid_through_aliases_and_chains() -> None:
    row = census(
        "from cadquery import Solid as Shape, Vector as Vec\n"
        "box = Shape.makeBox\n"
        "tool = box(2, 3, 4, Vec(-3, 5, 7))\n"
        "result = Shape.makeBox(4, 5, 6, Vec(-4, 4, 6)).cut(tool).clean()\n"
    )
    assert isinstance(row, ProgramCensus)
    assert dict(row.forms) == {
        "Solid.clean()": 1,
        "Solid.cut(name)": 1,
        "cq.Solid.makeBox(num, num, num, call)": 2,
        "cq.Vector(num, num, num)": 2,
    }
    assert not row.unknown


def test_solid_rotation_keeps_the_receiver_through_factory_alias_assignment_and_chain() -> None:
    row = census(
        "from cadquery import Solid as Shape, Vector as Vec, Workplane\n"
        "box = Shape.makeBox\n"
        "stock = box(2, 3, 4, Vec(-3, 5, 7))\n"
        "turned = stock.rotate((0, 0, 0), (0, 0, 1), -90)\n"
        "turned.BoundingBox()\n"
        "result = Workplane('XY').box(2, 3, 4).val().rotate((0, 0, 0), (0, 0, 1), 90).clean()\n"
    )
    assert isinstance(row, ProgramCensus)
    assert dict(row.forms) == {
        "Solid.BoundingBox()": 1,
        "Solid.clean()": 1,
        "Solid.rotate(tuple, tuple, num)": 2,
        "Workplane.box(num, num, num)": 1,
        "Workplane.val()": 1,
        "cq.Solid.makeBox(num, num, num, call)": 1,
        "cq.Vector(num, num, num)": 1,
        "cq.Workplane(str)": 1,
    }
    assert not row.unknown
