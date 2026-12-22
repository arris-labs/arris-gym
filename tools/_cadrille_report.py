"""Render the Cadrille validation report from the pinned replay."""

from __future__ import annotations

import json
import textwrap
from pathlib import Path

from cadrecode_model_report import _ReportData, _table
from cadrecode_references import _sha, _write_atomic

_FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
_FROZEN = _FIXTURES / "cadrille"
PINNED_REPLAY = _FROZEN / "replay"
# Canonical summary bytes for the active wheel.
_CADRILLE_SUMMARY_SHA = "b446f858004569f234f7b0daafe3e3f4c494582046a6ff8eb7b80fdcdaa27e72"
_ORIGINAL_SUMMARY_SHA = "4e4fb611fe50e8558bd283fce02b8698c550f90f308a7743b0e67a008634050c"
_STAGE_NAMES = (
    "input",
    "capture",
    "reference_mesh",
    "oracle_program",
    "prediction_mesh",
    "mesh_iou",
    "mesh_chamfer",
    "target_read",
    "dispute",
    "target_admission",
    "gym_program",
    "gym_alignment",
    "gym_score",
)


def _read_summary(replay: Path, expected_sha: str) -> _ReportData:
    path = replay / "summary.json"
    payload = path.read_bytes()
    if _sha(payload) != expected_sha:
        raise ValueError(f"{path} does not match the pinned summary SHA-256")
    summary: _ReportData = json.loads(payload)
    if _sha((replay / "rows.jsonl").read_bytes()) != summary["rows_sha256"]:
        raise ValueError(f"{replay / 'rows.jsonl'} does not match the replay summary")
    return summary


def _results(checkpoints: dict[str, _ReportData]) -> str:
    values: list[list[object]] = []
    gaps: list[list[object]] = []
    stages: list[list[object]] = []
    for label, arm in checkpoints.items():
        iou, chamfer, rewards, routes = (
            arm[key] for key in ("iou", "mesh_chamfer", "gym_rewards", "gym_iou_routes")
        )
        oracle = arm["program_validity"]["oracle_program"]
        gym = arm["program_validity"]["gym_program"]
        values.append(
            [
                label,
                f"{oracle['invalid']}/{oracle['attempts']} ({oracle['invalid_rate']:.2%})",
                f"{gym['invalid']}/{gym['attempts']} ({gym['invalid_rate']:.2%})",
                iou["mesh_successes"],
                iou["gym_successes"],
                iou["common_successes"],
                iou["mesh_only_successes"],
                iou["gym_only_successes"],
                iou["neither_successes"],
                f"{iou['mesh_zero_filled_mean']:.9f}",
                f"{iou['gym_zero_filled_mean']:.9f}",
            ]
        )
        for metric, count, distribution in (
            ("Gym IoU minus mesh IoU", iou["common_successes"], iou["gym_minus_mesh"]),
            ("Absolute IoU gap", iou["common_successes"], iou["absolute_gap"]),
            ("Mesh Chamfer", chamfer["successes"], chamfer["distribution"]),
            ("Gym reward", rewards["recorded"], rewards["distribution"]),
        ):
            gaps.append(
                [
                    label,
                    metric,
                    count,
                    *(f"{distribution[key]:.9g}" for key in ("min", "median", "mean", "max")),
                ]
            )
        stages.append(
            [
                label,
                arm["admitted_targets"],
                arm["target_failures"],
                arm["disputed_admitted_targets"],
                chamfer["successes"],
                chamfer["failed"],
                chamfer["missing"],
                routes["exact"],
                routes["sampled"],
                rewards["recorded"],
                rewards["missing"],
                sum(arm["timeouts"].values()),
            ]
        )
    iou_table = _table(
        [
            "Checkpoint",
            "Oracle invalid / attempted",
            "Gym invalid / attempted",
            "Mesh IoUs",
            "Gym IoUs",
            "Joint IoUs",
            "Mesh only",
            "Gym only",
            "Neither",
            "Mesh zero-filled mean",
            "Gym zero-filled mean",
        ],
        values,
    )
    distribution_table = _table(
        ["Checkpoint", "Measure", "Values", "Min", "Median", "Mean", "Max"], gaps
    )
    stages_table = _table(
        [
            "Checkpoint",
            "Admitted targets",
            "Failed admissions",
            "Disputed admissions",
            "Chamfer values",
            "Chamfer failed",
            "Chamfer missing",
            "Exact Gym IoUs",
            "Sampled Gym IoUs",
            "Rewards recorded",
            "Rewards missing",
            "Timeouts",
        ],
        stages,
    )
    return f"""## Grading results

Program invalidity uses the number of attempted programs for each worker.
Failed capture reduces that denominator. IoU counts and zero-filled means
cover all {checkpoints["SFT"]["records"]} stems per checkpoint. A recorded zero
counts as a success. The means fill failed and unavailable IoUs with zero.

{iou_table}

The signed and absolute IoU gaps use joint successes. Chamfer uses the
observed distances in scaled squared metric units. Reward statistics
use all recorded rewards, including rewards returned by failed scores.

{distribution_table}

{stages_table}"""


