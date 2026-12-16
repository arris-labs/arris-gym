"""Prepare the matched Vision2Code inputs and validate the frozen local arms."""

from __future__ import annotations

import json
import shutil
import tarfile
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Literal

from pydantic import JsonValue, TypeAdapter

from benchcad._budget import _EXPANSION_MODELS
from benchcad._bundle import (
    _by_id,
    _Frozen,
    _Grade,
    _load,
    _Manifest,
    _Prediction,
    _Record,
    _sha,
    _Sha256,
    _Task,
)
from benchcad._grading import _stage_api_arms

_FIXTURES = Path(__file__).resolve().parents[2] / "tests/fixtures/benchcad-vision2code"
_PILOT = _FIXTURES / "baseline/bundle.tar.gz"
_MATCHED = _FIXTURES / "matched"
_EXPANSION = _FIXTURES / "expansion"
_Cohort = Literal["matched", "expansion"]
_COHORTS = ("matched", "expansion")
_PER_FAMILY = 10
_EXPANSION_END_RANK = 40
_FAMILIES = ("lobed_knob", "phone_stand", "venturi_tube")
_BONSAI_MODEL = "prism-ml/Ternary-Bonsai-2.5-27B-GGUF"
_BONSAI_DECODING = {
    "max_tokens": 2048,
    "temperature": 0,
    "seed": 42,
    "chat_template_kwargs": {"enable_thinking": False},
}
_GENERATION = TypeAdapter(dict[str, dict[str, JsonValue]])


class _BonsaiModel(_Frozen):
    server_id: str
    weights: str
    weights_sha256: _Sha256
    projector: str
    projector_sha256: _Sha256
    server_sha256: _Sha256


def _member(archive: tarfile.TarFile, name: str) -> bytes:
    try:
        member = archive.getmember(name)
    except KeyError as exc:
        raise ValueError(f"missing {name} from the pilot archive") from exc
    if not member.isfile():
        raise ValueError(f"expected a regular file in the pilot archive at {name}")
    stream = archive.extractfile(member)
    assert stream is not None
    with stream:
        return stream.read()


def _select_matched(pilot: _Manifest, *, cohort: _Cohort = "matched") -> _Manifest:
    by_family: dict[str, list[_Task]] = defaultdict(list)
    for task in _by_id(pilot.tasks, "pilot manifest").values():
        by_family[task.family].append(task)
    start, stop = (_PER_FAMILY, _EXPANSION_END_RANK) if cohort == "expansion" else (0, _PER_FAMILY)
    if sorted(by_family) != list(_FAMILIES) or any(
        len(tasks) < stop for tasks in by_family.values()
    ):
        raise ValueError("the pilot manifest lacks the matched selection's families or counts")
    selected = [
        task
        for tasks in by_family.values()
        for task in sorted(
            tasks, key=lambda row: (_sha(row.record_id.encode("utf-8")), row.record_id)
        )[start:stop]
    ]
    return pilot.model_copy(
        update={"tasks": tuple(sorted(selected, key=lambda row: row.record_id))}
    )


def _selected_rows[T: _Record](data: bytes, model: type[T], ids: set[str]) -> bytes:
    lines: dict[str, bytes] = {}
    for line in data.splitlines():
        record_id = model.model_validate_json(line).record_id
        if record_id not in ids:
            continue
        if record_id in lines:
            raise ValueError(f"duplicate matched pilot row ID {record_id}")
        lines[record_id] = line
    if lines.keys() != ids:
        raise ValueError(f"missing matched pilot row IDs: {sorted(ids - lines.keys())}")
    return b"".join(lines[record_id] + b"\n" for record_id in sorted(ids))


