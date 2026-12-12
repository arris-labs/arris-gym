"""Join the pinned C2 evidence and freeze the upstream exports for compound targets."""

from __future__ import annotations

import gzip
import json
import os
import platform
import sys
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue
from typing import Literal, Self, TypedDict

from pydantic import Field, model_validator

from arris_gym.census import CorpusProgram, benchcad
from arris_gym.fidelity import (
    FidelityTable,
    OracleMeasures,
    OracleReport,
    OracleStatus,
    TableEntry,
    program_sha256,
)
from arris_gym.sandbox._target import step_sha256
from benchcad._bundle import (
    _ORACLE_LOCK,
    _UPSTREAM_COMMIT,
    _Frozen,
    _Nonempty,
    _Record,
    _RecordID,
    _sha,
    _Sha256,
)
from benchcad._compound_upstream import _MeshTrace, _ScoreTrace, _trace_render, _trace_score
from benchcad.vision2code import Upstream, _JobError

# The pinned C2 evidence, also recorded in the C2 README and census manifest.
_PROGRAM_INDEX_SHA256 = "aafa5fafca231bd5c8558c55d4d45e63e2c569562db48e45ceb6ef46ec52e0f1"
_ORACLE_REPORTS_SHA256 = "db298f073af368bc5a73f6856134cd0c8bcafa4bb3a9f6a7911de668fd49136b"
_FIDELITY_DIGEST = "7369b1772d253a6c15d9545fd0596eead0050c9418e541f0aca5c42d28274263"
_SOURCE = f"{benchcad.REPO}@{benchcad.REVISION}/{benchcad.CONFIG}"
# Each active job can use up to 2.5 GiB. Keep jobs bounded and pin each job
# to one of the caller's CPUs, as on the original single-worker path.
_DEFAULT_WORKERS = 4
_MAX_WORKERS = 8
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class _ProgramIndex(_Frozen):
    source: str
    config: str
    revision: str
    family: _Nonempty
    licence: str
    program_sha256: _Sha256


class _OracleEntry(_Frozen):
    stem: _RecordID
    family: _Nonempty
    revision: str
    licence: str
    report: OracleReport


class _Reference(_Record):
    family: _Nonempty
    source: str = benchcad.REPO
    revision: str = benchcad.REVISION
    config: str = benchcad.CONFIG
    licence: str = benchcad.LICENCE
    program_sha256: _Sha256
    oracle_step_sha256: _Sha256
    oracle_measures: OracleMeasures
    fidelity_outcome: Literal["agree", "disagree", "unclassified"]


class _Export(_Frozen):
    file_sha256: _Sha256
    step_sha256: _Sha256


class _Render(_Frozen):
    file_sha256: _Sha256
    mesh: _MeshTrace


type _Stage = Literal["export", "render", "grade"]
type _CaptureFailure = Literal["export_error", "timeout", "crash", "invalid_payload"]


class _Telemetry(TypedDict):
    seconds: float
    messages: dict[_Stage, str]


class _CompoundRow(_Frozen):
    reference: _Reference
    export: _Export | None = None
    render: _Render | None = None
    grade: _ScoreTrace | None = None
    failures: dict[_Stage, _CaptureFailure] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _checked_stages(self) -> Self:
        if (self.export is None) != ("export" in self.failures):
            raise ValueError("the export has neither an outcome nor a failure, or has both")
        if self.export is None:
            if self.render is not None or self.grade is not None or len(self.failures) != 1:
                raise ValueError("render and grade require the frozen export")
        elif (self.render is None) != ("render" in self.failures) or (self.grade is None) != (
            "grade" in self.failures
        ):
            raise ValueError("each diagnostic has exactly one outcome after export")
        return self


class _CompoundManifest(_Frozen):
    upstream_commit: str = _UPSTREAM_COMMIT
    oracle_lock_sha256: _Sha256
    program_index_sha256: _Sha256 = _PROGRAM_INDEX_SHA256
    oracle_reports_sha256: _Sha256 = _ORACLE_REPORTS_SHA256
    fidelity_digest: _Sha256 = _FIDELITY_DIGEST
    corpus_programs: int = Field(gt=0)
    oracle_successes: int = Field(ge=0)
    rows: tuple[_CompoundRow, ...]

    @model_validator(mode="after")
    def _checked_ids(self) -> Self:
        if (
            self.upstream_commit,
            self.oracle_lock_sha256,
            self.program_index_sha256,
            self.oracle_reports_sha256,
            self.fidelity_digest,
        ) != (
            _UPSTREAM_COMMIT,
            _sha(_ORACLE_LOCK.read_bytes()),
            _PROGRAM_INDEX_SHA256,
            _ORACLE_REPORTS_SHA256,
            _FIDELITY_DIGEST,
        ):
            raise ValueError("manifest pins differ")
        for row in self.rows:
            ref = row.reference
            if (ref.source, ref.revision, ref.config, ref.licence) != (
                benchcad.REPO,
                benchcad.REVISION,
                benchcad.CONFIG,
                benchcad.LICENCE,
            ) or ref.oracle_measures.solids <= 1:
                raise ValueError(f"compound provenance differs at {ref.record_id}")
        ids = [row.reference.record_id for row in self.rows]
        if (
            ids != sorted(set(ids))
            or not 0 < len(ids) <= self.oracle_successes <= self.corpus_programs
        ):
            raise ValueError("manifest IDs and denominators disagree")
        return self


