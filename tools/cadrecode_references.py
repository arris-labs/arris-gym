#!/usr/bin/env python3
"""Capture and replay CAD-Recode's pinned validation references.

For a probe from the repository root, sync the oracle and run
`uv run --locked --extra corpus python tools/cadrecode_references.py capture
--c2 tests/fixtures/c2/cadrecode --out .scratch/cadrecode-probe --stem 0`.
Use `--program-dir` to read a local copy of the pinned validation directory.
For offline replay, pass the full capture as `replay --bundle DIR --c2 C2
--out DIR`. Repeat `--stem` to time selected targets from that bundle.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import platform
import sys
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

import oracle_run
from _cadrecode_capture import (
    PairedCapture,
    ReferenceMesh,
    Sha256,
    Stage,
    StepExport,
    parse_capture,
    reference_spec,
)
from _cadrecode_sampling import CloudRecipe, CloudTransform, cloud_seed, sample_cloud
from arris_gym.census import CorpusProgram, cadrecode
from arris_gym.fidelity import (
    ClosedForm,
    DisagreementClass,
    FidelityOutcome,
    FidelityRow,
    FidelityTable,
    MeasureDeltas,
    OracleReport,
    OracleStatus,
    OracleVersions,
    Verdict,
    measure_deltas,
    program_sha256,
    within_tolerance,
)
from arris_gym.sandbox import Measures, Sandbox, Status, TargetResult, Versions
from arris_gym.sandbox._run import DEFAULT_TIMEOUT, check_timeout, current_versions
from arris_gym.sandbox._target import step_sha256
from arris_gym.sandbox._zygote import Zygote

_CONFIG = ConfigDict(frozen=True, extra="forbid")
_SOURCE = f"{cadrecode.REPO}@{cadrecode.REVISION}/{cadrecode.CONFIG}"
_ATTRIBUTION = (
    "CAD-Recode by Danila Rukhovich, Elona Dupont, Dimitrios Mallis, Kseniya Cherenkova, "
    "Anis Kacem and Djamila Aouada. https://arxiv.org/abs/2412.14042"
)
_LICENCE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
_WORKER_TIMEOUT = oracle_run.DEFAULT_TIMEOUT
_REPLAY_PROGRESS = 25  # completed stems between progress updates
type Stem = Annotated[str, StringConstraints(pattern=r"^[0-9]+$")]


class _ProgramIndex(BaseModel):
    model_config = _CONFIG

    stem: Stem
    config: str
    family: str
    licence: str
    program_sha256: Sha256
    revision: str
    source: str


class _OracleEntry(BaseModel):
    model_config = _CONFIG

    stem: Stem
    family: str
    licence: str
    revision: str
    report: OracleReport


class C2Reference(BaseModel):
    """The validated C2 evidence for one original validation stem."""

    model_config = _CONFIG

    stem: Stem
    oracle: OracleReport
    fidelity: FidelityRow
    verdict: Verdict | None


class Artifact(BaseModel):
    """An attributed payload location relative to its capture manifest, hashed uncompressed."""

    model_config = _CONFIG

    path: str
    sha256: Sha256
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE


class CapturedCloud(BaseModel):
    """A frozen model input, its PCG64 seed and its reversible coordinate transform."""

    model_config = _CONFIG

    artifact: Artifact
    seed: Annotated[int, Field(strict=True, ge=0, lt=1 << 64)]
    transform: CloudTransform


class CaptureRecord(BaseModel):
    """One stem's stage outcomes with C2 identity and captured payload hashes."""

    model_config = _CONFIG

    stem: Stem
    source: str = cadrecode.REPO
    config: str = cadrecode.CONFIG
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    revision: str = cadrecode.REVISION
    program_sha256: Sha256
    status: OracleStatus
    message: str
    versions: OracleVersions | None
    solids: int | None
    c2_step_data_sha256: Sha256
    step_data_sha256: Sha256 | None = None
    export: Stage[Artifact]
    quarantine: Artifact | None = None
    mesh: Stage[Artifact]
    cloud: Stage[CapturedCloud]


