"""Record native probe and locked oracle outcomes for the two Matched Luna cuts."""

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
from arris_gym.fidelity._agreement import measure_deltas, within_tolerance

ROOT = Path(__file__).parent
ARCHIVE = ROOT.parent / "benchcad-vision2code" / "matched" / "gpt-6-luna"
NATIVE = (ROOT / "native.py").read_text() + "\n"
NATIVE_WITH_CLEANUP = NATIVE + "_install_cleanup()\n"
RECORDS = ("lobed_knob_002911_s20260505", "lobed_knob_008970_s20260505")
PROGRAM_DEADLINE = 5.0
SCORE_DEADLINE = 60.0
BOX = 'import cadquery as cq\nbox = cq.Workplane("XY").box(4, 4, 4).val()\n'
SPLIT_SIDE = """import cadquery as cq
stock = cq.Workplane("YZ").cylinder(4, 5).val()
tool = cq.Workplane("XY").box(6, 12, 20).translate((0, -5, 0)).val()
base = stock.cut(tool)
"""


def _controls():
    yield (
        "through-bore",
        BOX + "tool = cq.Solid.makeCylinder(1, 6, cq.Vector(0, 0, -3))\nresult = box.cut(tool)\n",
    )
    yield (
        "split-box",
        """import cadquery as cq
stock = cq.Workplane("XY").box(6, 2, 2).val()
tool = cq.Workplane("XY").box(2, 4, 4).val()
result = stock.cut(tool)
""",
    )
    yield "disjoint", BOX + "result = box.cut(box.translate((8, 0, 0)))\n"
    yield "complete-removal", BOX + "result = box.cut(box.scale(2))\n"
    yield "split-side-raw", SPLIT_SIDE + "result = base\n"
    yield "split-side-clean", SPLIT_SIDE + "result = base.clean()\n"
    parallel = '.edges("|X").chamfer(0.25)\n'
    yield "split-side-parallel", SPLIT_SIDE + "result = cq.Workplane(obj=base.clean())" + parallel
    yield (
        "split-side-rim",
        SPLIT_SIDE + 'result = cq.Workplane(obj=base.clean()).edges(">X").chamfer(0.25)\n',
    )
    yield (
        "split-side-unfiltered",
        SPLIT_SIDE + "result = cq.Workplane(obj=base.clean()).chamfer(0.25)\n",
    )
    yield (
        "split-side-original",
        SPLIT_SIDE + "cleaned = base.clean()\nresult = cq.Workplane(obj=base)" + parallel,
    )
    yield (
        "split-side-moved",
        SPLIT_SIDE + "result = cq.Workplane(obj=base.clean().translate((2, 1, 3)))" + parallel,
    )
    yield (
        "split-side-scaled",
        SPLIT_SIDE + 'result = cq.Workplane(obj=base.clean().scale(2)).edges("|X").chamfer(0.5)\n',
    )
    trimmed = SPLIT_SIDE + (
        'trim = cq.Workplane("XY").box(2, 12, 12).translate((2, 0, 0)).val()\n'
        "rebuilt = base.clean().cut(trim)\n"
    )
    yield "split-side-new-cut", trimmed + "result = cq.Workplane(obj=rebuilt)" + parallel
    yield "split-side-reclean", trimmed + "result = cq.Workplane(obj=rebuilt.clean())" + parallel
    yield (
        "placed-seam",
        "import cadquery as cq\n"
        'stock = cq.Workplane("XY").moveTo(1, 1).cylinder(4, 3).val()\n'
        "tool = cq.Solid.makeCylinder(1, 6, cq.Vector(0.5, 1, 3), cq.Vector(0, 0, -1))\n"
        'result = cq.Workplane(obj=stock.cut(tool).clean()).edges("<X").chamfer(0.1)\n',
    )


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _gym(result):
    return {
        **result.model_dump(mode="json", exclude={"body", "seconds"}),
        "body_sha256": None if result.body is None else result.body.sha256,
    }


def _baseline(bundle, output, record_id):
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
                "--score-timeout",
                "60",
            ],
            check=True,
        )
    return json.loads((baseline / "comparison.json").read_text())


def _stages(record_id, text):
    prefix, found, result = text.partition("\nresult = ")
    assert found
    stock, tool = ("part", "through_hole") if record_id == RECORDS[0] else ("body", "bore")
    yield "stock", f"{prefix}\nresult = {stock}\n"
    yield "tool", f"{prefix}\nresult = {tool}\n"
    if result.rstrip().endswith(".clean()"):
        yield "cut", f"{prefix}\nresult = {stock}.cut({tool})\n"
        yield "clean", text
    else:
        yield "cut", text