def _check_local_arms(bundle: Path, manifest: _Manifest) -> None:
    _, qwen = _load(bundle / "qwen")
    _, bonsai = _load(bundle / "bonsai")
    generation = _GENERATION.validate_json((bundle / "bonsai/generation.json").read_bytes())
    model = _BonsaiModel.model_validate_json((bundle / "bonsai/model.json").read_bytes())
    if generation.keys() != bonsai.keys():
        raise ValueError("Bonsai generation IDs differ from matched manifest")

    for task in manifest.tasks:
        record_id = task.record_id
        baseline = qwen[record_id].prediction
        local = bonsai[record_id].prediction
        if baseline is None or local is None:
            raise ValueError(f"a local prediction is missing at {record_id}")
        if local.prompt != baseline.prompt:
            raise ValueError(f"Bonsai and Qwen prompts differ at {record_id}")
        if (
            local.model != _BONSAI_MODEL
            or local.model_revision != model.weights_sha256
            or local.licence != "Apache-2.0"
            or local.decoding != _BONSAI_DECODING
            or generation[record_id].get("family") != task.family
        ):
            raise ValueError(f"Bonsai model or generation metadata differs at {record_id}")


def _prepare_matched(
    out: Path,
    *,
    pilot: Path = _PILOT,
    frozen: Path | None = None,
    cohort: _Cohort = "matched",
    include_api_arms: bool = False,
) -> None:
    """Materialize verified inputs and optionally the cohort's frozen API replay bundles."""
    expansion = cohort == "expansion"
    if frozen is None:
        frozen = _EXPANSION if expansion else _MATCHED
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as temporary:
        staging = Path(temporary) / "matched"
        _stage_matched(staging, pilot, frozen, cohort)
        if include_api_arms:
            if expansion:
                _stage_api_arms(staging, staging, frozen, models=_EXPANSION_MODELS)
            else:
                _stage_api_arms(staging, staging, frozen)
        out.mkdir(exist_ok=False)
        staging.replace(out)


def _manifest_bytes(manifest: _Manifest) -> bytes:
    return (json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True) + "\n").encode()


def _stage_pilot_assets(archive: tarfile.TarFile, staging: Path, manifest: _Manifest) -> None:
    (staging / "targets").mkdir(parents=True)
    (staging / "renders").mkdir()
    assets = {
        name: expected
        for task in manifest.tasks
        for name, expected in (
            (f"targets/{task.record_id}.step", task.target_sha256),
            (f"renders/{task.record_id}.png", task.render_sha256),
        )
    }
    for name, expected in sorted(assets.items()):
        data = _member(archive, name)
        if _sha(data) != expected:
            raise ValueError(f"pilot file hash differs at {name}")
        (staging / name).write_bytes(data)


def _stage_matched(
    staging: Path, pilot: Path, frozen: Path, cohort: _Cohort, *, controls: bool = True
) -> None:
    manifest_path = frozen / "manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = _Manifest.model_validate_json(manifest_bytes)
    with tarfile.open(pilot, "r:gz") as archive:
        pilot_manifest = _Manifest.model_validate_json(_member(archive, "manifest.json"))
        selected = _select_matched(pilot_manifest, cohort=cohort)
        if manifest != selected:
            raise ValueError(f"the {cohort} manifest differs from the pilot selection")
        if cohort == "expansion":
            baseline = _Manifest.model_validate_json((_MATCHED / "manifest.json").read_bytes())
            baseline_ids = _by_id(baseline.tasks, "matched manifest")
            if baseline_ids.keys() & _by_id(selected.tasks, "expansion manifest").keys():
                raise ValueError("the expansion overlaps the committed matched selection")
            if manifest_bytes != _manifest_bytes(selected):
                raise ValueError("the expansion manifest differs from its canonical bytes")

        _stage_pilot_assets(archive, staging, manifest)
        shutil.copyfile(manifest_path, staging / "manifest.json")

        if cohort == "expansion" or not controls:
            return

        qwen = staging / "qwen"
        qwen.mkdir()
        ids = {task.record_id for task in manifest.tasks}
        for name, row_model in (("predictions.jsonl", _Prediction), ("upstream.jsonl", _Grade)):
            (qwen / name).write_bytes(_selected_rows(_member(archive, name), row_model, ids))

    bonsai = staging / "bonsai"
    bonsai.mkdir()
    for name in (
        "model.json",
        "generation.json",
        "predictions.jsonl",
        "responses.tar.gz",
        "upstream.jsonl",
    ):
        shutil.copyfile(frozen / "bonsai" / name, bonsai / name)
    for arm in (qwen, bonsai):
        shutil.copyfile(manifest_path, arm / "manifest.json")
        shutil.copytree(staging / "targets", arm / "targets")
    _check_local_arms(staging, manifest)
