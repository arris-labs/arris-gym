"""Render the CAD-Recode validation comparison from the verified offline replay."""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_FIXTURES = _ROOT / "tests" / "fixtures"
_FROZEN = _FIXTURES / "cadrecode-model"
_REFERENCES = _FIXTURES / "cadrecode-references"
_ReportData = dict[str, Any]
_DEMO_URL = (
    "https://github.com/filaPro/cad-recode/blob/3d51f94d06fc602e155b332b162e31a93f678bab/demo.ipynb"
)
_CHECKPOINT_URL = (
    "https://huggingface.co/filapro/cad-recode/tree/1e070ab9a4ccd56a768444ffb01732230548be45"
)
_DATA_URL = "https://huggingface.co/datasets/filapro/cad-recode/tree"


def _table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> str:
    return "\n".join(
        "| " + " | ".join(map(str, row)) + " |" for row in (headers, ["---"] * len(headers), *rows)
    )


def _read_replay(replay: Path) -> tuple[_ReportData, list[_ReportData], str]:
    rows_bytes = (replay / "rows.jsonl").read_bytes()
    summary_bytes = (replay / "summary.json").read_bytes()
    summary = json.loads(summary_bytes)
    unsigned = {key: value for key, value in summary.items() if key != "digest"}
    canonical = json.dumps(unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if summary["digest"] != hashlib.sha256(canonical.encode()).hexdigest():
        raise ValueError("the replay summary digest does not match its contents")
    if summary["rows_sha256"] != hashlib.sha256(rows_bytes).hexdigest():
        raise ValueError("the replay rows do not match the summary")
    for key, path in (
        ("reference_manifest_sha256", _REFERENCES / "manifest.json"),
        ("prediction_manifest_sha256", _FROZEN / "predictions" / "manifest.json"),
        ("mesh_manifest_sha256", _FROZEN / "meshes" / "manifest.json"),
    ):
        if summary[key] != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError(f"{path} does not match the replay summary")
    rows = [json.loads(line) for line in rows_bytes.splitlines()]
    stems = [row["gym"]["input"]["stem"] for row in rows]
    if len(stems) != summary["records"] or stems != sorted(set(stems)):
        raise ValueError("the replay does not contain distinct rows in canonical order")
    reference_path = _REFERENCES / "replay" / "rows.jsonl"
    reference_rows = [json.loads(line) for line in reference_path.read_bytes().splitlines()]
    replayed_references = [
        {
            **row["gym"]["reference"],
            "input_usable": row["input_usable"],
            "target_admitted": row["target_admitted"],
        }
        for row in rows
    ]
    if replayed_references != reference_rows or len(rows) != summary["corpus_programs"]:
        raise ValueError("the replay does not match the complete reference replay")
    if replay != _FROZEN / "replay" and any(
        data != (_FROZEN / "replay" / name).read_bytes()
        for name, data in (("rows.jsonl", rows_bytes), ("summary.json", summary_bytes))
    ):
        raise ValueError("the replay does not match the canonical files")
    return summary, rows, hashlib.sha256(summary_bytes).hexdigest()


def _metrics(summary: _ReportData, rows: list[_ReportData]) -> str:
    iou, chamfer, rewards = (summary[key] for key in ("iou", "mesh_chamfer", "gym_rewards"))
    stages = summary["stage_counts"]
    mesh_zeros = sum(row["mesh"]["iou"]["payload"] == 0 for row in rows)
    gym_zeros = sum(
        score["status"] == "ok" and score["iou"] == 0
        for row in rows
        if (score := row["gym"]["score"]) is not None
    )
    iou_table = _table(
        ["Grader", "IoUs", "Zero IoUs", "Failed", "Unavailable", "Zero-filled mean"],
        [
            [
                "Mesh",
                iou["mesh_successes"],
                mesh_zeros,
                stages["mesh_iou"].get("failed", 0),
                stages["mesh_iou"]["unavailable"],
                f"{iou['mesh_zero_filled_mean']:.9f}",
            ],
            [
                "Gym",
                iou["gym_successes"],
                gym_zeros,
                rewards["recorded"] - iou["gym_successes"],
                rewards["missing"],
                f"{iou['gym_zero_filled_mean']:.9f}",
            ],
        ],
    )
    distributions = [
        ("Gym IoU minus mesh IoU", iou["common_successes"], iou["gym_minus_mesh"]),
        ("Absolute IoU gap", iou["common_successes"], iou["absolute_gap"]),
        ("Mesh Chamfer (scaled)", chamfer["successes"], chamfer["distribution"]),
        ("Gym reward", rewards["recorded"], rewards["distribution"]),
    ]
    distribution_table = _table(
        ["Measure", "Values", "Min", "Median", "Mean", "Max"],
        [
            [label, count, *(f"{values[key]:.9g}" for key in ("min", "median", "mean", "max"))]
            for label, count, values in distributions
        ],
    )
    rejected_with_mesh_iou = sum(
        not row["target_admitted"] and row["mesh"]["iou"]["status"] == "ok" for row in rows
    )
    exact = summary["gym_iou_routes"]["exact"]
    sampled = summary["gym_iou_routes"]["sampled"]
    return f"""## Grading results

The IoU means use all {iou["denominator"]} stems, filling failed and
unavailable IoUs with zero for this aggregate.

{iou_table}

Both graders recorded IoU on {iou["common_successes"]} stems. Mesh alone
recorded IoU on {iou["mesh_only_successes"]}, Gym alone on {iou["gym_only_successes"]},
and neither recorded IoU on {iou["neither_successes"]}. Mesh IoU succeeded
on {rejected_with_mesh_iou}/{summary["target_failures"]} stems whose STEP
target failed Gym admission.

The IoU gap distributions use only the common successes. Mesh Chamfer
uses its {chamfer["successes"]} distances in scaled squared metric units,
with {chamfer["missing"]} missing and {chamfer["failed"]} failed out of
{chamfer["denominator"]}. Gym rewards are recorded on
{rewards["recorded"]}/{rewards["denominator"]} stems, with
{rewards["missing"]} unavailable. The reward distribution includes failed
scores that returned a reward. Gym recorded {exact} exact and {sampled}
sampled IoUs.

{distribution_table}"""


def _stages(summary: _ReportData) -> str:
    validity = _table(
        ["Program worker", "Attempts", "Valid", "Invalid", "Invalid rate"],
        [
            [
                label,
                values["attempts"],
                values["attempts"] - values["invalid"],
                values["invalid"],
                f"{values['invalid_rate']:.2%}",
            ]
            for stage, label in (("oracle_program", "Oracle"), ("gym_program", "Gym"))
            for values in (summary["program_validity"][stage],)
        ],
    )
    counts = _table(
        ["Stage", "Outcomes and counts"],
        [
            [
                stage.replace("_", " "),
                ", ".join(f"`{key}` {value}" for key, value in states.items()),
            ]
            for stage, states in summary["stage_counts"].items()
        ],
    )
    overlaps = _table(
        ["Failing stages", "Stems"],
        [
            [
                ", ".join(stage.replace("_", " ") for stage in item["stages"]) or "None",
                item["records"],
            ]
            for item in summary["failure_overlaps"]
        ],
    )
    return f"""## Stage accounting

Each program invalidity rate uses the program worker's attempts as
its denominator. The oracle checks nonempty solid geometry with Open
CASCADE. Gym uses its checked execution result. Mesh capture can preserve
complete triangles even when the oracle's B-Rep validity check fails.
The {summary["stage_counts"]["capture"]["truncated"]} truncated responses
contain raw output and supply no program to either worker.

{validity}

Each stage below counts all {summary["records"]} stems. An unavailable
outcome means a prerequisite was missing. Target read and dispute
outcomes give detail about target admission.

{counts}

Each stem contributes to one row of this table. It counts concurrent
failures across stages, including capture and target admission together.

{overlaps}"""


def _exceptions(summary: _ReportData, rows: list[_ReportData]) -> str:
    disputed, failed_scores, paired = [], [], []
    for row in rows:
        gym, mesh = row["gym"], row["mesh"]["iou"]
        stem = gym["input"]["stem"]
        if stem in summary["disputed_failed_stems"]:
            disputed.append([stem, gym["reference"]["target"]["message"], mesh["status"]])
        score = gym["score"]
        if score is None:
            continue
        if score["status"] != "ok":
            failed_scores.append([stem, f"`{score['message']}`", score["reward"]])
        elif mesh["status"] == "ok":
            gap = score["iou"] - mesh["payload"]
            paired.append((abs(gap), stem, score["iou_route"], mesh["payload"], score["iou"], gap))
    sampled = sorted((pair for pair in paired if pair[2] == "sampled"), reverse=True)
    largest_exact = max(pair for pair in paired if pair[2] == "exact")
    gap_table = _table(
        ["Stem", "Gym route", "Mesh IoU", "Gym IoU", "Gym minus mesh"],
        [
            [stem, route, f"{mesh:.9f}", f"{gym:.9f}", f"{gap:+.9f}"]
            for _, stem, route, mesh, gym, gap in (*sampled, largest_exact)
        ],
    )
    dispute_table = _table(["Stem", "STEP admission diagnostic", "Mesh IoU status"], disputed)
    failure_table = _table(["Stem", "Gym scoring diagnostic", "Reward"], failed_scores)
    return f"""## Exceptions and paired gaps

All {summary["disputed_admitted_targets"]} admitted disputed targets
passed their independent measure checks. The remaining disputed targets
failed STEP admission. The reference report documents all
{summary["target_failures"]} admission failures, and the canonical rows
retain every stem and its outcome.
[Reference report](cadrecode-validation-references.md#target-failures-and-disputed-stems) ·
[Canonical rows](../../tests/fixtures/cadrecode-model/replay/rows.jsonl)

{dispute_table}

These Gym scoring attempts retained the native crossing-segment
diagnostic and the failure reward. Each has a successful mesh IoU.

{failure_table}

The oracle also recorded typed allocation errors on stems 268, 579 and
831. An independent mesh capture reproduced the same outcomes. Gym
reported sketch construction failures on all three.
[Local replay evidence](../../tests/fixtures/cadrecode-model/README.md#local-replay-pins)

All sampled-route pairs and the largest exact-route gap by absolute
difference are shown below.

{gap_table}"""


def _evidence(summary: _ReportData, summary_sha: str) -> str:
    hashes = _table(
        ["Evidence", "SHA-256"],
        [
            [label, f"`{summary[key]}`"]
            for label, key in (
                ("Reference manifest", "reference_manifest_sha256"),
                ("Prediction manifest", "prediction_manifest_sha256"),
                ("Prediction mesh manifest", "mesh_manifest_sha256"),
                ("`rows.jsonl`", "rows_sha256"),
            )
        ]
        + [["`summary.json`", f"`{summary_sha}`"], ["Replay digest", f"`{summary['digest']}`"]],
    )
    return f"""## Offline replay evidence

Two local x86-64 replays and both native CI full replays reproduced
the canonical files byte for byte. All four native jobs recorded zero
timeouts. CI uses Ubuntu 24.04, one worker and deadlines of 10 s for
target admission, 5 s for execution and alignment, and 30 s for Gym
scoring. At commit `df4b873ba2491b99e22c074485b3f60df4d014a6`, both timing
jobs matched the 16 profiled rows, including stem 262, before either
full replay started. Both full jobs then matched all {summary["records"]}
rows and the summary. The reference replay and standard CI passed at
the same commit.
[Model CI](https://github.com/arris-labs/arris-gym/actions/runs/49395952494) ·
[Reference CI](https://github.com/arris-labs/arris-gym/actions/runs/49395952768) ·
[Standard CI](https://github.com/arris-labs/arris-gym/actions/runs/49395952493) ·
[Timing and calibration](../adr/0055-calibrate-the-cad-recode-model-replay-deadlines.md)

The first timing probe found differences in the last bits of mesh IoU
on aarch64 for 26 and 750. The full jobs waited for that check. The
current recipe reduces Manifold's oriented Boolean triangles to exact
signed volumes before rounding the IoU once. The capture payloads and
Chamfer draws retain their original pins.
[First CI probe](https://github.com/arris-labs/arris-gym/actions/runs/49387680733) ·
[Volume reduction](../adr/0054-reduce-cad-recode-mesh-volumes-exactly.md)

{hashes}

Replay uses arris {summary["versions"]["arris"]}, NumPy {summary["versions"]["numpy"]}
and Manifold {summary["mesh_recipe"]["manifold_version"]} with recipe
`{summary["mesh_recipe"]["id"]}`. Machine details, elapsed times and
Gym's own version are in CI diagnostics outside the digest.
[Canonical replay files](../../tests/fixtures/cadrecode-model/replay/) ·
[Local profile](../../tests/fixtures/cadrecode-model/local-profile.json)"""


_METHOD = f"""## Comparison method

The mesh grade uses the complete reference mesh, including every solid,
even where Gym's STEP admission fails. Both sides share the reference
frame. The reference uses `((p - c) * s) / 2 + 0.5` for world point
`p`, reference midpoint `c` and cloud scale `s`. Generated point `g`
uses `g / 100 + 0.5`. Gym maps the generated body into world mm via
`g / 50 / s + c` and validates it before scoring.

Chamfer uses 8,192 independently seeded area-weighted samples per mesh,
the sum of directed mean squared nearest-neighbor distances and a
1,000 multiplier. The fixed draws, frozen tessellation and omission of
an STL round trip change the numerical experiment from the demo. Mesh
IoU measures overlap of complete tessellated solid unions with Manifold
3.1.1 and approximates B-Rep overlap. Its recipe rejects invalid
Boolean inputs and preserves every piece. Gym uses arris to grade
checked bodies in world mm and records its exact or sampled route.
The original paper selects among candidates from multiple cloud samples
and reports benchmark test scores. This comparison uses one frozen
cloud and one attempt per validation stem. The original paper's exact
validity predicate and failure reductions remain unverified.
[Paper sections 4.3 and 5.1](https://arxiv.org/html/2412.14042v1#S4.SS3) ·
[Pinned demo]({_DEMO_URL}) ·
[Metric decisions](../adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md) ·
[Source pins and attribution](../../PROVENANCE.md#benchmark-inputs-and-scorers)"""

_REPRODUCE = r"""## Reproduce

From the repository root, sync the locked Gym environment. Replay
uses the committed predictions and meshes and needs neither inference
nor CadQuery/Open CASCADE. Generate the report from the replay
outputs and compare it with the committed Markdown.

```sh
uv sync --locked
fixtures=tests/fixtures
frozen="$fixtures/cadrecode-model"
out=.scratch/cadrecode-model-report
uv run --locked --offline python tools/cadrecode_model.py replay \
  --bundle "$fixtures/cadrecode-references" --c2 "$fixtures/c2/cadrecode" \
  --frozen "$frozen" --out "$out" --workers 1 \
  --target-timeout 10 --program-timeout 5 --alignment-timeout 5 --score-timeout 30
cmp "$out/rows.jsonl" "$frozen/replay/rows.jsonl"
cmp "$out/summary.json" "$frozen/replay/summary.json"
uv run --locked --offline python tools/cadrecode_model_report.py \
  --replay "$out" --out "$out/report.md"
cmp "$out/report.md" docs/reports/cadrecode-validation-model-rescoring.md
```

Omit `--replay` to generate the report directly from the committed
canonical files. The fixture README documents model capture and mesh
capture, including the separate environments, source hashes and
offline capture verification.
[Capture and verification commands](../../tests/fixtures/cadrecode-model/README.md)"""


def _render(replay: Path) -> str:
    summary, rows, summary_sha = _read_replay(replay)
    iou = summary["iou"]
    intro = f"""# CAD-Recode validation model rescoring

<!-- Generated by tools/cadrecode_model_report.py. -->

The CAD-Recode mesh grade recorded IoU on {iou["mesh_successes"]}/{summary["records"]}
validation stems. Gym recorded IoU on {iou["gym_successes"]}/{summary["records"]},
all among the mesh successes. The replay has {summary["usable_inputs"]}
usable inputs, {summary["admitted_targets"]} admitted STEP targets and
{summary["target_failures"]} target failures.

The frozen capture contains one attempt per stem from the original
checkpoint and one shared program wherever extraction succeeded.
The predictions and references derive from CAD-Recode by Danila
Rukhovich, Elona Dupont, Dimitrios Mallis, Kseniya Cherenkova, Anis Kacem
and Djamila Aouada. The validation data use revision
`{summary["revision"]}`. The derived artefacts retain CC-BY-NC-4.0.
[Pinned checkpoint]({_CHECKPOINT_URL}) ·
[Pinned validation data]({_DATA_URL}/{summary["revision"]}/val) ·
[Licence](https://creativecommons.org/licenses/by-nc/4.0/)"""
    return (
        "\n\n".join(
            (
                intro,
                _metrics(summary, rows),
                _stages(summary),
                _exceptions(summary, rows),
                _METHOD,
                _evidence(summary, summary_sha),
                _REPRODUCE,
            )
        )
        + "\n"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Write the report after checking the replay and its frozen manifest identities."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", type=Path, default=_FROZEN / "replay")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = _render(args.replay)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"{exc}\n")
    args.out.write_bytes(report.encode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
