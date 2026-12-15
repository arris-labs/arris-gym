"""Exercise the split gate's comparison against evidence from real pytest sessions."""

from __future__ import annotations

import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from textwrap import dedent

import pytest

from gate_pytest import PytestReport, canonical_outcomes, compare_reports

_ROOT = Path(__file__).resolve().parents[1]
_PREFIX = "test_mixed.py::"


@pytest.fixture(scope="module")
def mixed_suite(tmp_path_factory: pytest.TempPathFactory) -> Path:
    suite = tmp_path_factory.mktemp("gate-pytest")
    (suite / "test_mixed.py").write_text(
        dedent("""\
        import pytest

        @pytest.mark.parametrize("value", [
            pytest.param(1, id="kept[k]"),
            pytest.param(0, id="broken::part", marks=pytest.mark.xfail(reason="known")),
            pytest.param(2, id="oracle", marks=pytest.mark.oracle),
        ])
        def test_mixed(value):
            assert value

        @pytest.fixture
        def unavailable():
            pytest.skip("no fixture")

        def test_setup_skip(unavailable):
            raise AssertionError("must not run")

        @pytest.fixture
        def bad_teardown():
            yield
            raise RuntimeError("failed teardown")

        def test_teardown(bad_teardown):
            pass

        @pytest.mark.xfail(reason="strict surprise")
        def test_strict_xpass():
            pass

        @pytest.mark.xfail(reason="non-strict surprise", strict=False)
        def test_xpass():
            pass

        @pytest.mark.xfail(reason="do not run", run=False)
        def test_notrun():
            raise RuntimeError("must not run")

        @pytest.mark.oracle
        @pytest.mark.external
        def test_external():
            raise AssertionError("must not run")
        """),
        encoding="utf-8",
    )
    (suite / "test_unavailable.py").write_text(
        'import pytest\npytest.skip("no module", allow_module_level=True)\n', encoding="utf-8"
    )
    return suite


def _record(suite: Path, stem: str, *args: str) -> PytestReport:
    path = suite / f"{stem}.json"
    env = {
        **os.environ,
        "PYTHONPATH": str(_ROOT / "tools"),
        "PYTEST_ADDOPTS": "",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
    }
    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-p",
            "gate_pytest",
            "-c",
            str(_ROOT / "pyproject.toml"),
            "--rootdir",
            str(suite),
            "--gate-report",
            str(path),
            *args,
            "test_mixed.py",
        ],
        cwd=suite,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert path.is_file(), run.stdout + run.stderr
    report = PytestReport.model_validate_json(path.read_bytes())
    assert run.returncode == report.exitstatus, run.stdout + run.stderr
    return report


@pytest.fixture(scope="module")
def non_oracle(mixed_suite: Path) -> PytestReport:
    return _record(mixed_suite, "non-oracle", "-m", "not oracle")


def test_recorder_keeps_selected_ids_and_each_pytest_phase(non_oracle: PytestReport) -> None:
    assert non_oracle.exitstatus == pytest.ExitCode.TESTS_FAILED
    assert non_oracle.selected == tuple(
        _PREFIX + name
        for name in (
            "test_mixed[kept[k]]",
            "test_mixed[broken::part]",
            "test_setup_skip",
            "test_teardown",
            "test_strict_xpass",
            "test_xpass",
            "test_notrun",
        )
    )
    cases = canonical_outcomes(non_oracle)["cases"]
    assert cases[_PREFIX + "test_mixed[kept[k]]"] == {
        "setup": ("passed", None),
        "call": ("passed", None),
        "teardown": ("passed", None),
    }
    assert cases[_PREFIX + "test_setup_skip"] == {
        "setup": ("skipped", "Skipped: no fixture"),
        "teardown": ("passed", None),
    }
    assert cases[_PREFIX + "test_teardown"] == {
        "setup": ("passed", None),
        "call": ("passed", None),
        "teardown": ("failed", None),
    }
    assert cases[_PREFIX + "test_notrun"] == {
        "setup": ("xfail", "[NOTRUN] do not run"),
        "teardown": ("passed", None),
    }
    assert cases[_PREFIX + "test_mixed[broken::part]"]["call"] == ("xfail", "known")
    assert cases[_PREFIX + "test_strict_xpass"]["call"] == ("strict_xpass", "strict surprise")
    assert cases[_PREFIX + "test_xpass"]["call"] == ("xpass", "non-strict surprise")
    assert all(phase.duration >= 0 for phase in non_oracle.phases)
    assert any(phase.duration > 0 for phase in non_oracle.phases)