def _oracle(programs, output):
    paths = []
    for key, program in programs.items():
        path = output / ("-".join(key) + ".py")
        path.write_text(program)
        paths.append(path)
    out = output / "oracle-raw.jsonl"
    subprocess.run(
        [sys.executable, "tools/oracle_run.py", "--workers", "4", "--out", out, *paths], check=True
    )
    reports = []
    for line in out.read_text().splitlines():
        raw = json.loads(line)["report"]
        # A worker traceback includes the checkout's absolute path.
        raw["message"] = raw["message"].replace(
            str(Path.cwd() / "tools/oracle/worker.py"), "tools/oracle/worker.py"
        )
        reports.append(OracleReport.model_validate(raw))
    return dict(zip(programs, reports, strict=True))


def _inspect(sandbox, output, key, program, result, score_result, pictures):
    stem = output / "-".join(key)
    stem.with_suffix(".txt").write_text(
        dump_text(result)
        + ("" if score_result is None else score_result.model_dump_json(indent=2) + "\n")
    )
    if not pictures:
        return
    if result.body is not None:
        dump_png(result, stem.with_suffix(".gym.png"))
    (report,) = run_many([program])
    if report.step is not None:
        imported = sandbox.read_target(report.step)
        if imported.body is not None:
            dump_png(imported, stem.with_suffix(".oracle.png"))


def _write(path, rows):
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))


def _record(bundle, output, pictures):
    _, inputs = _load(bundle)
    archived = {
        row["record_id"]: row
        for row in map(json.loads, (ARCHIVE / "upstream.jsonl").read_text().splitlines())
    }
    controls = {("constructed", name): program for name, program in _controls()}
    programs = dict(controls)
    baselines = {}
    for record_id in RECORDS:
        data = inputs[record_id]
        text = data._program()
        assert data.prediction is not None
        assert _sha(text) == data.prediction.program_sha256 == archived[record_id]["program_sha256"]
        assert _sha(data.target) == data.task.target_sha256 == archived[record_id]["target_sha256"]
        assert data.upstream.model_dump(mode="json") == archived[record_id]["grade"]
        baselines[record_id] = _baseline(bundle, output, record_id)
        programs.update(
            {(record_id, stage): program for stage, program in _stages(record_id, text)}
        )

    oracle = _oracle(programs, output)
    rows = []
    baselines_rows = []
    with Sandbox() as sandbox:
        targets = {}
        for record_id in RECORDS:
            data = inputs[record_id]
            comparison = baselines[record_id]
            (old,) = comparison["rows"]
            original = sandbox.run(data._program(), dialect="cq", timeout=PROGRAM_DEADLINE)
            assert original.status.value == old["gym"]["program_status"]
            assert old["gym"]["program_sha256"] == _sha(data._program())
            assert old["task"]["target_sha256"] == _sha(data.target)
            assert old["upstream"]["iou"] == archived[record_id]["grade"]["iou"]
            cut_only = sandbox.run(NATIVE + data._program(), dialect="cq", timeout=PROGRAM_DEADLINE)
            target = sandbox.read_target(data.target, timeout=PROGRAM_DEADLINE)
            assert target.status is Status.OK and target.body is not None
            targets[record_id] = target.body
            baselines_rows.append(
                {
                    "record_id": record_id,
                    "source": data.task.source,
                    "licence": data.task.licence,
                    "prediction_licence": data.prediction.licence,
                    "program_sha256": archived[record_id]["program_sha256"],
                    "target_sha256": archived[record_id]["target_sha256"],
                    "target": _gym(target),
                    "original": _gym(original),
                    "cut_only": _gym(cut_only),
                    "baseline_score": old["gym"]["score"],
                    "baseline_comparison_digest": comparison["digest"],
                    "upstream": archived[record_id]["grade"],
                }
            )
        for key, program in programs.items():
            record_id, stage = key
            result = sandbox.run(
                NATIVE_WITH_CLEANUP + program, dialect="cq", timeout=PROGRAM_DEADLINE
            )
            report = oracle[key]
            assert report.program_sha256 == _sha(program)
            row = {
                "record_id": record_id,
                "stage": stage,
                "gym": _gym(result),
                "oracle": report.model_dump(mode="json", exclude={"seconds", "step"}),
            }
            score_result = None
            if key in controls:
                row["program"] = program
            else:
                data = inputs[record_id]
                row.update(
                    source=data.task.source,
                    licence=data.task.licence,
                    prediction_licence=data.prediction.licence,
                )
                score_result = score(
                    result, targets[record_id], sandbox=sandbox, timeout=SCORE_DEADLINE
                )
                row.update(
                    score=score_result.model_dump(mode="json"), score_digest=score_result.digest()
                )
            if result.measures is not None and report.measures is not None:
                deltas = measure_deltas(result.measures, report.measures)
                row.update(
                    deltas=deltas.model_dump(mode="json"),
                    measures_agree=within_tolerance(deltas),
                    solids_agree=result.measures.solids == report.measures.solids,
                )
            rows.append(row)
            if stage not in {"stock", "tool"}:
                _inspect(sandbox, output, key, program, result, score_result, pictures)
    _write(output / "stages.jsonl", rows)
    _write(output / "baselines.jsonl", baselines_rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pictures", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    _record(args.bundle, args.output, args.pictures)
