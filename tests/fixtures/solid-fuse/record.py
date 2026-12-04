"""Record the three frozen venturi probes and constructed controls offline."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from benchcad._bundle import _load
from oracle_run import run_many

from arris_gym import Sandbox, Status, dump_png, dump_text, score
from arris_gym.fidelity import OracleReport
from arris_gym.fidelity._agreement import BOUNDS_ABS, measure_deltas, within_tolerance

ROOT = Path(__file__).parent
ARCHIVE = ROOT.parent / "benchcad-vision2code"
NATIVE_HOOKS = (ROOT / "native.py").read_text() + "\n"
ORACLE_SEAMS = """import cadquery as cq

def _cone_seams(shape):
    return [edge.Center().toTuple() for edge in shape.Edges() if edge.geomType() == 'LINE']

"""
CASES = (
    ("matched/gpt-6.2-sol", "venturi_tube_009069_s20260505"),
    ("expansion/gpt-6.1-terra", "venturi_tube_005998_s20260505"),
    ("expansion/gpt-6.1-terra", "venturi_tube_001778_s20260505"),
)
PROGRAM_DEADLINE = 5.0
SCORE_DEADLINE = 60.0


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _prefix(program, stop, result):
    prefix, found, _ = program.partition(stop)
    assert found, stop
    return f"{prefix.rstrip()}\nresult = {result}\n"


def _stages(record_id, program):
    if record_id == CASES[0][1]:
        yield "stock", _prefix(program, "bore_radius", "body")
        loop_end = program.index("\nresult = body")
        stages = (
            ("entry", program.index("    bore ="), "entry"),
            ("bore", program.index("    body = body.cut"), "bore"),
            ("fuse", program.index("    body = body.cut"), "entry.fuse(bore)"),
            ("cut", loop_end, "body"),
        )
        for end, label in ((0.0, "first"), (1.0, "second")):
            for name, stop, expression in stages:
                # The first end is still cut before the second end is observed.
                yield (
                    f"{label}-{name}",
                    (
                        f"{program[:stop].rstrip()}\n    if end == {end}:\n"
                        f"        result = {expression}\n        break\n{program[stop:loop_end]}"
                    ),
                )
    elif record_id == CASES[1][1]:
        for name, stop in (
            ("left", "left_taper ="),
            ("left_taper", "middle ="),
            ("middle", "right_taper ="),
            ("right_taper", "right ="),
            ("right", "body ="),
            ("body", "left_bore ="),
            ("left_bore", "right_bore ="),
            ("right_bore", "result ="),
        ):
            yield name, _prefix(program, stop, name)
    else:
        for name, stop in (("body", "# Blind"), ("bore", "entry ="), ("entry", "result =")):
            yield name, _prefix(program, stop, name)
        yield "bore-cut", _prefix(program, "result =", "body.cut(bore)")
    yield "final", program


def _control_programs():
    base = "import cadquery as cq\np = cq.Vector(5, -2, 1)\n"
    for suffix, axis, seam in (
        ("x", (2, 0, 0), (6.5, -2, 2.5)),
        ("negative-x", (-2, 0, 0), (3.5, -2, -0.5)),
        ("y", (0, 3, 0), (5, -0.5, 2.5)),
        ("negative-y", (0, -3, 0), (5, -3.5, -0.5)),
        ("oblique", (1, 2, 3), None),
    ):
        frustum = base + f"d = cq.Vector{axis!r}\na = cq.Solid.makeCone(2, 1, 3, p, d)\n"
        yield f"frustum-{suffix}", frustum + "result = a\n"
        if seam is None:
            seam = (
                5 + 1.5 / 14**0.5,
                -2 + 3 / 14**0.5 + 4.5 / 13**0.5,
                1 + 4.5 / 14**0.5 - 3 / 13**0.5,
            )
        yield (
            f"seam-centre-{suffix}",
            frustum
            + (
                "import math\n"
                "centre, = _cone_seams(a)\n"
                f"seam_tolerance = {BOUNDS_ABS!r}\n"
                f"assert math.dist(centre, {seam!r}) <= seam_tolerance, centre\n"
                "result = a\n"
            ),
        )
        if suffix == "oblique":
            continue
        top = tuple(3 * ((v > 0) - (v < 0)) for v in axis)
        yield (
            f"binary-{suffix}",
            (
                frustum + f"at = p + cq.Vector{top!r}\n"
                "b = cq.Solid.makeCylinder(1, 2, at, d)\n"
                "result = a.fuse(b)\n"
            ),
        )
    x = base + "d = cq.Vector(1, 0, 0)\n"
    start = x + "stock = cq.Solid.makeCone(2, 1, 3, p, d)\n"
    yield (
        "binary-disjoint",
        start
        + (
            "other = cq.Solid.makeCylinder(1, 2, p + cq.Vector(6, 0, 0), d)\n"
            "result = stock.fuse(other)\n"
        ),
    )
    yield (
        "multi-disjoint",
        start
        + (
            "first = cq.Solid.makeCylinder(1, 2, p + cq.Vector(3, 0, 0), d)\n"
            "second = cq.Solid.makeCylinder(1, 2, p + cq.Vector(5, 0, 0), d)\n"
            "third = cq.Solid.makeCylinder(1, 2, p + cq.Vector(7, 0, 0), d)\n"
            "fourth = cq.Solid.makeCylinder(1, 2, p + cq.Vector(10, 0, 0), d)\n"
            "result = stock.fuse(first, second, third, fourth)\n"
        ),
    )
    yield (
        "fused-cylinder-seam",
        (
            "import cadquery as cq\n"
            'stock = cq.Workplane("XY").moveTo(1, 1).cylinder(4, 3)\n'
            "down = cq.Vector(0, 0, -1)\n"
            "cylinder = cq.Solid.makeCylinder(1, 6, cq.Vector(0.5, 1, 3), down)\n"
            "cone = cq.Solid.makeCone(0.5, 0.25, 1, cq.Vector(0.5, 1, -3), down)\n"
            'result = stock.cut(cylinder.fuse(cone)).edges("<X").chamfer(0.1)\n'
        ),
    )
    for name, radii, height, direction in (
        ("tip-at-end", (2, 0), 3, "d"),
        ("tip-at-start", (0, 2), 3, "d"),
        ("equal-radii", (1, 1), 3, "d"),
        ("zero-radii", (0, 0), 3, "d"),
        ("negative-first", (-1, 2), 3, "d"),
        ("negative-second", (2, -1), 3, "d"),
        ("zero-height", (2, 1), 0, "d"),
        ("negative-height", (2, 1), -3, "d"),
        ("zero-direction", (2, 1), 3, "cq.Vector(0, 0, 0)"),
        ("underflowing-direction", (2, 1), 3, "cq.Vector(1e-200, 0, 0)"),
        ("overflowing-direction", (2, 1), 3, "cq.Vector(1e308, 1e308, 1e308)"),
        ("nearly-equal-radii", (1, 1 + 9e-8), 3, "d"),
        ("resolved-radius-difference", (1, 1 + 1e-7), 3, "d"),
        ("unresolved-radius", (1, 9e-8), 3, "d"),
        ("minimum-radius", (1, 1e-7), 3, "d"),
        ("resolved-radius", (1, 1.1e-7), 3, "d"),
        ("unresolved-height", (1, 0), 9e-8, "d"),
        ("minimum-height", (1, 0), 1e-7, "d"),
        ("thin-profile", (1, 0), 2e-7, "d"),
        ("resolved-profile", (1, 0), 2.1e-7, "d"),
    ):
        r1, r2 = radii
        yield name, x + f"result = cq.Solid.makeCone({r1}, {r2}, {height}, p, {direction})\n"
    yield (
        "vector-arithmetic",
        x
        + (
            "origin = p + d * 1.5 + cq.Vector(0, 2, 0) * -2\n"
            "result = cq.Solid.makeCone(2.0, 1.0, 3.0, origin, d)\n"
        ),
    )


def _result(result):
    return {
        **result.model_dump(mode="json", exclude={"body", "seconds"}),
        "body_sha256": None if result.body is None else result.body.sha256,
    }


def _write_jsonl(path, rows):
    with path.open("w") as output:
        for row in rows:
            print(json.dumps(row, sort_keys=True), file=output)


def _oracle(programs, output):
    paths = []
    for (record_id, stage), program in programs.items():
        path = output / f"{record_id}-{stage}.py"
        path.write_text(program)
        paths.append(path)
    reports_path = output / "oracle-raw.jsonl"
    subprocess.run(
        [sys.executable, "tools/oracle_run.py", "--workers", "4", "--out", reports_path, *paths],
        check=True,
    )
    rows = (json.loads(line) for line in reports_path.read_text().splitlines())
    return {
        key: OracleReport.model_validate(row["report"])
        for key, row in zip(programs, rows, strict=True)
    }


def _record(bundles, output, pictures):
    programs = {("constructed", name): program for name, program in _control_programs()}
    replay = json.loads((ARCHIVE / "cq-plane" / "replay.json").read_text())
    baselines = {}
    inputs = {}
    for arm, record_id in CASES:
        bundle = bundles / arm
        _, arm_inputs = _load(bundle)
        data = arm_inputs[record_id]
        inputs[record_id] = data
        program = data._program()
        assert data.prediction is not None
        assert _sha(program) == data.prediction.program_sha256
        assert _sha(data.target) == data.task.target_sha256
        (archived,) = (
            row
            for row in map(json.loads, (ARCHIVE / arm / "upstream.jsonl").read_text().splitlines())
            if row["record_id"] == record_id
        )
        assert _sha(program) == archived["program_sha256"]
        assert _sha(data.target) == archived["target_sha256"]
        assert data.upstream.model_dump(mode="json") == archived["grade"]
        assert record_id in replay[arm]["unpaired_upstream_rows"]
        baseline = output / f"baseline-{record_id}"
        if not baseline.exists():
            subprocess.run(
                [
                    sys.executable,
                    "tools/benchcad/vision2code.py",
                    "replay",
                    "--bundle",
                    bundle,
                    "--record-id",
                    record_id,
                    "--out",
                    baseline,
                    "--workers",
                    "1",
                ],
                check=True,
            )
        baselines[record_id] = json.loads((baseline / "comparison.json").read_text())
        programs.update({(record_id, stage): text for stage, text in _stages(record_id, program)})

    oracle_programs = {
        key: (ORACLE_SEAMS + program if key[1].startswith("seam-centre-") else program)
        for key, program in programs.items()
    }
    oracle = _oracle(oracle_programs, output)
    stage_rows = []
    score_rows = []
    visuals = {}
    with Sandbox() as sandbox:
        for (record_id, stage), program in programs.items():
            result = sandbox.run(NATIVE_HOOKS + program, dialect="cq", timeout=PROGRAM_DEADLINE)
            report = oracle[record_id, stage]
            assert report.program_sha256 == _sha(oracle_programs[record_id, stage])
            row = {
                "record_id": record_id,
                "stage": stage,
                "gym": _result(result),
                "oracle": report.model_dump(mode="json", exclude={"seconds", "step"}),
            }
            if record_id == "constructed":
                row["program"] = program
            else:
                task = inputs[record_id].task
                row.update(source=task.source, licence=task.licence)
            if result.measures is not None and report.measures is not None:
                deltas = measure_deltas(result.measures, report.measures)
                row["deltas"] = deltas.model_dump(mode="json")
                row["measures_agree"] = within_tolerance(deltas)
                row["solids_agree"] = result.measures.solids == report.measures.solids
            stage_rows.append(row)
            if stage == "final":
                data = inputs[record_id]
                baseline = baselines[record_id]
                (old,) = baseline["rows"]
                assert old["gym"]["program_sha256"] == _sha(program)
                assert old["task"]["target_sha256"] == _sha(data.target)
                target = sandbox.read_target(data.target, timeout=PROGRAM_DEADLINE)
                assert target.status is Status.OK and target.body is not None
                found = score(result, target.body, sandbox=sandbox, timeout=SCORE_DEADLINE)
                original = sandbox.run(program, dialect="cq", timeout=PROGRAM_DEADLINE)
                assert original.status.value == old["gym"]["program_status"]
                score_rows.append(
                    {
                        "record_id": record_id,
                        "arm": next(arm for arm, name in CASES if name == record_id),
                        "source": data.task.source,
                        "licence": data.task.licence,
                        "target_sha256": data.task.target_sha256,
                        "target": _result(target),
                        "original": _result(original),
                        "baseline_score": old["gym"]["score"],
                        "baseline_comparison_digest": baseline["digest"],
                        "upstream": old["upstream"],
                        "score": found.model_dump(mode="json"),
                        "score_digest": found.digest(),
                    }
                )
            if stage in {"final", "first-fuse", "second-fuse", "frustum-oblique"} or (
                record_id == CASES[1][1] and stage == "body"
            ):
                visuals[record_id, stage] = (program, result)
        for name, (program, result) in visuals.items():
            stem = output / "-".join(name)
            stem.with_suffix(".txt").write_text(dump_text(result))
            if pictures:
                (report,) = run_many([program])
                if result.body is not None:
                    dump_png(result, stem.with_suffix(".gym.png"))
                if report.step is not None:
                    imported = sandbox.read_target(report.step)
                    if imported.body is not None:
                        dump_png(imported, stem.with_suffix(".oracle.png"))

    _write_jsonl(output / "stages.jsonl", stage_rows)
    _write_jsonl(output / "scores.jsonl", score_rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundles", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pictures", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    _record(args.bundles, args.output, args.pictures)