def _index[T](rows: Iterable[T], key: Callable[[T], str], source: str) -> dict[str, T]:
    indexed: dict[str, T] = {}
    for row in rows:
        stem = key(row)
        if stem in indexed:
            raise ValueError(f"{source} has duplicate stem {stem}")
        indexed[stem] = row
    return indexed


def _join(
    programs: Iterable[CorpusProgram],
    metadata: dict[str, _ProgramIndex],
    reports: Iterable[_OracleEntry],
    entries: Iterable[TableEntry],
) -> tuple[list[_Reference], int]:
    programs_by_stem = _index(programs, lambda row: row.stem, "corpus")
    oracle_by_stem = _index(reports, lambda row: row.stem, "oracle")
    fidelity_by_stem = _index(entries, lambda row: row.name, "fidelity")
    for source, keys in (
        ("program index", metadata.keys()),
        ("oracle", oracle_by_stem.keys()),
        ("fidelity", fidelity_by_stem.keys()),
    ):
        missing = sorted(programs_by_stem.keys() - keys)
        extra = sorted(keys - programs_by_stem.keys())
        if missing or extra:
            raise ValueError(
                f"{source} stem mismatch: {len(missing)} missing {missing[:3]}, "
                f"{len(extra)} unexpected {extra[:3]}"
            )
    selected = []
    successful = 0
    for stem, program in sorted(programs_by_stem.items()):
        meta, oracle, entry = metadata[stem], oracle_by_stem[stem], fidelity_by_stem[stem]
        report, fidelity = oracle.report, entry.row
        sha = program_sha256(program.text)
        if (meta.program_sha256, report.program_sha256, fidelity.program_sha256) != (sha, sha, sha):
            raise ValueError(f"program hash differs at {stem}")
        if (meta.source, meta.config, meta.revision, meta.licence, meta.family) != (
            benchcad.REPO,
            benchcad.CONFIG,
            benchcad.REVISION,
            benchcad.LICENCE,
            program.family,
        ) or (oracle.revision, oracle.licence, oracle.family, entry.source, entry.licence) != (
            benchcad.REVISION,
            benchcad.LICENCE,
            program.family,
            _SOURCE,
            benchcad.LICENCE,
        ):
            raise ValueError(f"provenance differs at {stem}")
        if (fidelity.oracle_status, fidelity.oracle_versions) != (report.status, report.versions):
            raise ValueError(f"oracle status or versions differ at {stem}")
        if report.status is OracleStatus.OK:
            successful += 1
            assert report.measures is not None
            assert report.step_sha256 is not None
            if report.measures.solids > 1:
                selected.append(
                    _Reference(
                        record_id=stem,
                        family=program.family,
                        program_sha256=sha,
                        oracle_step_sha256=report.step_sha256,
                        oracle_measures=report.measures,
                        fidelity_outcome=fidelity.outcome.value,
                    )
                )
    return selected, successful


def _pinned_payload(path: Path, expected: str) -> bytes:
    payload = gzip.decompress(path.read_bytes())
    if _sha(payload) != expected:
        raise ValueError(f"C2 evidence hash differs at {path.name}")
    return payload


def _program_index(payload: bytes) -> dict[str, _ProgramIndex]:
    rows = (json.loads(line) for line in payload.splitlines())
    by_stem = _index(rows, lambda row: row["census"]["stem"], "program index")
    return {
        stem: _ProgramIndex.model_validate(
            {key: value for key, value in row.items() if key != "census"}
        )
        for stem, row in by_stem.items()
    }


def _corpus(
    c2: Path, parquet: Sequence[Path] | None, stems: list[str] | None
) -> tuple[tuple[int, int, list[_Reference]], dict[str, bytes]]:
    programs = benchcad.read() if parquet is None else benchcad.read_parquet(parquet)
    metadata = _program_index(_pinned_payload(c2 / "programs.jsonl.gz", _PROGRAM_INDEX_SHA256))
    reports = _pinned_payload(c2 / "oracle.jsonl.gz", _ORACLE_REPORTS_SHA256)
    table = FidelityTable.from_json(
        gzip.decompress((c2 / "fidelity.json.gz").read_bytes()).decode()
    )
    if table.digest != _FIDELITY_DIGEST:
        raise ValueError("C2 fidelity digest differs")
    references, oracle_successes = _join(
        programs,
        metadata,
        map(_OracleEntry.model_validate_json, reports.splitlines()),
        table.entries,
    )
    if stems is not None:
        requested = set(stems)
        if len(stems) != len(requested) or requested - {ref.record_id for ref in references}:
            raise ValueError("each --stem must identify a distinct C2 compound target")
        references = [ref for ref in references if ref.record_id in requested]
    selected = {ref.record_id for ref in references}
    texts = {
        program.stem: program.text.encode("utf-8")
        for program in programs
        if program.stem in selected
    }
    return (len(programs), oracle_successes, references), texts


