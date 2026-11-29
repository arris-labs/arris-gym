"""Freeze the Qwen prompt comparison's inputs from the Vision2Code pilot."""

from __future__ import annotations

import tarfile
import tempfile
from pathlib import Path
from typing import Literal, get_args

from pydantic import TypeAdapter

from benchcad._bundle import _Manifest, _sha
from benchcad._matched import (
    _FIXTURES,
    _MATCHED,
    _PILOT,
    _manifest_bytes,
    _member,
    _select_matched,
    _stage_pilot_assets,
)

_QwenCohort = Literal["probe", "confirmation"]
_QwenArm = Literal["default", "compact"]
_QWEN_COHORTS = get_args(_QwenCohort)
_QWEN_ARMS = get_args(_QwenArm)
_QWEN_PROMPTS = _FIXTURES / "qwen-prompt"

# These hashes pin the complete task rows, including sources and asset hashes.
_PILOT_MANIFEST_SHA256 = "4491d1e0f6f1d340ce2b04474dcc0fac05bfe97f76af3287ccfcb3fc377cc994"
_MANIFEST_SHA256: dict[_QwenCohort, str] = {
    "probe": "036ecb199b2c4843920e949eff3f142ae3132dd00af94484917ee3a1e3efbd10",
    "confirmation": "26c6dbe4f2185230d361691847b38cb79817c7dd10d7111703bf354d2320f05f",
}
_PROMPT_SHA256: dict[_QwenArm, str] = {
    "default": "eb94505e1d3e73fa17a54abc4f84e7d3765e9b31dd194633d9cc2823c90391f0",
    "compact": "36d5882cb649734b8aa201755a97d90a775951b43055771387240ed53c6e2215",
}
_PROMPT_TEXTS = TypeAdapter(dict[str, str])


def _qwen_manifest(data: bytes) -> tuple[_QwenCohort, _Manifest]:
    """Validate the exact canonical manifest and identify its cohort."""
    digest = _sha(data)
    for cohort, expected in _MANIFEST_SHA256.items():
        if digest == expected:
            return cohort, _Manifest.model_validate_json(data)
    raise ValueError(
        "the Qwen manifest differs from the canonical probe and confirmation manifests"
    )


def _qwen_prompt(arm: _QwenArm) -> tuple[str, str]:
    """Read the pinned system and user texts for one Qwen prompt arm."""
    data = (_QWEN_PROMPTS / f"{arm}.json").read_bytes()
    if _sha(data) != _PROMPT_SHA256[arm]:
        raise ValueError(f"the {arm} Qwen prompt differs from its frozen bytes")
    texts = _PROMPT_TEXTS.validate_json(data)
    return texts["system"], texts["user"]


def _prepare_qwen(out: Path, *, cohort: _QwenCohort) -> None:
    """Materialize the frozen probe or its exact pilot complement offline."""
    out.parent.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(dir=out.parent) as temporary,
        tarfile.open(_PILOT, "r:gz") as archive,
    ):
        pilot_data = _member(archive, "manifest.json")
        if _sha(pilot_data) != _PILOT_MANIFEST_SHA256:
            raise ValueError("the pilot manifest differs from its frozen bytes")
        pilot = _Manifest.model_validate_json(pilot_data)
        probe_data = (_MATCHED / "manifest.json").read_bytes()
        if probe_data != _manifest_bytes(_select_matched(pilot)):
            raise ValueError("the matched manifest differs from the canonical pilot selection")
        _, probe = _qwen_manifest(probe_data)
        probe_ids = {task.record_id for task in probe.tasks}
        confirmation = pilot.model_copy(
            update={
                "tasks": tuple(
                    task
                    for task in sorted(pilot.tasks, key=lambda task: task.record_id)
                    if task.record_id not in probe_ids
                )
            }
        )
        confirmation_data = _manifest_bytes(confirmation)
        _qwen_manifest(confirmation_data)
        manifest, data = (
            (probe, probe_data) if cohort == "probe" else (confirmation, confirmation_data)
        )
        staging = Path(temporary) / "bundle"
        _stage_pilot_assets(archive, staging, manifest)
        (staging / "manifest.json").write_bytes(data)
        out.mkdir(exist_ok=False)
        staging.replace(out)
