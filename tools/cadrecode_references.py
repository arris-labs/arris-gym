#!/usr/bin/env python3
"""Capture CAD-Recode's pinned validation references through isolated oracle jobs.

For a probe from the repository root, sync the oracle and run
`uv run --locked --extra corpus python tools/cadrecode_references.py capture
--c2 tests/fixtures/c2/cadrecode --out .scratch/cadrecode-probe --stem 0`.
Use `--program-dir` to read a local copy of the pinned validation directory.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import sys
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
    FidelityRow,
    FidelityTable,
    OracleReport,
    OracleStatus,
    OracleVersions,
    Verdict,
    program_sha256,
)
from arris_gym.sandbox._zygote import Zygote

_CONFIG = ConfigDict(frozen=True, extra="forbid")
_SOURCE = f"{cadrecode.REPO}@{cadrecode.REVISION}/{cadrecode.CONFIG}"
_ATTRIBUTION = (
    "CAD-Recode by Danila Rukhovich, Elona Dupont, Dimitrios Mallis, Kseniya Cherenkova, "
    "Anis Kacem and Djamila Aouada. https://arxiv.org/abs/2412.14042"
)
_LICENCE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
_WORKER_TIMEOUT = oracle_run.DEFAULT_TIMEOUT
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
            raise ValueError(f"C2 verdicts: duplicate key {key}")
        values[key] = value
    return values


def _program_index(payload: bytes) -> Iterable[_ProgramIndex]:
    for line in payload.splitlines():
        row = json.loads(line)
        stem = row.pop("census")["stem"]
        yield _ProgramIndex.model_validate({**row, "stem": stem})


def read_c2(c2: Path) -> dict[str, C2Reference]:
    """Validate all C2 identities and verdicts before selection, without reading program text."""
    manifest = json.loads((c2 / "manifest.json").read_bytes())
    program_bytes = gzip.decompress((c2 / "programs.jsonl.gz").read_bytes())
    if _sha(program_bytes) != manifest["programs_sha256"]:
        raise ValueError("the C2 program index differs from its manifest hash")
    programs = _index(_program_index(program_bytes), lambda row: row.stem, "C2 program index")
    if len(programs) != cadrecode.PROGRAMS:
        raise ValueError(f"C2 program index: expected {cadrecode.PROGRAMS} distinct stems")
    reports = _index(
        map(
            _OracleEntry.model_validate_json,
            gzip.decompress((c2 / "oracle.jsonl.gz").read_bytes()).splitlines(),
        ),
        lambda row: row.stem,
        "C2 oracle reports",
    )
    table = FidelityTable.from_json(
        gzip.decompress((c2 / "fidelity.json.gz").read_bytes()).decode()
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


def _write_atomic(dest: Path, payload: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete_on_close=False) as pending:
        pending.write(payload)
        pending.close()
        Path(pending.name).replace(dest)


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


def main(argv: Sequence[str] | None = None) -> int:
    """Capture selected validation stems and return nonzero for quarantined STEP exports."""
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    sub = subcommands.add_parser("capture")
    sub.add_argument("--c2", type=Path, required=True)
    sub.add_argument("--out", type=Path, required=True)
    sub.add_argument("--stem", action="append", default=[])
    sub.add_argument("--program-dir", type=Path)
    args = parser.parse_args(argv)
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