def _export_hashes(step: bytes) -> _Export:
    data_sha256 = step_sha256(step.decode())
    if data_sha256 is None:
        raise ValueError("the STEP export lacks a data section")
    return _Export(file_sha256=_sha(step), step_sha256=data_sha256)


def _read_export(bundle: Path, record_id: str, expected: _Export) -> bytes:
    step = gzip.decompress((bundle / "exports" / f"{record_id}.step.gz").read_bytes())
    if _export_hashes(step) != expected:
        raise ValueError(f"frozen STEP hashes differ at {record_id}")
    return step


def _capture_one(
    upstream: Upstream, out: Path, ref: _Reference, program: bytes
) -> tuple[_CompoundRow, _Telemetry]:
    messages: dict[_Stage, str] = {}
    failures: dict[_Stage, _CaptureFailure] = {}

    def record_failure(stage: _Stage, exc: Exception) -> None:
        failures[stage] = exc.outcome if isinstance(exc, _JobError) else "invalid_payload"
        messages[stage] = str(exc)

    started = time.monotonic()
    try:
        step = upstream.export(program)
        export = _export_hashes(step)
    except (_JobError, ValueError) as exc:
        record_failure("export", exc)
        return _CompoundRow(reference=ref, failures=failures), {
            "seconds": time.monotonic() - started,
            "messages": messages,
        }
    path = out / "exports" / f"{ref.record_id}.step.gz"
    path.write_bytes(gzip.compress(step, mtime=0))
    frozen = _read_export(out, ref.record_id, export)

    render = None
    try:
        mesh, png = _trace_render(upstream, frozen)
        if mesh.input != "target.step" or not png.startswith(_PNG_SIGNATURE):
            raise ValueError("render did not return a trace for the target STEP and a PNG")
    except (_JobError, ValueError) as exc:
        record_failure("render", exc)
    else:
        render = _Render(file_sha256=_sha(png), mesh=mesh)
        (out / "renders" / f"{ref.record_id}.png").write_bytes(png)

    grade = None
    try:
        grade = _trace_score(upstream, frozen, frozen)
    except (_JobError, ValueError) as exc:
        record_failure("grade", exc)
    return _CompoundRow(
        reference=ref, export=export, render=render, grade=grade, failures=failures
    ), {"seconds": time.monotonic() - started, "messages": messages}


def _capture_compounds(
    upstream: Upstream,
    cohort: tuple[int, int, list[_Reference]],
    programs: dict[str, bytes],
    out: Path,
    workers: int,
) -> _CompoundManifest:
    """Capture each selected ID in bounded isolated jobs and persist their ordered outcomes."""
    if not 1 <= workers <= _MAX_WORKERS:
        raise ValueError(f"capture needs between 1 and {_MAX_WORKERS} workers")
    corpus_programs, oracle_successes, references = cohort
    ids = [ref.record_id for ref in references]
    if ids != sorted(set(ids)) or set(ids) != programs.keys() or not ids:
        raise ValueError("capture requires the joined, stem-ordered programs")
    for ref in references:
        if _sha(programs[ref.record_id]) != ref.program_sha256:
            raise ValueError(f"program hash differs at {ref.record_id}")

    cpus = sorted(os.sched_getaffinity(0))[:workers]
    available: SimpleQueue[int] = SimpleQueue()
    for cpu in cpus:
        available.put(cpu)

    def pin() -> None:
        os.sched_setaffinity(0, {available.get_nowait()})

    def capture(ref: _Reference) -> tuple[_CompoundRow, _Telemetry]:
        return _capture_one(upstream, out, ref, programs[ref.record_id])

    out.mkdir(parents=True, exist_ok=False)
    (out / "exports").mkdir()
    (out / "renders").mkdir()
    rows = []
    telemetry = {}
    with ThreadPoolExecutor(max_workers=len(cpus), initializer=pin) as pool:
        for row, details in pool.map(capture, references):
            rows.append(row)
            telemetry[row.reference.record_id] = details
            if len(rows) % (len(cpus) * 4) == 0 or len(rows) == len(references):
                print(
                    f"captured {len(rows)}/{len(references)} compound IDs",
                    file=sys.stderr,
                    flush=True,
                )
    manifest = _CompoundManifest(
        upstream_commit=_UPSTREAM_COMMIT,
        oracle_lock_sha256=_sha(_ORACLE_LOCK.read_bytes()),
        corpus_programs=corpus_programs,
        oracle_successes=oracle_successes,
        rows=tuple(rows),
    )
    (out / "diagnostics.json").write_text(
        json.dumps(
            {
                "machine": platform.machine(),
                "workers": len(cpus),
                "versions": upstream._versions,
                "jobs": telemetry,
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    (out / "manifest.json").write_text(manifest.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return manifest