class CaptureManifest(BaseModel):
    """The attributed ordered capture records and the size of the validated C2 split."""

    model_config = _CONFIG

    version: Literal[2] = 2
    corpus_programs: int
    source: str = cadrecode.REPO
    config: str = cadrecode.CONFIG
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    licence_url: str = _LICENCE_URL
    revision: str = cadrecode.REVISION
    attribution: str = _ATTRIBUTION
    cloud_recipe: CloudRecipe
    rows: tuple[CaptureRecord, ...]


type _Check = Literal["passed", "failed", "unavailable"]


class _DisputeCheck(BaseModel):
    model_config = _CONFIG

    check: _Check | Literal["not_applicable"]
    message: str = ""
    deltas: MeasureDeltas | None = None


class _TargetRead(BaseModel):
    model_config = _CONFIG

    status: Status
    message: str
    body_sha256: Sha256 | None
    measures: Measures | None
    refusal_kind: str | None
    refusal_entities: tuple[str, ...]
    violations: tuple[str, ...]
    versions: Versions


class _ReferenceCheck(BaseModel):
    model_config = _CONFIG

    capture: CaptureRecord
    expected_solids: int
    fidelity_outcome: FidelityOutcome
    disagreement: DisagreementClass | None
    verdict: Verdict | None
    target: _TargetRead | None
    piece_count: _Check
    dispute: _DisputeCheck

    @property
    def input_usable(self) -> bool:
        return self.capture.cloud.status == "ok"

    @property
    def admitted(self) -> bool:
        return self.piece_count == "passed" and self.dispute.check in {"passed", "not_applicable"}


class _ReplaySummary(BaseModel):
    model_config = _CONFIG

    version: Literal[1] = 1
    source: str = cadrecode.REPO
    config: str = cadrecode.CONFIG
    licence: Literal["CC-BY-NC-4.0"] = cadrecode.LICENCE
    licence_url: str = _LICENCE_URL
    revision: str = cadrecode.REVISION
    attribution: str = _ATTRIBUTION
    cloud_recipe: CloudRecipe
    versions: Versions
    corpus_programs: int
    records: int
    reference_solids: dict[str, int]
    c2_fidelity: dict[str, int]
    oracle: dict[str, int]
    export: dict[str, int]
    mesh: dict[str, int]
    cloud: dict[str, int]
    target: dict[str, int]
    piece_count: dict[str, int]
    dispute: dict[str, int]
    disputed_records: int
    disputed_admitted_targets: int
    admitted_targets: int
    usable_inputs: int
    both: int
    neither: int
    rows_sha256: Sha256


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _index[T](rows: Iterable[T], key: Callable[[T], str], source: str) -> dict[str, T]:
    indexed: dict[str, T] = {}
    for row in rows:
        stem = key(row)
        if stem in indexed:
            raise ValueError(f"{source}: duplicate stem {stem}")
        indexed[stem] = row
    return indexed


def _check_stems(actual: Iterable[str], expected: Iterable[str], source: str) -> None:
    seen, pinned = set(actual), set(expected)
    missing, extra = sorted(pinned - seen), sorted(seen - pinned)
    if missing or extra:
        raise ValueError(
            f"{source}: {len(missing)} missing {missing[:3]}, {len(extra)} extra {extra[:3]}"
        )


def _unique_keys(pairs: list[tuple[str, JsonValue]]) -> dict[str, JsonValue]:
    values: dict[str, JsonValue] = {}
    for key, value in pairs:
        if key in values:
            raise ValueError(f"duplicate JSON key {key}")
        values[key] = value
    return values


def _program_index(payload: bytes) -> Iterable[_ProgramIndex]:
    for line in payload.splitlines():
        row = json.loads(line, object_pairs_hook=_unique_keys)
        stem = row.pop("census")["stem"]
        yield _ProgramIndex.model_validate({**row, "stem": stem})


