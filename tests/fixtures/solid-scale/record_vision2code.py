"""Measure the 14 frozen predictions on the proposed transforms in workers."""

import json
import sys
from collections import defaultdict
from pathlib import Path

from arris_gym import dump_png, dump_text, read_target, run
from benchcad_replay_cases import frozen_inputs, pilot
from oracle_run import run_many

ROOT = Path(__file__).parent
NATIVE_HOOKS = (ROOT / "native.py").read_text() + "\n"
ORACLE_HOOK = """import cadquery as cq
_original_scale = cq.Shape.scale
def _remember_scale(source, factor):
    value = _original_scale(source, factor)
    show_object(source if _inspect_stage == "before_scale" else value)
    return value
cq.Shape.scale = _remember_scale
"""
STAGES = ("before_scale", "scale", "placement")
INSPECT_IDS = {"lobed_knob_001098_s20260505", "phone_stand_010522_s20260505"}


def instrument(stage, hooks, program):
    return f"_inspect_stage = {stage!r}\n" + hooks + program


def record(output):
    historical = map(
        json.loads,
        (ROOT.parent / "workplane-val" / "vision2code.jsonl").read_text().splitlines(),
    )
    pilot_files = pilot.__wrapped__()
    arms = defaultdict(list)
    for row in historical:
        if row["next"] in ("Solid.scale", "Solid.translate"):
            arms[row["arm"]].append(row)

    cases = []
    for arm, rows in arms.items():
        inputs, predictions = frozen_inputs(arm, pilot_files)
        for row in rows:
            record_id = row["record_id"]
            task, _, grade = inputs[record_id]
            prediction = predictions[record_id]
            assert prediction["program_sha256"] == row["program_sha256"]
            assert (task["source"], task["licence"]) == (row["source"], row["licence"])
            assert grade["outcome"] == "scored"
            cases.append((row, prediction["program"]))

    oracle_cases = [
        program if stage == "placement" else instrument(stage, ORACLE_HOOK, program)
        for _, program in cases
        for stage in STAGES
    ]
    reports = iter(run_many(oracle_cases, workers=2))
    with (output / "vision2code.jsonl").open("w") as out:
        for row, program in cases:
            observations = {}
            for stage in STAGES:
                report = next(reports)
                local = run(instrument(stage, NATIVE_HOOKS, program), dialect="cq", timeout=60)
                record = local.model_dump(mode="json", exclude={"body", "seconds"})
                if local.body is not None:
                    record["body_sha256"] = local.body.sha256
                observations[stage] = {
                    "gym": record,
                    "oracle": report.model_dump(mode="json", exclude={"seconds", "step"}),
                }
                record_id = row["record_id"]
                if stage == "placement" and record_id in INSPECT_IDS:
                    (output / f"{record_id}.txt").write_text(dump_text(local))
                    dump_png(local, output / f"{record_id}.native.png")
                    assert report.step is not None
                    dump_png(read_target(report.step), output / f"{record_id}.oracle.png")
            out.write(json.dumps({**row, "stages": observations}, sort_keys=True) + "\n")


if __name__ == "__main__":
    record(Path(sys.argv[1]))
