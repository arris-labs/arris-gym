"""New executables must enter a mypy stage even inside an excluded directory."""

from check_gate_coverage import uncovered


def test_new_oracle_worker_needs_explicit_coverage() -> None:
    worker = "tools/oracle/new_worker.py"
    paths = {worker, "tools/oracle/worker.py", "tools/check_gate_coverage.py"}
    assert uncovered(paths, set()) == [worker]
    assert uncovered(paths, {worker}) == []


def test_decoder_requires_the_separate_stage() -> None:
    decoder = "tools/cadrecode_inference/worker.py"
    assert uncovered({decoder}, set()) == [decoder]