def read_c2(c2: Path) -> dict[str, C2Reference]:
    """Validate all C2 identities and verdicts before selection, without reading program text."""
    manifest = json.loads((c2 / "manifest.json").read_bytes(), object_pairs_hook=_unique_keys)
    program_bytes = gzip.decompress((c2 / "programs.jsonl.gz").read_bytes())
    if _sha(program_bytes) != manifest["programs_sha256"]:
        raise ValueError("the C2 program index differs from its manifest hash")
    programs = _index(_program_index(program_bytes), lambda row: row.stem, "C2 program index")
    if len(programs) != cadrecode.PROGRAMS:
        raise ValueError(f"C2 program index: expected {cadrecode.PROGRAMS} distinct stems")
    reports = _index(
        (
            _OracleEntry.model_validate(json.loads(line, object_pairs_hook=_unique_keys))
            for line in gzip.decompress((c2 / "oracle.jsonl.gz").read_bytes()).splitlines()
        ),
        lambda row: row.stem,
        "C2 oracle reports",
    )
    table = FidelityTable.model_validate(
        json.loads(
            gzip.decompress((c2 / "fidelity.json.gz").read_bytes()),
            object_pairs_hook=_unique_keys,
        )
    )
    entries = {entry.name: entry for entry in table.entries}
    _check_stems(reports, programs, "C2 oracle reports")
    _check_stems(entries, programs, "C2 fidelity table")
    raw_verdicts = json.loads((c2 / "verdicts.json").read_bytes(), object_pairs_hook=_unique_keys)
    if not isinstance(raw_verdicts, dict):
        raise ValueError("C2 verdicts must be an object keyed by stem")
    _check_stems(
        raw_verdicts, (stem for stem, e in entries.items() if e.row.verdict), "C2 verdicts"
    )
    references = {}
    for stem, program in sorted(programs.items()):
        oracle, entry = reports[stem], entries[stem]
        report, fidelity = oracle.report, entry.row
        if (
            program.source,
            program.config,
            program.revision,
            program.licence,
            program.family,
        ) != (
            cadrecode.REPO,
            cadrecode.CONFIG,
            cadrecode.REVISION,
            cadrecode.LICENCE,
            "validation",
        ) or (
            oracle.revision,
            oracle.licence,
            oracle.family,
            entry.source,
            entry.licence,
        ) != (cadrecode.REVISION, cadrecode.LICENCE, program.family, _SOURCE, cadrecode.LICENCE):
            raise ValueError(f"{stem}: C2 provenance differs from the corpus pin")
        if (
            program.program_sha256 != report.program_sha256
            or program.program_sha256 != fidelity.program_sha256
        ):
            raise ValueError(f"{stem}: C2 program hashes differ")
        if (
            report.status is not OracleStatus.OK
            or report.step_sha256 is None
            or report.measures is None
            or report.step is not None
            or report.versions != fidelity.oracle_versions
            or report.status is not fidelity.oracle_status
            or report.seconds != 0.0
        ):
            raise ValueError(f"{stem}: C2 oracle report differs from the pinned fidelity row")
        verdict = Verdict.model_validate(raw_verdicts[stem]) if stem in raw_verdicts else None
        if verdict != fidelity.verdict:
            raise ValueError(f"{stem}: C2 verdict differs from the pinned fidelity row")
        references[stem] = C2Reference(stem=stem, oracle=report, fidelity=fidelity, verdict=verdict)
    return references


def _select(
    references: dict[str, C2Reference], programs: Sequence[CorpusProgram], stems: Sequence[str]
) -> dict[str, CorpusProgram]:
    texts = _index(programs, lambda row: row.stem, "CAD-Recode corpus")
    _check_stems(texts, references, "CAD-Recode corpus")
    for stem, program in texts.items():
        if (
            program.family != "validation"
            or program_sha256(program.text) != references[stem].oracle.program_sha256
        ):
            raise ValueError(f"{stem}: source program differs from C2")
    requested = set(stems)
    if len(stems) != len(requested) or requested - references.keys():
        raise ValueError("each --stem must identify a distinct C2 validation stem")
    return {stem: texts[stem] for stem in references if not requested or stem in requested}