def _stages(checkpoints: dict[str, _ReportData]) -> str:
    outcomes = _table(
        ["Stage", "SFT", "RL"],
        [
            [
                f"`{stage}`",
                *(
                    ", ".join(
                        f"`{status}` {count}"
                        for status, count in arm["stage_counts"][stage].items()
                    )
                    for arm in checkpoints.values()
                ),
            ]
            for stage in _STAGE_NAMES
        ],
    )
    return f"""## Stage outcomes

Each stage accounts for every stem. Losses can overlap across stages.
Mesh grades use the complete reference meshes even when STEP admission
fails. Gym runs captured programs for those targets as well. A failed
admission prevents a Gym IoU.

{outcomes}

The original kernel diagnostics are preserved in the frozen rows. The
fixture notes link the reductions for the known refusal, scoring and
checker failures.
[Fixture evidence](../../tests/fixtures/cadrille/README.md#offline-replay)"""


def _paired(summary: _ReportData, original: _ReportData) -> str:
    paired = summary["paired_iou"]
    total = paired["denominator"]
    baseline = original["iou"]["common_successes"]
    retained = paired["retained"]
    gained = paired["gained"]
    lost = paired["lost"]
    sft = retained + lost
    rl = retained + gained
    gained_stems = textwrap.fill(", ".join(paired["gained_stems"]))
    lost_stems = textwrap.fill(", ".join(paired["lost_stems"]))
    return f"""## Joint IoU transitions

The original CAD-Recode checkpoint recorded both IoUs on
{baseline}/{original["records"]} stems. Cadrille SFT recorded both on
{sft}/{total}, a difference of {sft - baseline} stems, and RL on
{rl}/{total}, a difference of {rl - baseline} stems. These are counts
from different checkpoints and cloud recipes.
[Original comparison](cadrecode-validation-model-rescoring.md)

Across the same Cadrille input pairs, {retained} stems retained both IoUs,
{gained} gained both, {lost} lost joint success and {paired["neither"]} had
no joint success in either checkpoint. The net increase was {gained - lost}.

**Gained ({gained})**

{gained_stems}

**Lost ({lost})**

{lost_stems}"""


def _evidence(summary: _ReportData, original: _ReportData) -> str:
    manifest_keys = ("reference", "cloud", "prediction", "mesh")
    hashes = _table(
        ["Evidence", "SHA-256"],
        [
            *(
                [f"{name.title()} manifest", f"`{summary[f'{name}_manifest_sha256']}`"]
                for name in manifest_keys
            ),
            ["Canonical `rows.jsonl`", f"`{summary['rows_sha256']}`"],
            ["Canonical `summary.json`", f"`{_CADRILLE_SUMMARY_SHA}`"],
            ["Replay digest", f"`{summary['digest']}`"],
            ["Original model replay digest", f"`{original['digest']}`"],
        ],
    )
    return f"""## Offline replay evidence

The canonical table counts all {summary["records"]:,} rows. On arris 0.14.0
both Ubuntu 24.04 architectures reproduced the canonical files after
matching the 76 timing rows with at least 2 s of headroom per bounded
stage. The arris 0.15.0 report records the wheel-specific evidence.
Replay uses one worker,
arris {summary["versions"]["arris"]}, NumPy {summary["versions"]["numpy"]} and
Manifold {summary["mesh_recipe"]["manifold_version"]} built from the pinned
source with floating-point contraction disabled. Deadlines are 10 s for
target admission, 10 s for program execution, 5 s for alignment and 30 s
for scoring. Timings stay outside the canonical files.
[Pin replay report](arris-0.15.0.md) ·
[Cadrille control CI](https://github.com/arris-labs/arris-gym/actions/runs/50216913440) ·
[Deadline and build calibration](../adr/0059-calibrate-the-cadrille-replay-deadlines.md) ·
[Original model CI](https://github.com/arris-labs/arris-gym/actions/runs/50216913365) ·
[Original reference CI](https://github.com/arris-labs/arris-gym/actions/runs/50216913362)

{hashes}

[Canonical replay files](../../tests/fixtures/cadrille/replay/)"""


