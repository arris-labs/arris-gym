"""Record locked oracle and frozen Matched Luna controls for standalone rotation."""

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

from benchcad._bundle import _load
from oracle_run import run_many

from arris_gym import ExecResult, Sandbox, Status, dump_text, score
from arris_gym.fidelity import OracleMeasures, OracleReport, OracleStatus
from arris_gym.fidelity._agreement import figures_agree

ROOT = Path(__file__).parent
MODEL = "gpt-6-luna"
RECORD = "phone_stand_007788_s20260505"
ARCHIVE = ROOT.parent / "benchcad-vision2code" / "matched" / MODEL
CONTROLS = ROOT.parent / "workplane-rotate"
BOUNDARIES = (
    "coincident",
    "coincident-infinite-angle",
    "coincident-zero",
    "infinite-angle",
    "infinite-end",
    "large-axis",
    "nan-angle",
    "nan-start-zero",
    "overflowing-difference",
    "zero",
)
REGRESSIONS = (
    "distant-axis-through-origin",
    "distant-offset-axis",
    "subnormal-squared-axis",
    "underflowing-squared-axis",
)
DEADLINE = 5
ORACLE_DEADLINE = 30
SCORE_DEADLINE = 60


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def edit(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)


def luna_probe(original):
    probe = original
    for side, angle in (("left", -42), ("right", 42)):
        panel = f"make_panel({side}_panel, (0, thickness, 0))"
        rotation = f".rotate((0, 0, 0), (0, 0, 1), {angle})"
        probe = edit(probe, panel + rotation, f"cq.Workplane(obj={panel}){rotation}.val()")
    return probe


def inputs(original):
    programs = {f"cq/{path.name}": path.read_text() for path in sorted((ROOT / "cq").glob("*.py"))}
    for case in BOUNDARIES:
        name = f"box-{case}.py"
        text = (CONTROLS / "cq" / name).read_text()
        programs[f"boundaries/{name}"] = edit(text, "source.rotate(", "source.val().rotate(")
    for case in REGRESSIONS:
        text = (ROOT.parent / "regression" / f"cq-rotate-{case}" / "program.py").read_text()
        programs[f"boundaries/box-{case}.py"] = edit(text, ".rotate(", ".val().rotate(")
        programs[f"workplane/box-{case}.py"] = text
    programs.update({"luna-original.py": original, "luna-workplane.py": luna_probe(original)})
    return programs


def record_oracle(programs, output):
    for name, text in programs.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    raw = output / "oracle-raw.jsonl"
    subprocess.run(
        [
            sys.executable,
            "tools/oracle_run.py",
            "--workers",
            "4",
            "--timeout",
            str(ORACLE_DEADLINE),
            "--out",
            raw,
            *(output / name for name in programs),
        ],
        check=True,
    )
    reports = {}
    for line in raw.read_text().splitlines():
        row = json.loads(line)
        name = Path(row["path"]).relative_to(output).as_posix()
        report = OracleReport.model_validate(row["report"])
        assert report.program_sha256 == sha(programs[name])
        reports[name] = report
    assert reports.keys() == programs.keys()
    (output / "oracle.jsonl").write_text(
        "".join(
            json.dumps(
                {
                    "path": name,
                    "report": report.model_dump(mode="json", exclude={"seconds", "step"}),
                },
                sort_keys=True,
            )
            + "\n"
            for name, report in reports.items()
        )
    )
    return reports


def check_geometry(reports):
    expected = {
        "box-offset": OracleMeasures(
            volume=48,
            area=88,
            centroid=(4, 0, 7),
            bounds=((2, -1, 4), (6, 1, 10)),
            faces=6,
            solids=1,
        ),
        "compound": OracleMeasures(
            volume=96,
            area=176,
            centroid=(-5, 7, 7),
            bounds=((-7, 2, 4), (-3, 12, 10)),
            faces=12,
            solids=2,
        ),
        "cylinder-rims": OracleMeasures(
            volume=1513 * math.pi / 96,
            area=math.pi * (161 + 15 * math.sqrt(2)) / 8,
            centroid=(1, 0, 1),
            bounds=((-1, -2, -1), (3, 2, 3)),
            faces=5,
            solids=1,
        ),
    }
    for name, figures in expected.items():
        result = reports[f"cq/{name}.py"]
        assert result.status is OracleStatus.OK and result.measures
        assert (result.measures.solids, result.measures.faces) == (figures.solids, figures.faces)
        assert figures_agree(result.measures, figures), name


def check_boundaries(reports):
    workplane = {
        Path(row["path"]).name: OracleReport.model_validate(row["report"])
        for row in map(json.loads, (CONTROLS / "oracle.jsonl").read_text().splitlines())
    }
    for case in (*BOUNDARIES, *REGRESSIONS):
        name = f"box-{case}.py"
        original = workplane[name] if case in BOUNDARIES else reports[f"workplane/{name}"]
        standalone = reports[f"boundaries/{name}"]
        assert (standalone.status, standalone.message) == (original.status, original.message), name
        if original.status is OracleStatus.OK:
            assert standalone.measures and original.measures
            assert figures_agree(standalone.measures, original.measures), name