def _artifact(out: Path, folder: str, stem: str, extension: str, payload: bytes) -> Artifact:
    sha = _sha(payload)
    path = Path(folder) / f"{stem}-{sha}.{extension}.gz"
    dest = out / path
    _write_atomic(dest, gzip.compress(payload, mtime=0))
    return Artifact(path=path.as_posix(), sha256=sha)


def _sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_atomic(dest: Path, payload: bytes, *, sync: bool = False) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete_on_close=False) as pending:
        pending.write(payload)
        if sync:
            pending.flush()
            os.fsync(pending.fileno())
        pending.close()
        Path(pending.name).replace(dest)
        if sync:
            _sync_directory(dest.parent)


def _mesh_artifact(out: Path, stem: str, mesh: Stage[ReferenceMesh]) -> Stage[Artifact]:
    if mesh.payload is None:
        return Stage(status=mesh.status, message=mesh.message)
    return Stage(
        status="ok",
        payload=_artifact(
            out, "meshes", stem, "json", mesh.payload.model_dump_json().encode("ascii")
        ),
    )


def _cloud_artifact(out: Path, stem: str, mesh: Stage[ReferenceMesh]) -> Stage[CapturedCloud]:
    if mesh.payload is None:
        return Stage(status="unavailable", message=f"mesh {mesh.status}")
    seed = cloud_seed(stem)
    try:
        transform, payload = sample_cloud(mesh.payload, seed)
    except ValueError as exc:
        return Stage(status="failed", message=str(exc))
    artifact = _artifact(out, "clouds", stem, "f32", payload)
    return Stage(
        status="ok", payload=CapturedCloud(artifact=artifact, seed=seed, transform=transform)
    )


def _export_artifact(
    out: Path, stem: str, export: Stage[StepExport], expected: str
) -> tuple[Stage[Artifact], Artifact | None]:
    step = export.payload
    if step is None:
        return Stage(status=export.status, message=export.message), None
    matches = step.data_sha256 == expected
    artifact = _artifact(
        out, "exports" if matches else "quarantine", stem, "step", step.text.encode("ascii")
    )
    if matches:
        return Stage(status="ok", payload=artifact), None
    return Stage(status="failed", message="the STEP DATA hash differs from C2"), artifact


def _record(out: Path, reference: C2Reference, result: PairedCapture) -> CaptureRecord:
    expected = reference.oracle.step_sha256
    measures = reference.oracle.measures
    assert expected is not None
    assert measures is not None
    export, quarantine = _export_artifact(out, reference.stem, result.export, expected)
    mesh = result.mesh
    if mesh.payload is not None and len(mesh.payload.solids) != measures.solids:
        mesh = Stage(status="failed", message="the mesh's solid count differs from C2")
    return CaptureRecord(
        stem=reference.stem,
        program_sha256=result.program_sha256,
        versions=result.versions,
        status=result.status,
        message=result.message,
        solids=result.solids,
        c2_step_data_sha256=expected,
        step_data_sha256=result.export.payload.data_sha256 if result.export.payload else None,
        export=export,
        quarantine=quarantine,
        mesh=_mesh_artifact(out, reference.stem, mesh),
        cloud=_cloud_artifact(out, reference.stem, mesh),
    )


def capture(
    c2: Path,
    out: Path,
    *,
    stems: Sequence[str] = (),
    program_dir: Path | None = None,
) -> CaptureManifest:
    """Capture one row per selected stem after validating all 968 original identities."""
    references = read_c2(c2)
    programs = (
        cadrecode.read()
        if program_dir is None
        else cadrecode.read_files(sorted(program_dir.rglob("*.py")))
    )
    selected = _select(references, programs, stems)
    rows = []
    with Zygote() as zygote, oracle_run.OracleZygote(zygote, reference_spec()) as oracle:
        for stem, program in selected.items():
            outcome = oracle.run(program.text, timeout=_WORKER_TIMEOUT)
            result = parse_capture(outcome, program.text, timeout=_WORKER_TIMEOUT)
            rows.append(_record(out, references[stem], result))
            if result.status is OracleStatus.CRASH and outcome.stderr:
                print(
                    f"{stem}: oracle stderr tail:\n{outcome.stderr.decode('utf-8', 'replace')}",
                    file=sys.stderr,
                )
    manifest = CaptureManifest(
        corpus_programs=len(references), cloud_recipe=CloudRecipe(), rows=tuple(rows)
    )
    _write_atomic(out / "manifest.json", (manifest.model_dump_json(indent=2) + "\n").encode())
    return manifest