def test_oracle_collection_and_execution_are_distinct_evidence(mixed_suite: Path) -> None:
    marker = ("-m", "oracle and not external", "test_unavailable.py")
    collected = _record(mixed_suite, "oracle-collected", *marker, "--collect-only")
    executed = _record(mixed_suite, "oracle-executed", *marker)
    nodeid = _PREFIX + "test_mixed[oracle]"
    assert executed.selected == collected.selected == (nodeid,)
    assert executed.exitstatus == collected.exitstatus == pytest.ExitCode.OK
    issues = [("test_unavailable.py", "skipped", "Skipped: no module")]
    assert canonical_outcomes(collected)["collection_issues"] == issues
    assert canonical_outcomes(executed)["collection_issues"] == issues
    assert canonical_outcomes(collected)["cases"] == {nodeid: {}}
    assert canonical_outcomes(executed)["cases"] == {
        nodeid: {"setup": ("passed", None), "call": ("passed", None), "teardown": ("passed", None)}
    }
    with pytest.raises(ValueError, match="pytest mode changed"):
        compare_reports(collected, executed)
    with pytest.raises(ValueError, match="collection-only report contains executed phases"):
        canonical_outcomes(collected.model_copy(update={"phases": executed.phases}))
    with pytest.raises(ValueError, match="pytest collection issues changed"):
        compare_reports(collected, collected.model_copy(update={"collection_issues": ()}))


def test_comparator_ignores_durations_and_case_order(non_oracle: PytestReport) -> None:
    reordered = tuple(reversed(non_oracle.selected))
    by_case = {
        nodeid: tuple(phase for phase in non_oracle.phases if phase.nodeid == nodeid)
        for nodeid in reordered
    }
    retimed = non_oracle.model_copy(
        update={
            "selected": reordered,
            "phases": tuple(
                phase.model_copy(update={"duration": phase.duration + 1})
                for nodeid in reordered
                for phase in by_case[nodeid]
            ),
        }
    )
    compare_reports(non_oracle, retimed)
    assert canonical_outcomes(non_oracle) == canonical_outcomes(retimed)


def test_comparator_rejects_outcomes_swapped_between_cases(non_oracle: PytestReport) -> None:
    swaps = {
        _PREFIX + "test_mixed[kept[k]]": _PREFIX + "test_mixed[broken::part]",
        _PREFIX + "test_mixed[broken::part]": _PREFIX + "test_mixed[kept[k]]",
    }
    phases = tuple(
        phase.model_copy(update={"nodeid": swaps.get(phase.nodeid, phase.nodeid)})
        for phase in non_oracle.phases
    )
    assert Counter(phase.outcome for phase in phases) == Counter(
        phase.outcome for phase in non_oracle.phases
    )
    with pytest.raises(ValueError, match=r"pytest phase outcomes changed.*broken::part"):
        compare_reports(non_oracle, non_oracle.model_copy(update={"phases": phases}))


def test_comparator_rejects_missing_and_duplicate_phases(non_oracle: PytestReport) -> None:
    missing = non_oracle.model_copy(update={"phases": non_oracle.phases[1:]})
    with pytest.raises(ValueError, match=r"incomplete or out-of-order phases.*kept"):
        compare_reports(non_oracle, missing)

    # Replace the missing setup with another case's setup to restore all totals.
    other_setup = non_oracle.phases[3]
    duplicate = non_oracle.model_copy(update={"phases": (other_setup, *missing.phases)})
    assert Counter(phase.outcome for phase in duplicate.phases) == Counter(
        phase.outcome for phase in non_oracle.phases
    )
    with pytest.raises(ValueError, match=r"duplicate phase setup.*broken::part"):
        compare_reports(non_oracle, duplicate)


def test_comparator_checks_exact_selected_ids(non_oracle: PytestReport) -> None:
    old, *other = non_oracle.selected
    new = _PREFIX + "test_mixed[kept]"
    with pytest.raises(ValueError, match="duplicate selected node ID"):
        canonical_outcomes(non_oracle.model_copy(update={"selected": (other[0], *other)}))
    phases = tuple(
        phase.model_copy(update={"nodeid": new}) if phase.nodeid == old else phase
        for phase in non_oracle.phases
    )
    with pytest.raises(ValueError, match="phase for unselected node ID"):
        compare_reports(non_oracle, non_oracle.model_copy(update={"phases": phases}))
    with pytest.raises(ValueError, match=r"pytest selection changed: missing.*unexpected"):
        compare_reports(
            non_oracle, non_oracle.model_copy(update={"selected": (new, *other), "phases": phases})
        )
