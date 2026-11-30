# ADR-0039: `cq.Solid` cylinders are placed in world coordinates

- Status: accepted
- Date: 2026-11-30

## Context

`cq.Solid` is the first blocker on 28 upstream-scored records in the
frozen Vision2Code box-centering replay. Twenty-one of those records
use cylinders as tools for `Workplane.cut`. The cylinder forms in
those tools supply a base point and sometimes a direction, both as
vectors. Both C2 censuses lack these calls. The human accepted these
forms and uses in `b8bb8fe`.
[Box-centering replay](../reports/benchcad-vision2code-box-centered.md) ·
[C2 censuses](../../tests/fixtures/c2/).

## Decision

Expose a frozen `Solid` in `arris_gym.cq` and the worker's `cadquery`
module. Its factory is
`Solid.makeCylinder(radius: float, height: float, pnt: Vector, dir: Vector = Vector(0, 0, 1), /) -> Solid`.
The base point and direction are in world coordinates. A full cylinder
runs from the base to the base plus the height times the unit direction.
Use `arris.build.Solid.cylinder(origin, axis, radius, height)` with
the supplied direction and retain the underlying solid privately.
The kernel validates the dimensions and direction. Keep its typed
refusals and messages verbatim.
[Pinned arris API](../ARRIS_API.md#solid).

The factory declares the three- and four-positional forms once for
the census and runtime under [ADR-0012](0012-reach-is-decided-statically-from-the-subsets-declarations.md).
`cq.subset()` collects those declarations and the factory checks
that the point and direction are `Vector` values. Direct construction,
keyword, tuple, omitted-base and explicit sweep forms remain outside
the subset. Unadmitted CadQuery names on the class or value raise
`UnsupportedApi`. CadQuery's factory in `cadquery/occ_impl/shapes.py`
delegates to `BRepPrimAPI_MakeCylinder` with a `gp_Ax2` at the base.
Its `Workplane.cut` in `cadquery/cq.py` accepts a solid operand.

`Workplane.cut(self, toCut: Workplane | Solid) -> Workplane` accepts
the standalone cylinder as one tool. Apply the existing cut to the
nearest stock and place the result on a child on the caller's plane.
Carry the tool's cylindrical seam record through the cut under
[ADR-0020](0020-a-cq-edge-selection-ranks-edges-by-their-centre-of-mass-and-a-blend-passes-over-seams-in-one-call.md).
For axial directions, use the measured radial sides below. For an
oblique direction, use the existing bounded seam key where placement
has no record. The Workplane operand path keeps its stock, pending
context and compound rules. `union` retains its Workplane operand.

The value selected as a `cq` program's result may be a standalone
`cq.Solid` or a `Workplane`. Resolve the standalone value to one arris
solid and use the existing body worker. The last `show_object`
argument, then `result`, then `r` win by presence. An invalid
selected value gives `runtime`, including a raw `arris.build.Solid`.
This amends the result types in
[ADR-0007](0007-a-cq-workplane-is-a-frozen-stack-over-arris-build.md)
and [ADR-0015](0015-a-cq-result-is-the-last-shown-value-then-result-then-r.md).

## Checked controls

The x86-64 control run at `b8bb8fe` used Python 3.12.3, CadQuery 2.3.0
and cadquery-ocp 7.9.3.0 in the oracle and arris 0.12.0 and NumPy 2.3.4
in Gym. Each row in the [oracle reports](../../tests/fixtures/cq-solid/oracle.jsonl)
records the exact program SHA-256. Two runs gave byte-identical reports
after removing wall-clock seconds.

The default, −Z and oblique cylinders have volume 6π, area 14π,
three faces and one solid. Both constructions of the default and
−Z cases agree under [ADR-0005](0005-the-agreement-tolerance-is-set-from-a-calibration-set.md).
Their centroids are (1, 1, 6) and (1, 1, 0). Their tight bounds are
(0, 0, 3) to (2, 2, 9) and (0, 0, −3) to (2, 2, 3), respectively.

For the oblique case, the direction vector is (2, −3, 6), with
norm 7. From base `p` and unit direction `u`, the centroid is
`p + 3u` and the end is `p + 6u`. Along world axis `i`, the
disc projects by `sqrt(1 - u[i]**2)` beyond the extrema of the
end centers. The kernels agree on volume, area, centroid and face
count. The body worker takes `Measures.bounds` from the conservative
`Model.bounds` query, which overestimates this cylinder by about
0.118695 on each Y side and 0.187686 on each Z side. The oracle's
bounds and the pinned wheel's `Model.tight_bounds` both match the
closed form. The [verdict](../../tests/fixtures/cq-solid/oblique-verdict.json)
classes the discrepancy as `arris_bug` in the fidelity comparison.
The [strict regression](../../tests/fixtures/regression/arris-oblique-cylinder-bounds/)
asserts the analytic bounds at the existing tolerance.

The offset through bore and the legacy Workplane cut each produce one
solid of genus one, with seven faces, volume `V = 96 − 4π`, area
`128 + 6π`, centroid `(−2π/V, −4π/V, 0)` and the stock bounds.
Both agree with their oracle reports under ADR-0005. The arris
text dump reported volume `83.43362938564083` and area
`146.8495559215388`. The four-view renders of the arris result
and imported oracle STEP show the same offset through bore. The
pre-lift body SHA-256 for [the legacy Workplane cut](../../tests/fixtures/cq-solid/legacy-cut.py)
is `d1fbea2083b072041cc1bf9ba70a0b839bed637907b7c8ed2b8b2209784c6066`.

The [seam placement probe](../../tests/fixtures/cq-solid/seam-placement.py)
checks +Z → +X, −Z → −X, +X → +Z, −X → −Z, +Y → +Z and −Y → −Z.
For the sampled oblique direction (2, −3, 6), the seam side is
(0, 2, 1)/√5. After the −Z cut, selecting `<X` on the cylindrical
face alone returns its seam at center (−0.5, 1, 0). When the stock is
a cylinder centered at (1, 1, 0), the same selector on the whole
cut body isolates the bore seam. The [chamfer control](../../tests/fixtures/cq-solid/seam-chamfer.py)
then returns `OCP.OCP.Standard.Standard_Failure: There are no suitable edges for chamfer or fillet`.

| Control | Oracle status | arris message under `OpDegenerateError` |
|---|---|---|
| Zero radius | `invalid` | `degenerate result: radius must be positive, not 0` |
| Negative radius | `runtime` | `degenerate result: radius must be positive, not -1` |
| Zero height | `invalid` | `degenerate result: height must be positive, not 0` |
| Negative height | `runtime` | `degenerate result: height must be positive, not -6` |
| Zero direction | `runtime` | `degenerate result: axis direction must be positive, not 0` |
| Tangent bore | `ok` | `degenerate result: two faces of one lump of the result meet at a tangent contact (+f3, +f7)` |

For negative height the CadQuery constructor returns a shape whose volume
query raises `OCP.OCP.Standard.Standard_ConstructionError`. The control
calls `Volume()` so the oracle records the exception as `runtime` in
the program. Returning the shape directly caused the oracle worker to
exit when it measured the shape. The tangent bore's arris refusal
carries the entities `+f3` and `+f7` and is a
[strict regression](../../tests/fixtures/regression/arris-tangent-cylinder-bore/).
The tangent oracle STEP also fails arris import with `Topology` and
the message `#15: loop 0 of f7 is open at junction 0: v7 then v9`.

| Control | Oracle report digest |
|---|---|
| Bore | `e9658e6f81d7945d78e6d4e30eccb76acbc264039e1a0a9a2c337777e75c94f9` |
| Default | `98f0d9879110a96fe76d135773641412168f0d9c85a493ce8bfd146194650b06` |
| Legacy cut | `270c0f810ab009ca934f371b0a3e1388a8cedb452a3052d1f1e402bd942d61e1` |
| Negative height | `dde55eb83deec088f400ac993e25890e9c49ca7e4d67b7afe5acc4a4f51924a4` |
| Negative radius | `9d9d8b20de4c33f5241ce1fd934cd2551994182368a10bb40a0293e3055bca3a` |
| Negative Z | `4bae5b60d0d9017c1d7678b3c16444d91a5621e8ace9967cbaf1fdecd6f51bf4` |
| Oblique | `67e9a98674c9bf578f11cdc496f2b3c0b0984fb049ff44cb10f605f53bea213e` |
| Seam chamfer | `ea18166f1e8ea23ac17b01ef5e524bd7886490081644ee397c046a68588372d9` |
| Seam placement | `2eceb496906d72de371aa4da55685b0bd2d4fc9e763eb3a666e51886fb91bd7b` |
| Tangent | `23eede9af39f1c768c43878a823b9b418e1ae9d76d20603ca4c8ebb41e77e9cc` |
| Zero direction | `04a9881982a9a53dd9e17c5d79d1db3fcb3334b6089337b5e64820bbcf666c05` |
| Zero height | `9e53557659dcc02a2c86874ba57f00c83322039a5c5755348abd7e76d7748fdc` |
| Zero radius | `699d70eadc7f2d8d7f7e64c86818d2cc55584ea69df184c348fde4dff7ce3ee6` |

## Consequences

- Record replay outcomes for all 28 first blockers. The version 1
  reward calculation applies to the newly built bodies under
  [ADR-0021](0021-an-arris-bump-moves-the-recorded-arris-version-not-the-rewards.md).
- Tightening the shared body-worker bounds query affects both dialects
  and imported targets. The plan tracks that measurement decision.

## Alternatives considered

- Defer the constructor and retain all 28 first blockers.
- Add cones, lofts and standalone booleans in this lift. Those calls
  need additional geometry and receiver semantics beyond the shared
  cylinder-tool forms.

## Reproduction

Run from the repository root. Use `tools/oracle_run.py` with the locked
oracle environment. The Python block compares the normalized
reports byte for byte and executes the arris equivalents in the
sandbox.

```sh
uv sync --locked --project tools/oracle
probe=.scratch/inspect/cq-solid
mkdir -p "$probe"
uv run --locked python tools/oracle_run.py --workers 2 \
  --out "$probe/oracle.jsonl" tests/fixtures/cq-solid/*.py
uv run --locked python - "$probe" <<'PY'
import json
import sys
from pathlib import Path

from arris_gym import dump_png, dump_text, run
from arris_gym.fidelity import FidelityOutcome, OracleReport, Verdict, compare

root = Path("tests/fixtures/cq-solid")
scratch = Path(sys.argv[1])
rows = []
reports = {}
for line in (scratch / "oracle.jsonl").read_text().splitlines():
    row = json.loads(line)
    row["report"].pop("seconds")
    report = OracleReport.model_validate(row["report"])
    reports[Path(row["path"]).stem] = report
    print(row["path"], report.digest())
    rows.append(json.dumps(row, sort_keys=True) + "\n")
assert "".join(rows) == (root / "oracle.jsonl").read_text()

cases = {
    "default": ((0, 0, 1), 1, 6),
    "negative-z": ((0, 0, -1), 1, 6),
    "oblique": ((2, -3, 6), 1, 6),
    "zero-radius": ((0, 0, 1), 0, 6),
    "negative-radius": ((0, 0, 1), -1, 6),
    "zero-height": ((0, 0, 1), 1, 0),
    "negative-height": ((0, 0, 1), 1, -6),
    "zero-direction": ((0, 0, 0), 1, 6),
}
programs = {
    name: ("import arris.build as b\n\n"
           f"result = b.Solid.cylinder((1, 1, 3), {direction}, {radius}, {height})\n")
    for name, (direction, radius, height) in cases.items()
}
regression = root.parent / "regression"
programs["tangent"] = (regression / "arris-tangent-cylinder-bore/program.py").read_text()
programs["bore"] = programs["tangent"].replace("(1, 1, 3)", "(0.5, 1, 3)")
for name, program in programs.items():
    result = run(program, dialect="arris")
    print(name, dump_text(result))
    if name in ("default", "negative-z", "bore"):
        assert compare(result, reports[name]).outcome is FidelityOutcome.AGREE
    if name == "oblique":
        verdict = Verdict.model_validate_json((root / "oblique-verdict.json").read_text())
        assert compare(result, reports[name], verdict=verdict).disagreement is verdict.disagreement
        assert verdict.evidence.kind == "closed_form"
        probe = program + f"""
import math

expected = {verdict.evidence.bounds!r}
actual = result.model.tight_bounds(result.body)
assert actual is not None
for got, want in zip(actual, expected, strict=True):
    assert math.dist(got, want) < 1e-9, (got, want)
"""
        assert run(probe, dialect="arris").status.value == "ok"
    if name == "bore":
        dump_png(result, scratch / "bore.arris.png")
legacy = run((root / "legacy-cut.py").read_text(), dialect="cq")
assert compare(legacy, reports["legacy-cut"]).outcome is FidelityOutcome.AGREE
assert legacy.body is not None
assert legacy.body.sha256 == "d1fbea2083b072041cc1bf9ba70a0b839bed637907b7c8ed2b8b2209784c6066"
PY
```

## Amendment (2026-11-30)

For a selected standalone `cq.Solid`, `Measures.bounds` uses
`Model.tight_bounds` on the checked body in the isolated body worker.
A boolean in a successful `cq` program frame selects that query.
The body worker reads the body bytes and runs the full check before
computing all measures. Workplane results,
the arris dialect and STEP targets use `Model.bounds`. The reward worker
continues to measure the deserialized candidate and target under version 1.

The oblique `cq` fixture agrees with the oracle and projected disc bounds
under ADR-0005. The arris regression retains its strict `xfail` for the
shared query. [Sandbox architecture](../ARCHITECTURE.md#the-sandbox)
· [Cylinder tests](../../tests/test_cq_solid.py)

### Degenerate inputs

The factory delegates dimension validation to arris. A radius or height
of zero is an `arris_refusal` in Gym and an `invalid` shape in the oracle.
The fidelity comparison records these two outcomes as `by_design`.

### Factory receiver

`makeCylinder` is available on the `cq.Solid` class. Access through a
cylinder value raises `UnsupportedApi("Solid.makeCylinder")` like other
standalone solid methods.
[Regression fixture](../../tests/fixtures/regression/cq-cylinder-instance-factory/).