def _require_explicit(model: BaseModel, location: str, *fields: str) -> None:
    # Constants supply defaults when writing new captures. Frozen evidence must carry them.
    missing = set(fields or type(model).model_fields) - model.model_fields_set
    if missing:
        raise ValueError(f"{location}: missing fields {', '.join(sorted(missing))}")


def _read_manifest(bundle: Path, c2: dict[str, C2Reference]) -> dict[str, CaptureRecord]:
    raw = json.loads((bundle / "manifest.json").read_bytes(), object_pairs_hook=_unique_keys)
    manifest = CaptureManifest.model_validate(raw)
    _require_explicit(manifest, "capture manifest")
    _require_explicit(manifest.cloud_recipe, "capture cloud recipe")
    if (
        manifest.source,
        manifest.config,
        manifest.revision,
        manifest.licence_url,
        manifest.attribution,
        manifest.corpus_programs,
        manifest.cloud_recipe,
    ) != (
        cadrecode.REPO,
        cadrecode.CONFIG,
        cadrecode.REVISION,
        _LICENCE_URL,
        _ATTRIBUTION,
        len(c2),
        CloudRecipe(),
    ):
        raise ValueError("the capture manifest differs from the corpus or cloud recipe pin")
    rows = _index(manifest.rows, lambda row: row.stem, "capture manifest")
    _check_stems(rows, c2, "capture manifest")
    for stem, row in rows.items():
        _require_explicit(row, f"{stem}: capture row", "source", "config", "licence", "revision")
        for label, artifact in (
            ("export", row.export.payload),
            ("quarantine", row.quarantine),
            ("mesh", row.mesh.payload),
            ("cloud", row.cloud.payload.artifact if row.cloud.payload is not None else None),
        ):
            if artifact is not None:
                _require_explicit(artifact, f"{stem}: {label} payload")
        oracle = c2[stem].oracle
        if (
            row.source,
            row.config,
            row.revision,
            row.program_sha256,
            row.c2_step_data_sha256,
        ) != (
            manifest.source,
            manifest.config,
            manifest.revision,
            oracle.program_sha256,
            oracle.step_sha256,
        ):
            raise ValueError(f"{stem}: capture identity differs from C2")
        if (
            row.versions is not None
            and oracle.versions is not None
            and (row.versions.cadquery, row.versions.ocp)
            != (oracle.versions.cadquery, oracle.versions.ocp)
        ):
            raise ValueError(f"{stem}: capture oracle versions differ from C2")
        if row.status is OracleStatus.OK:
            if (
                row.solids is None
                or row.versions is None
                or row.message
                or row.export.status == "unavailable"
                or row.mesh.status == "unavailable"
            ):
                raise ValueError(f"{stem}: capture shape outcome is incomplete")
        elif (
            row.solids is not None
            or not row.message
            or row.export.status != "unavailable"
            or row.mesh.status != "unavailable"
        ):
            raise ValueError(f"{stem}: failed oracle job has inconsistent capture stages")
        if (row.mesh.payload is None) != (row.cloud.status == "unavailable"):
            raise ValueError(f"{stem}: cloud sampling requires a complete mesh")
        _check_export_metadata(row)
    return rows


def _check_export_metadata(row: CaptureRecord) -> None:
    if row.export.payload is not None:
        if row.quarantine is None and row.step_data_sha256 == row.c2_step_data_sha256:
            return
    elif row.quarantine is not None:
        if (
            row.export.status == "failed"
            and row.step_data_sha256 is not None
            and row.step_data_sha256 != row.c2_step_data_sha256
        ):
            return
    elif row.step_data_sha256 is None:
        return
    raise ValueError(f"{row.stem}: inconsistent STEP capture metadata")


