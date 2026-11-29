"""Capture predictions without running or grading model-written programs."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Literal

from benchcad._bundle import _by_id, _Manifest, _Prediction, _sha, _Task, _text_sha
from benchcad._qwen import _DECODING, _LICENCE, _MODEL, _REVISION


def _prompt_text(system: str, user: str) -> str:
    return json.dumps({"system": system, "user": user}, ensure_ascii=False, sort_keys=True)


def _validated_generation_assets(
    bundle: Path, tasks: dict[str, _Task], *, prompt_record_id: str | None = None
) -> tuple[dict[str, bytes], bytes]:
    prompt_target = b""
    renders = {}
    for record_id, task in tasks.items():
        render = (bundle / "renders" / f"{record_id}.png").read_bytes()
        if _sha(render) != task.render_sha256:
            raise ValueError(f"render file hash differs at {record_id}")
        renders[record_id] = render
        target = (bundle / "targets" / f"{record_id}.step").read_bytes()
        if _sha(target) != task.target_sha256:
            raise ValueError(f"target file hash differs at {record_id}")
        if record_id == prompt_record_id:
            prompt_target = target
    return renders, prompt_target


def _prediction(
    task: _Task, prompt: str, raw: str | None, extract: Callable[[str], bytes]
) -> _Prediction:
    program = None
    failure: Literal["generation_failed", "extraction_failed"] | None = None
    if raw is None:
        failure = "generation_failed"
    else:
        try:
            program = extract(raw).decode("utf-8")
        except (OSError, RuntimeError, UnicodeError):
            failure = "extraction_failed"
    return _Prediction(
        record_id=task.record_id,
        model=_MODEL,
        model_revision=_REVISION,
        licence=_LICENCE,
        prompt=prompt,
        prompt_sha256=_sha(prompt.encode("utf-8")),
        render_sha256=task.render_sha256,
        decoding=dict(_DECODING),
        raw_response=raw,
        raw_response_sha256=_text_sha(raw),
        program=program,
        program_sha256=_text_sha(program),
        failure=failure,
    )


def _capture_predictions(
    bundle: Path,
    out: Path,
    *,
    prompt: Callable[[bytes, bytes], tuple[str, str]],
    generate: Callable[[str, str, bytes], str | None],
    extract: Callable[[str], bytes],
    record_ids: Sequence[str] | None = None,
) -> None:
    """Capture each attempted ID, including the failure before a worker error propagates."""
    manifest = _Manifest.model_validate_json((bundle / "manifest.json").read_bytes())
    tasks = _by_id(manifest.tasks, "manifest")
    selected = sorted(tasks) if record_ids is None else sorted(record_ids)
    if not selected or len(set(selected)) != len(selected):
        raise ValueError("generation requires a nonempty selection of unique IDs")
    if foreign := sorted(set(selected) - tasks.keys()):
        raise ValueError(f"foreign prediction IDs: {', '.join(foreign)}")

    first = selected[0]
    renders, first_target = _validated_generation_assets(bundle, tasks, prompt_record_id=first)
    # The pinned builder's texts are fixed across records. Generation sees
    # exactly these texts and the corresponding opaque PNG bytes.
    system, user = prompt(first_target, renders[first])
    prompt_text = _prompt_text(system, user)

    with out.open("x", encoding="utf-8", newline="\n") as predictions:
        for record_id in selected:
            generation_error: OSError | RuntimeError | ValueError | None = None
            try:
                raw = generate(system, user, renders[record_id])
            except (OSError, RuntimeError, ValueError) as exc:
                raw = None
                generation_error = exc
            row = _prediction(tasks[record_id], prompt_text, raw, extract)
            predictions.write(row.model_dump_json() + "\n")
            predictions.flush()
            if generation_error is not None:
                raise generation_error
