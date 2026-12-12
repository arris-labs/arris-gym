"""C2 joins and frozen BenchCAD capture outcomes, including interrupted stages."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from arris_gym.census import CorpusProgram
from arris_gym.fidelity import TableEntry
from benchcad._bundle import _sha
from benchcad._compound_capture import (
    _capture_compounds,
    _CompoundManifest,
    _join,
    _OracleEntry,
    _pinned_payload,
    _program_index,
    _ProgramIndex,
    _read_export,
)
from benchcad.compound_targets import _BALL_KNOB, _C2_ORACLE, _CONTROLS, _HINGE
from benchcad.vision2code import Upstream, _JobError

type _C2Rows = tuple[
    list[CorpusProgram], dict[str, _ProgramIndex], list[_OracleEntry], list[TableEntry]
]


@pytest.fixture(scope="module")
def c2_rows() -> _C2Rows:
    stems = {_BALL_KNOB, _HINGE}
    programs = []
    with gzip.open(_C2_ORACLE.with_name("programs.jsonl.gz"), "rt", encoding="utf-8") as lines:
        for line in lines:
            item = json.loads(line)
            stem = item["census"]["stem"]
            if stem in stems:
                programs.append(line.encode("utf-8"))
    index = _program_index(b"".join(programs))
    with gzip.open(_C2_ORACLE, "rt", encoding="utf-8") as lines:
        reports = [
            _OracleEntry.model_validate(item)
            for item in map(json.loads, lines)
            if item["stem"] in stems
        ]
    with gzip.open(_C2_ORACLE.with_name("fidelity.json.gz"), "rt", encoding="utf-8") as lines:
        entries = [
            TableEntry.model_validate(item)
            for item in json.load(lines)["entries"]
            if item["name"] in stems
        ]
    corpus = [
        CorpusProgram(
            stem=stem, family=index[stem].family, text=(_CONTROLS / f"{stem}.py").read_text()
        )
        for stem in reversed(sorted(stems))
    ]
    return corpus, index, reports, entries


@pytest.mark.parametrize("source", ["corpus", "oracle", "fidelity"])
def test_join_refuses_duplicate_stem(c2_rows: _C2Rows, source: str) -> None:
    corpus, index, reports, entries = c2_rows
    match source:
        case "corpus":
            corpus = [*corpus, corpus[-1]]
        case "oracle":
            reports = [*reports, reports[0]]
        case "fidelity":
            entries = [*entries, entries[0]]
    with pytest.raises(ValueError, match=f"{source} has duplicate stem {_BALL_KNOB}"):
        _join(corpus, index, reports, entries)


def test_program_index_refuses_duplicate_stem() -> None:
    line = json.dumps({"census": {"stem": _BALL_KNOB}}).encode()
    with pytest.raises(ValueError, match=f"program index has duplicate stem {_BALL_KNOB}"):
        _program_index(line + b"\n" + line)


@pytest.mark.parametrize("source", ["program index", "oracle", "fidelity"])
def test_join_refuses_missing_stem(c2_rows: _C2Rows, source: str) -> None:
    corpus, index, reports, entries = c2_rows
    match source:
        case "program index":
            index = {_HINGE: index[_HINGE]}
        case "oracle":
            reports = [row for row in reports if row.stem != _BALL_KNOB]
        case "fidelity":
            entries = [row for row in entries if row.name != _BALL_KNOB]
    with pytest.raises(ValueError, match=rf"{source} stem mismatch: 1 missing.*{_BALL_KNOB}"):
        _join(corpus, index, reports, entries)


def test_join_checks_program_hash_and_family(
    c2_rows: _C2Rows,
) -> None:
    corpus, index, reports, entries = c2_rows
    hinge, knob = corpus
    with pytest.raises(ValueError, match=f"program hash differs at {_BALL_KNOB}"):
        _join([hinge, knob.model_copy(update={"text": hinge.text})], index, reports, entries)
    with pytest.raises(ValueError, match=f"provenance differs at {_BALL_KNOB}"):
        _join([hinge, knob.model_copy(update={"family": hinge.family})], index, reports, entries)
    corrupt = entries[0].row.model_copy(update={"program_sha256": entries[1].row.program_sha256})
    with pytest.raises(ValueError, match=f"program hash differs at {_BALL_KNOB}"):
        _join(corpus, index, reports, [entries[0].model_copy(update={"row": corrupt}), entries[1]])


def test_pinned_input_corruption(tmp_path: Path) -> None:
    path = tmp_path / "oracle.jsonl.gz"
    path.write_bytes(b"bad")
    with pytest.raises(gzip.BadGzipFile):
        _pinned_payload(path, _sha(b"oracle"))
    path.write_bytes(gzip.compress(b"not the oracle"))
    with pytest.raises(ValueError, match=r"C2 evidence hash differs at oracle\.jsonl\.gz"):
        _pinned_payload(path, _sha(b"oracle"))


class _FakeJobs(Upstream):
    def __init__(self) -> None:
        self._versions = {}
        self.step = gzip.decompress((_CONTROLS / f"{_HINGE}.step.gz").read_bytes())
        self.program = (_CONTROLS / f"{_HINGE}.py").read_bytes()
        self.png = (_CONTROLS / f"{_HINGE}.png").read_bytes()
        evidence = json.loads((_CONTROLS / "evidence.json").read_bytes())
        self.mesh = evidence["exports"][_HINGE]["render_mesh"]
        self.score = {key: evidence["scores"][_HINGE][key] for key in ("iou", "meshes", "failure")}
        self.operations: list[str] = []

    def export(self, program: bytes) -> bytes:
        self.operations.append("export")
        if program != self.program:
            raise _JobError("export_error", "export fixture failed")
        return self.step

    def _call(self, operation: str, **inputs: bytes) -> bytes:
        self.operations.append(operation)
        if operation == "trace-render":
            assert inputs == {"target.step": self.step}
            return json.dumps([self.mesh]).encode() + b"\n" + self.png
        assert operation == "trace-score"
        assert inputs == {"target.step": self.step, "candidate.step": self.step}
        return json.dumps(self.score).encode()


def test_export_failure_preserves_next_target_and_both_hashes(
    tmp_path: Path,
    c2_rows: _C2Rows,
) -> None:
    corpus, index, reports, entries = c2_rows
    references, oracle_successes = _join(corpus, index, reports, entries)
    assert oracle_successes == 2
    assert [ref.record_id for ref in references] == [_BALL_KNOB, _HINGE]
    jobs = _FakeJobs()
    bundle = tmp_path / "capture"
    manifest = _capture_compounds(
        jobs,
        (len(corpus), oracle_successes, references),
        {program.stem: program.text.encode() for program in corpus},
        bundle,
        workers=1,
    )
    assert jobs.operations == ["export", "export", "trace-render", "trace-score"]
    assert (
        _CompoundManifest.model_validate_json((bundle / "manifest.json").read_bytes()) == manifest
    )
    missing, success = manifest.rows
    assert missing.failures == {"export": "export_error"}
    assert missing.export is None
    assert missing.render is None
    assert missing.grade is None
    assert success.failures == {}
    assert success.grade is not None
    assert success.grade.failure is not None
    assert success.grade.failure.type == "MemoryError"
    assert success.render is not None
    assert success.render.file_sha256 == _sha((bundle / "renders" / f"{_HINGE}.png").read_bytes())
    export = success.export
    assert export is not None
    assert export.step_sha256 != success.reference.oracle_step_sha256
    assert _read_export(bundle, _HINGE, export) == jobs.step
    # Appending to the header alone preserves the DATA hash.
    path = bundle / "exports" / f"{_HINGE}.step.gz"
    path.write_bytes(gzip.compress(b"/* another header */\n" + jobs.step))
    with pytest.raises(ValueError, match=f"frozen STEP hashes differ at {_HINGE}"):
        _read_export(bundle, _HINGE, export)
    path.write_bytes(gzip.compress(jobs.step))
    with pytest.raises(ValueError, match=f"frozen STEP hashes differ at {_HINGE}"):
        _read_export(bundle, _HINGE, export.model_copy(update={"step_sha256": "0" * 64}))
    assert not (bundle / "exports" / f"{_BALL_KNOB}.step.gz").exists()
    diagnostic = json.loads((bundle / "diagnostics.json").read_bytes())
    assert diagnostic["jobs"][_BALL_KNOB]["messages"] == {"export": "export fixture failed"}