def _read_payload(bundle: Path, stem: str, folder: str, ext: str, artifact: Artifact) -> bytes:
    expected = f"{folder}/{stem}-{artifact.sha256}.{ext}.gz"
    path = bundle / expected
    if artifact.path != expected or not path.resolve().is_relative_to(bundle):
        raise ValueError(f"{stem}: invalid {folder} payload path")
    payload = gzip.decompress(path.read_bytes())
    if _sha(payload) != artifact.sha256:
        raise ValueError(f"{stem}: {folder} payload differs from its full hash")
    return payload


def _verify_step(bundle: Path, row: CaptureRecord) -> str | None:
    artifact = row.export.payload or row.quarantine
    if artifact is None:
        return None
    folder = "exports" if row.export.payload else "quarantine"
    step = _read_payload(bundle, row.stem, folder, "step", artifact).decode("ascii")
    if step_sha256(step) != row.step_data_sha256:
        raise ValueError(f"{row.stem}: STEP payload differs from its DATA hash")
    return step if row.export.payload else None


def _read_reference_mesh(
    bundle: Path, row: CaptureRecord, expected_solids: int
) -> ReferenceMesh | None:
    stem, artifact = row.stem, row.mesh.payload
    if artifact is None:
        return None
    mesh = ReferenceMesh.model_validate_json(
        _read_payload(bundle, stem, "meshes", "json", artifact)
    )
    if len(mesh.solids) != row.solids or len(mesh.solids) != expected_solids:
        raise ValueError(f"{stem}: mesh material piece count differs from the capture or C2")
    return mesh


def _verify_cloud(bundle: Path, row: CaptureRecord, expected_solids: int) -> bytes | None:
    mesh = _read_reference_mesh(bundle, row, expected_solids)
    if mesh is None:
        return None
    return _verify_sample(bundle, row, mesh)


def _verify_sample(bundle: Path, row: CaptureRecord, mesh: ReferenceMesh) -> bytes | None:
    stem, cloud = row.stem, row.cloud.payload
    seed = cloud_seed(stem)
    try:
        transform, expected = sample_cloud(mesh, seed)
    except ValueError as exc:
        if row.cloud.status != "failed" or row.cloud.message != str(exc):
            raise ValueError(f"{stem}: frozen mesh cannot reproduce its cloud outcome") from exc
        return None
    if cloud is None or cloud.seed != seed or cloud.transform != transform:
        raise ValueError(f"{stem}: cloud capture, seed or transform differs from its mesh")
    payload = _read_payload(bundle, stem, "clouds", "f32", cloud.artifact)
    if payload != expected:
        raise ValueError(f"{stem}: frozen cloud bytes differ from the seeded sample")
    return payload


def _target_read(result: TargetResult, capture: CaptureRecord) -> _TargetRead:
    if result.step_sha256 != capture.c2_step_data_sha256:
        raise ValueError(f"{capture.stem}: Gym target STEP DATA hash differs from C2")
    return _TargetRead(
        status=result.status,
        message="" if result.status is Status.CRASH else result.message,
        body_sha256=result.body.sha256 if result.body else None,
        measures=result.measures,
        refusal_kind=result.refusal.kind if result.refusal else None,
        refusal_entities=result.refusal.entities if result.refusal else (),
        violations=result.violations,
        versions=result.versions,
    )