_REPRODUCE = r"""## Reproduce

From the repository root, prepare the separate source-build environment
with a C++ compiler, CMake and Ninja. Replay uses the frozen predictions
and oracle meshes and runs the Gym stages offline. Capture commands,
checkpoint assets and CUDA details are documented with the fixtures.
[Fixture instructions](../../tests/fixtures/cadrille/README.md)

```sh
export UV_PROJECT_ENVIRONMENT=.scratch/cadrille-replay-venv
tools/setup_cadrille_replay.sh
fixtures=tests/fixtures
frozen="$fixtures/cadrille"
out=.scratch/cadrille-replay
uv run --offline --no-sync python tools/cadrille.py replay \
  --bundle "$fixtures/cadrecode-references" --c2 "$fixtures/c2/cadrecode" \
  --frozen "$frozen" --workers 1 --out "$out"
cmp "$out/rows.jsonl" "$frozen/replay/rows.jsonl"
cmp "$out/summary.json" "$frozen/replay/summary.json"
uv run --offline --no-sync python tools/cadrille.py report \
  --replay "$out" --out "$out/report.md"
cmp "$out/report.md" docs/reports/cadrille-validation-rescoring.md
```

Omit `--replay` to generate the report directly from the committed pins."""


def _intro(summary: _ReportData) -> str:
    sources = summary["checkpoint_sources"]
    sft, rl = (sources[name] for name in ("cadrille", "cadrille-rl"))
    data_url = f"https://huggingface.co/datasets/{summary['source']}/tree/{summary['revision']}/val"
    upstream = "https://github.com/col14m/cadrille/blob/07f396735f8a225f3a0ecae27caab0791f5244c0"
    return f"""# Cadrille validation rescoring

<!-- Generated by tools/cadrille.py report. -->

Cadrille SFT and RL each received the same frozen cloud for each of the
{summary["corpus_programs"]} original CAD-Recode validation stems, with one
attempt per checkpoint and stem. The predictions and references derive
from Cadrille by Maksim Kolodiazhnyi et al. and CAD-Recode by Danila
Rukhovich, Elona Dupont, Dimitrios Mallis, Kseniya Cherenkova, Anis Kacem
and Djamila Aouada. The derived artefacts retain {summary["licence"]}.
[SFT checkpoint](https://huggingface.co/{sft["repository"]}/tree/{sft["revision"]}) ·
[RL checkpoint](https://huggingface.co/{rl["repository"]}/tree/{rl["revision"]}) ·
[CAD-Recode v1 validation data]({data_url}) ·
[Licence]({summary["licence_url"]})

Cadrille's data instructions point to CAD-Recode v1.5, and its training
script uses validation for evaluation. This replay uses the original v1
validation stems. Matching stems alone leave geometric overlap across
versions and overlap with checkpoint selection unverified. These results
describe this validation replay only.
[Upstream data instructions]({upstream}/data/README.md) ·
[Upstream training script]({upstream}/train.py)

For each stem, the cloud recipe draws 8,192 area-weighted candidates
from the complete reference mesh and selects 256 XYZ points by farthest
distance. With reference midpoint `c` and scale `s`, world point `p`
maps to the cloud frame `q = (p - c) * s`. Both graders use the shared
reference frame. For generated point `g`, Gym uses `g / 100 / s + c`
in world mm and the mesh grader uses `g / 200 + 0.5` against
`q / 2 + 0.5`. Mesh IoU grades the complete tessellated unions, and
Gym grades checked B-Rep bodies.
[Cloud and frame](../adr/0058-freeze-cadrille-clouds-and-grade-in-the-reference-frame.md) ·
[Metric decisions](../adr/0053-grade-cad-recode-predictions-in-the-reference-frame.md) ·
[Source pins and attribution](../../PROVENANCE.md#benchmark-inputs-and-scorers)"""


def write_report(replay: Path, out: Path) -> None:
    """Write the comparison only when both replays match the summary pins."""
    summary = _read_summary(replay, _CADRILLE_SUMMARY_SHA)
    original = _read_summary(_FIXTURES / "cadrecode-model" / "replay", _ORIGINAL_SUMMARY_SHA)
    for name, directory in (
        ("reference", _FIXTURES / "cadrecode-references"),
        ("cloud", _FROZEN / "clouds"),
        ("prediction", _FROZEN / "predictions"),
        ("mesh", _FROZEN / "meshes"),
    ):
        path = directory / "manifest.json"
        if _sha(path.read_bytes()) != summary[f"{name}_manifest_sha256"]:
            raise ValueError(f"{path} does not match the replay summary")

    checkpoints = {
        "SFT": summary["checkpoints"]["cadrille"],
        "RL": summary["checkpoints"]["cadrille-rl"],
    }
    report = "\n\n".join(
        (
            _intro(summary),
            _results(checkpoints),
            _paired(summary, original),
            _stages(checkpoints),
            _evidence(summary, original),
            _REPRODUCE,
        )
    )
    _write_atomic(out, (report + "\n").encode())
