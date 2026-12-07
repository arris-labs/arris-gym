"""Record standalone wire and placed box evidence before the three factories land."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from benchcad._bundle import _load
from boundaries import programs

from arris_gym import Sandbox, Status, dump_png, dump_text, score
from arris_gym.fidelity import OracleReport, OracleStatus
from arris_gym.fidelity._agreement import figures_agree

ROOT = Path(__file__).parent
ARCHIVE = ROOT.parent / "benchcad-vision2code" / "matched"
RECORDS = (
    ("astra", "gpt-6.2-astra", "phone_stand_000985_s20260505", "Solid.makeBox"),
    ("luna", "gpt-6-luna", "phone_stand_007788_s20260505", "Solid.rotate"),
)
DEADLINE = 5
SCORE_DEADLINE = 60


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def summary(result):
    return {
        **result.model_dump(mode="json", exclude={"body", "seconds"}),
        "body_sha256": None if result.body is None else result.body.sha256,
    }


def json_lines(path, rows):
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows))


def original_stages(label, program):
    if label == "astra":
        prefix, separator, _ = program.partition("slot = ")
        assert separator and prefix.endswith("\n")
        profile = (
            "wire = cq.Wire.makePolygon([Vector(x,0,z) for x,z in profile]+[Vector(0,0,0)])\n"
            "part = cq.Solid.extrudeLinear(wire, [], Vector(0,w,0))"
        )
        replacement = 'part = cq.Workplane("XZ").polyline(profile).close().extrude(-w).val()'
        result = "part"
    else:
        prefix, separator, _ = program.partition("# Panels are angled")
        assert separator and prefix.endswith("\n")
        profile = (
            "    wire = cq.Wire.makePolygon([cq.Vector(*p) for p in points] + [cq.Vector(*points[0])])\n"
            "    return cq.Solid.extrudeLinear(wire, [], cq.Vector(*direction))"
        )
        replacement = (
            "    profile = [(x, z) for x, _, z in points]\n"
            '    return cq.Workplane("XZ").polyline(profile).close().extrude(-direction[1]).val()'
        )
        result = "make_panel(left_panel, (0, thickness, 0))"
    assert program.count(profile) == prefix.count(profile) == 1
    prism = prefix + f"result = {result}\n"
    yield f"{label}-original", program
    yield f"{label}-prism", prism
    yield f"{label}-workplane-prism", prism.replace(profile, replacement)
    yield f"{label}-workplane-blocker", program.replace(profile, replacement)
    yield f"{label}-workplane", (ROOT / f"{label}-workplane.py").read_text()


def oracle(programs, output):
    paths = []
    for key, program in programs.items():
        path = output / f"{key}.py"
        path.write_text(program)
        paths.append(path)
    raw = output / "oracle-raw.jsonl"
    subprocess.run(
        [
            sys.executable,
            "tools/oracle_run.py",
            "--timeout",
            str(DEADLINE),
            "--workers",
            "4",
            "--out",
            raw,
            *paths,
        ],
        check=True,
    )
    reports = {}
    for line in raw.read_text().splitlines():
        row = json.loads(line)
        key = Path(row["path"]).stem
        payload = row["report"]
        payload["message"] = payload["message"].replace(
            str(Path.cwd() / "tools/oracle/worker.py"), "tools/oracle/worker.py"
        )
        report = OracleReport.model_validate(payload)
        assert report.program_sha256 == sha(programs[key])
        reports[key] = report
    return reports


def baseline(bundle, output, label, record_id):
    destination = output / f"{label}-baseline"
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
            destination,
            "--workers",
            "4",
            "--score-timeout",
            str(SCORE_DEADLINE),
        ],
        check=True,
    )
    replay = json.loads((destination / "comparison.json").read_text())
    (row,) = replay["rows"]
    assert row["task"]["record_id"] == record_id
    return replay["digest"], row


def record(matched, output, pictures):
    constructed = dict(programs())
    cadquery = {key: text for key, text in constructed.items() if ".native-" not in key}
    frozen = {}
    inputs = {}
    for label, model, record_id, blocker in RECORDS:
        bundle = matched / model
        _, records = _load(bundle)
        data = records[record_id]
        archived = next(
            row
            for line in (ARCHIVE / model / "upstream.jsonl").read_text().splitlines()
            if (row := json.loads(line))["record_id"] == record_id
        )
        assert data.prediction is not None
        program = data._program()
        assert sha(program) == data.prediction.program_sha256 == archived["program_sha256"]
        assert sha(data.target) == data.task.target_sha256 == archived["target_sha256"]
        assert data.upstream.model_dump(mode="json") == archived["grade"]
        digest, replay = baseline(bundle, output, label, record_id)
        assert replay["gym"]["program_sha256"] == sha(program)
        assert replay["gym"]["program_status"] == Status.UNSUPPORTED_API.value
        assert replay["task"]["target_sha256"] == sha(data.target)
        assert replay["upstream"]["iou"] == data.upstream.iou
        inputs[label] = (data, blocker, digest)
        frozen.update(original_stages(label, program))

    reports = oracle(cadquery | frozen, output)
    evidence = []
    stages = []
    with Sandbox() as sandbox:
        for key, program in constructed.items():
            row = {
                "probe": key,
                "program_sha256": sha(program),
                "source": "arris-gym constructed control",
                "licence": "MIT OR Apache-2.0",
            }
            if key in reports:
                row["oracle"] = reports[key].model_dump(mode="json", exclude={"seconds", "step"})
            else:
                result = sandbox.run(program, timeout=DEADLINE)
                (output / f"{key}.txt").write_text(dump_text(result))
                row["gym"] = summary(result)
            evidence.append(row)

        for label, model, record_id, _ in RECORDS:
            data, blocker, digest = inputs[label]
            target = sandbox.read_target(data.target, timeout=DEADLINE)
            assert target.status is Status.OK and target.body is not None
            for key, program in frozen.items():
                if not key.startswith(f"{label}-"):
                    continue
                report = reports[key]
                row = {
                    "record_id": record_id,
                    "stage": key.removeprefix(f"{label}-"),
                    "model": model,
                    "source": data.task.source,
                    "licence": data.task.licence,
                    "prediction_licence": data.prediction.licence,
                    "target_sha256": sha(data.target),
                    "original_program_sha256": sha(data._program()),
                    "oracle": report.model_dump(mode="json", exclude={"seconds", "step"}),
                }
                if key != f"{label}-prism":
                    result = sandbox.run(program, dialect="cq", timeout=DEADLINE)
                    (output / f"{key}.txt").write_text(dump_text(result))
                    row["gym"] = summary(result)
                    if key == f"{label}-original":
                        assert (result.status, result.message) == (
                            Status.UNSUPPORTED_API,
                            "cq.Wire",
                        )
                        row["baseline_comparison_digest"] = digest
                        row["upstream"] = data.upstream.model_dump(mode="json")
                    elif key == f"{label}-workplane-blocker":
                        assert (result.status, result.message) == (Status.UNSUPPORTED_API, blocker)
                    else:
                        reference = reports[
                            f"{label}-prism" if key.endswith("-prism") else f"{label}-original"
                        ]
                        assert result.status is Status.OK and result.measures and reference.measures
                        assert figures_agree(result.measures, reference.measures)
                        assert result.measures.solids == reference.measures.solids == 1
                        if key == f"{label}-workplane":
                            grade = score(
                                result, target.body, sandbox=sandbox, timeout=SCORE_DEADLINE
                            )
                            assert grade.status is Status.OK
                            row["score"] = grade.model_dump(mode="json")
                        if pictures:
                            dump_png(result, output / f"{key}.png")
                stages.append(row)
    json_lines(output / "boundaries.jsonl", evidence)
    json_lines(output / "stages.jsonl", stages)


def verify(output):
    for name in ("boundaries.jsonl", "stages.jsonl"):
        expected = map(json.loads, (ROOT / name).read_text().splitlines())
        observed = map(json.loads, (output / name).read_text().splitlines())
        for index, (old, new) in enumerate(zip(expected, observed, strict=True), 1):
            where = f"{name}:{index}"
            if "oracle" in old:
                old_report = OracleReport.model_validate(old.pop("oracle"))
                new_report = OracleReport.model_validate(new.pop("oracle"))
                if old_report.status is OracleStatus.OK:
                    # Fresh oracle STEP order and last bits may vary (ADR-0030).
                    omit = {"measures", "step_sha256"}
                    assert old_report.model_dump(exclude=omit) == new_report.model_dump(
                        exclude=omit
                    ), where
                    assert old_report.measures and new_report.measures, where
                    assert figures_agree(old_report.measures, new_report.measures), where
                    assert old_report.measures.solids == new_report.measures.solids, where
                    assert old_report.measures.faces == new_report.measures.faces, where
                else:
                    assert old_report == new_report, where
            assert old == new, where


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matched", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pictures", action="store_true")
    parser.add_argument("--verify", action="store_true", help="compare with the committed evidence")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    record(args.matched, args.output, args.pictures)
    if args.verify:
        verify(args.output)