def _disputed(
    reference: C2Reference, target: _TargetRead | None, piece_count: _Check
) -> _DisputeCheck:
    if reference.fidelity.disagreement is not DisagreementClass.OCCT_WRONG:
        return _DisputeCheck(check="not_applicable")
    if target is None:
        return _DisputeCheck(check="unavailable", message="no verified STEP export")
    if target.measures is None:
        return _DisputeCheck(check="unavailable", message=f"target {target.status.value}")
    if piece_count != "passed":
        return _DisputeCheck(check="unavailable", message="material piece count check failed")
    evidence = reference.verdict.evidence if reference.verdict else None
    if not isinstance(evidence, ClosedForm):
        return _DisputeCheck(check="unavailable", message="verdict has no independent measures")
    oracle = reference.oracle.measures
    assert oracle is not None
    # ADR-0005 judges the four independent measures. The face delta still
    # names a difference from the C2 oracle, since the verdict has no face count.
    figures = oracle.model_copy(update=evidence.model_dump(exclude={"kind", "note"}))
    deltas = measure_deltas(target.measures, figures)
    return _DisputeCheck(check="passed" if within_tolerance(deltas) else "failed", deltas=deltas)


def _check_target(
    capture: CaptureRecord, reference: C2Reference, result: TargetResult | None
) -> _ReferenceCheck:
    oracle = reference.oracle.measures
    assert oracle is not None
    target = _target_read(result, capture) if result is not None else None
    piece_count: _Check = "unavailable"
    if target is not None and target.measures is not None:
        piece_count = "passed" if target.measures.solids == oracle.solids else "failed"
    return _ReferenceCheck(
        capture=capture,
        expected_solids=oracle.solids,
        fidelity_outcome=reference.fidelity.outcome,
        disagreement=reference.fidelity.disagreement,
        verdict=reference.verdict,
        target=target,
        piece_count=piece_count,
        dispute=_disputed(reference, target, piece_count),
    )