def checked(result, reference):
    assert result.status is Status.OK and result.measures, result.message
    assert reference.status is OracleStatus.OK and reference.measures, reference.message
    assert result.measures.solids == reference.measures.solids
    assert figures_agree(result.measures, reference.measures)


def inspect_import(sandbox, step, path, program_sha256):
    target = sandbox.read_target(step, timeout=DEADLINE)
    assert target.status is Status.OK, target.message
    result = ExecResult(
        **target.model_dump(exclude={"step_sha256"}),
        program_sha256=program_sha256,
        dialect="cq",
        seconds=0,
    )
    sandbox.dump_png(result, path.with_suffix(".png"))
    path.with_suffix(".txt").write_text(dump_text(result))


def record(bundle, baseline, output, pictures):
    pins, records = _load(bundle)
    record = records[RECORD]
    archived = next(
        row
        for line in (ARCHIVE / "upstream.jsonl").read_text().splitlines()
        if (row := json.loads(line))["record_id"] == RECORD
    )
    assert record.prediction
    original = record._program()
    assert sha(original) == record.prediction.program_sha256 == archived["program_sha256"]
    assert sha(record.target) == record.task.target_sha256 == archived["target_sha256"]
    upstream = record.upstream.model_dump(mode="json")
    assert upstream == archived["grade"]
    comparison = json.loads(baseline.read_text())
    (row,) = comparison["rows"]
    assert row["task"] == record.task.model_dump(mode="json")
    assert row["gym"]["program_sha256"] == sha(original)
    assert row["upstream"] == record.upstream.model_dump(mode="json", exclude={"message"})
    assert row["gym"]["program_status"] == Status.UNSUPPORTED_API.value
    assert row["gym"]["score"]["reward"] == -1

    programs = inputs(original)
    reports = record_oracle(programs, output)
    check_geometry(reports)
    check_boundaries(reports)
    with Sandbox() as sandbox:
        original_result = sandbox.run(original, dialect="cq", timeout=DEADLINE)
        assert (original_result.status, original_result.message) == (
            Status.UNSUPPORTED_API,
            "Solid.rotate",
        )
        probe = sandbox.run(programs["luna-workplane.py"], dialect="cq", timeout=DEADLINE)
        checked(probe, reports["luna-original.py"])
        checked(probe, reports["luna-workplane.py"])
        assert probe.body is not None and probe.measures is not None
        assert probe.measures.faces == 14 and probe.measures.face_kinds == (("plane", 14),)
        target = sandbox.read_target(record.target, timeout=DEADLINE)
        assert target.status is Status.OK and target.body is not None, target.message
        assert target.step_sha256 == row["gym"]["step_sha256"]
        assert target.body.sha256 == row["gym"]["target_sha256"]
        grade = score(probe, target.body, sandbox=sandbox, timeout=SCORE_DEADLINE)
        assert grade.status is Status.OK and grade.field is not None, grade.message
        assert grade.field.voxel_iou_64 == upstream["iou"] == 0
        evidence = {
            "pins": pins.model_dump(mode="json"),
            "task": row["task"],
            "prediction": row["prediction"],
            "upstream": upstream,
            "original_replay": {
                "comparison_digest": comparison["digest"],
                "gym_digest": comparison["gym_digest"],
                "gym": row["gym"],
                "message": original_result.message,
            },
            "workplane_substitution": {
                **probe.model_dump(mode="json", exclude={"body", "seconds"}),
                "body_sha256": probe.body.sha256,
                "score": grade.model_dump(mode="json"),
            },
        }
        (output / "luna.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n")
        (output / "luna-workplane.txt").write_text(dump_text(probe))
        if pictures:
            curved = ("cq/cylinder-rims.py", "cq/clean-parallel.py")
            inspect = (*curved, "luna-original.py")
            oracle_steps = run_many([programs[name] for name in inspect], timeout=DEADLINE)
            for name, oracle in zip(inspect, oracle_steps, strict=True):
                assert oracle.program_sha256 == reports[name].program_sha256 and oracle.step
                assert oracle.measures and reports[name].measures
                assert figures_agree(oracle.measures, reports[name].measures)
                inspect_import(
                    sandbox,
                    oracle.step,
                    output / f"{Path(name).stem}.oracle",
                    oracle.program_sha256,
                )
            for name in curved:
                text = programs[name]
                line = next(line for line in text.splitlines() if line.startswith("turned = "))
                replacement = line.replace("source.rotate(", "cq.Workplane(obj=source).rotate(")
                workplane = edit(
                    edit(text, line, replacement), "cq.Workplane(obj=turned)", "turned"
                )
                result = sandbox.run(workplane, dialect="cq", timeout=DEADLINE)
                checked(result, reports[name])
                (output / f"{Path(name).stem}.gym.txt").write_text(dump_text(result))
                sandbox.dump_png(result, output / f"{Path(name).stem}.gym.png")
            sandbox.dump_png(probe, output / "luna-workplane.png")
            inspect_import(
                sandbox, record.target, output / "luna-target", archived["target_sha256"]
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pictures", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    record(args.bundle, args.baseline, args.output, args.pictures)