def _canonical_json(data: dict[str, JsonValue]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _write_replay(out: Path, rows: Sequence[_ReferenceCheck], corpus_programs: int) -> None:
    # ADR-0011 keeps Gym's own version in diagnostics, outside the digest.
    row_bytes = b"".join(
        _canonical_json(
            {
                **row.model_dump(mode="json", exclude={"target": {"versions": {"arris_gym"}}}),
                "input_usable": row.input_usable,
                "target_admitted": row.admitted,
            }
        )
        + b"\n"
        for row in rows
    )
    summary = _ReplaySummary(
        corpus_programs=corpus_programs,
        cloud_recipe=CloudRecipe(),
        versions=current_versions(),
        records=len(rows),
        reference_solids=Counter(
            "single" if row.expected_solids == 1 else "multiple" for row in rows
        ),
        c2_fidelity=Counter(
            row.disagreement.value if row.disagreement else row.fidelity_outcome.value
            for row in rows
        ),
        oracle=Counter(row.capture.status.value for row in rows),
        export=Counter(row.capture.export.status for row in rows),
        mesh=Counter(row.capture.mesh.status for row in rows),
        cloud=Counter(row.capture.cloud.status for row in rows),
        target=Counter(row.target.status.value if row.target else "unavailable" for row in rows),
        piece_count=Counter(row.piece_count for row in rows),
        dispute=Counter(row.dispute.check for row in rows),
        disputed_records=sum(row.disagreement is DisagreementClass.OCCT_WRONG for row in rows),
        disputed_admitted_targets=sum(
            row.disagreement is DisagreementClass.OCCT_WRONG and row.admitted for row in rows
        ),
        admitted_targets=sum(row.admitted for row in rows),
        usable_inputs=sum(row.input_usable for row in rows),
        both=sum(row.input_usable and row.admitted for row in rows),
        neither=sum(not row.input_usable and not row.admitted for row in rows),
        rows_sha256=_sha(row_bytes),
    )
    data = summary.model_dump(mode="json", exclude={"versions": {"arris_gym"}})
    digest = _sha(_canonical_json(data))
    _write_atomic(out / "rows.jsonl", row_bytes)
    _write_atomic(
        out / "summary.json",
        (
            json.dumps({**data, "digest": digest}, sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode(),
    )


def replay(
    bundle: Path,
    c2: Path,
    out: Path,
    *,
    stems: Sequence[str] = (),
    target_timeout: float = DEFAULT_TIMEOUT,
) -> tuple[_ReferenceCheck, ...]:
    """Write canonical selected rows after checking explicit provenance in every reference."""
    check_timeout(target_timeout)
    references = read_c2(c2)
    bundle = bundle.resolve()
    captures = _read_manifest(bundle, references)
    requested = set(stems)
    if len(stems) != len(requested) or requested - captures.keys():
        raise ValueError("each --stem must identify a distinct C2 validation stem")

    selected = sorted(requested or captures.keys())
    rows = []
    diagnostics = {}
    with Sandbox() as sandbox:
        for stem in selected:
            started = time.monotonic()
            capture = captures[stem]
            reference = references[stem]
            oracle = reference.oracle.measures
            assert oracle is not None
            step = _verify_step(bundle, capture)
            _verify_cloud(bundle, capture, oracle.solids)
            result = None
            target_seconds = None
            if step is not None:
                target_started = time.monotonic()
                result = sandbox.read_target(step, timeout=target_timeout)
                target_seconds = time.monotonic() - target_started
            rows.append(_check_target(capture, reference, result))
            diagnostics[stem] = {
                "seconds": time.monotonic() - started,
                "target_seconds": target_seconds,
                "target_message": result.message if result is not None else None,
            }
            if len(selected) > _REPLAY_PROGRESS and len(rows) % _REPLAY_PROGRESS == 0:
                print(f"replayed {len(rows)}/{len(selected)} stems", file=sys.stderr, flush=True)
    _write_replay(out, rows, len(references))
    _write_atomic(
        out / "diagnostics.json",
        (
            json.dumps(
                {
                    "source": cadrecode.REPO,
                    "config": cadrecode.CONFIG,
                    "revision": cadrecode.REVISION,
                    "licence": cadrecode.LICENCE,
                    "licence_url": _LICENCE_URL,
                    "attribution": _ATTRIBUTION,
                    "versions": current_versions().model_dump(mode="json"),
                    "machine": platform.machine(),
                    "target_timeout": target_timeout,
                    "workers": 1,
                    "jobs": diagnostics,
                },
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )
            + "\n"
        ).encode(),
    )
    return tuple(rows)


def _parse_timeout(text: str) -> float:
    try:
        seconds = float(text)
        check_timeout(seconds)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return seconds


def main(argv: Sequence[str] | None = None) -> int:
    """Run capture or offline replay, returning nonzero for quarantined STEP exports."""
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    sub = subcommands.add_parser("capture")
    sub.add_argument("--c2", type=Path, required=True)
    sub.add_argument("--out", type=Path, required=True)
    sub.add_argument("--stem", action="append", default=[])
    sub.add_argument("--program-dir", type=Path)
    offline = subcommands.add_parser("replay", help="verify frozen references offline")
    offline.add_argument("--bundle", type=Path, required=True)
    offline.add_argument("--c2", type=Path, required=True)
    offline.add_argument("--out", type=Path, required=True)
    offline.add_argument("--stem", action="append", default=[])
    offline.add_argument("--target-timeout", type=_parse_timeout, default=DEFAULT_TIMEOUT)
    args = parser.parse_args(argv)
    if args.action == "replay":
        rows = replay(
            args.bundle, args.c2, args.out, stems=args.stem, target_timeout=args.target_timeout
        )
        print(
            f"{len(rows)} validation stems, {sum(row.input_usable for row in rows)} usable inputs, "
            f"{sum(row.admitted for row in rows)} admitted targets"
        )
        return int(any(row.capture.quarantine is not None for row in rows))
    manifest = capture(args.c2, args.out, stems=args.stem, program_dir=args.program_dir)
    print(
        f"{len(manifest.rows)}/{manifest.corpus_programs} validation stems, "
        f"{sum(row.export.status == 'ok' for row in manifest.rows)} STEP exports, "
        f"{sum(row.mesh.status == 'ok' for row in manifest.rows)} meshes, "
        f"{sum(row.cloud.status == 'ok' for row in manifest.rows)} clouds, "
        f"{sum(row.quarantine is not None for row in manifest.rows)} quarantined"
    )
    return int(any(row.quarantine is not None for row in manifest.rows))


if __name__ == "__main__":
    raise SystemExit(main())
