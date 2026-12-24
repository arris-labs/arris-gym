"""Exercise the split gate's comparison against evidence from real pytest sessions."""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from textwrap import dedent

import pytest

import compare_gate
from gate_pytest import PhaseReport, PytestReport, canonical_outcomes, compare_reports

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


@pytest.mark.parametrize(
    ("fault", "diagnostic"),
    [
        ("none", ""),
        ("slower", "grouped-first (2.500s) did not beat serial-second (2.000s)"),
        ("skip", "grouped-first pytest: pytest phase outcomes changed"),
        ("missing-stage", "grouped-first: incomplete gate stages"),
    ],
)
def test_gate_comparison_validates_complete_pairs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fault: str, diagnostic: str
) -> None:
    out = tmp_path / "pairs"
    monkeypatch.setattr(compare_gate, "_ROOT", tmp_path)
    monkeypatch.setattr(compare_gate, "_git_state", lambda: "fixture-sha")
    monkeypatch.setattr(sys, "argv", ["compare_gate.py", "--out", str(out)])
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    stages = (
        "adr-index",
        "lock",
        "workflows",
        "layers",
        "fixtures",
        "bash-guard",
        "pre-commit",
        "release-check",
        "arris-api",
        "ruff-format",
        "ruff-lint",
        "mypy-coverage",
        "mypy",
        "mypy-cadrecode-inference",
        "pytest",
        "collect-oracle",
    )

    def capture(log_path: Path, env: dict[str, str]) -> tuple[int, float]:
        assert Path(env["ARRIS_GATE_ASSIGNMENTS"]) == _ROOT / "tools/gate-groups.json"
        assert int(env["ARRIS_GATE_CAP"]) == min(3, len(os.sched_getaffinity(0)))
        directory = Path(env["ARRIS_GATE_EVIDENCE"])
        injected = fault if directory.name == "grouped-first" else "none"
        log_path.write_text(
            "".join(
                f"gate: {stage}\ngate: {stage} elapsed=0s\n"
                for stage in stages
                if (injected, stage) != ("missing-stage", "fixtures")
            )
            + "gate: green\n",
            encoding="utf-8",
        )
        nodeid = "test_part.py::test_part"
        reason = "changed reason" if injected == "skip" else "original reason"
        non_oracle = PytestReport(
            mode="run",
            selected=(nodeid,),
            collection_finished=True,
            collection_issues=(),
            phases=(
                PhaseReport(
                    nodeid=nodeid, phase="setup", outcome="skipped", reason=reason, duration=0
                ),
                PhaseReport(
                    nodeid=nodeid, phase="teardown", outcome="passed", reason=None, duration=0
                ),
            ),
            exitstatus=0,
        )
        oracle = PytestReport(
            mode="collect",
            selected=("test_oracle.py::test_oracle",),
            collection_finished=True,
            collection_issues=(),
            phases=(),
            exitstatus=0,
        )
        for stage, report in (("pytest", non_oracle), ("oracle", oracle)):
            (directory / stage).mkdir()
            (directory / stage / "report.json").write_text(
                report.model_dump_json(), encoding="utf-8"
            )
        if injected == "slower":
            return 0, 2.5
        return 0, 1.0 if env["ARRIS_GATE_MODE"] == "grouped" else 2.0

    monkeypatch.setattr(compare_gate, "_capture", capture)
    assert compare_gate._main() == int(bool(diagnostic))
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert [run["name"] for run in summary["runs"]] == [
        "serial-first",
        "grouped-second",
        "grouped-first",
        "serial-second",
    ]
    assert all(run["exitstatus"] == 0 for run in summary["runs"])
    assert len({run["outcomes_sha256"] for run in summary["runs"]}) == (2 if fault == "skip" else 1)
    assert len(summary["errors"]) == int(bool(diagnostic))
    if diagnostic:
        assert diagnostic in summary["errors"][0]
        return

    def verify(sha: str = "fixture-sha") -> int:
        monkeypatch.setattr(sys, "argv", ["compare_gate.py", "--verify", str(out), "--sha", sha])
        return compare_gate._main()

    assert verify() == 0
    assert verify("another-sha") == 1
    grouped = out / "grouped-first"
    outcomes = grouped / "outcomes.json"
    original = outcomes.read_bytes()
    outcomes.write_bytes(b"{}")
    assert verify() == 1
    assert outcomes.read_bytes() == b"{}"
    outcomes.write_bytes(original)
    report = grouped / "pytest/report.json"
    report.write_bytes(report.read_bytes().replace(b"original reason", b"modified reason"))
    assert verify() == 1
    report.unlink()
    assert verify() == 1


def _group_suite(tmp_path: Path, sources: dict[str, str]) -> Path:
    suite = tmp_path / "suite"
    suite.mkdir()
    (suite / "pyproject.toml").write_bytes((_ROOT / "pyproject.toml").read_bytes())
    for name, source in sources.items():
        path = suite / "tests" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(dedent(source), encoding="utf-8")
    return suite


def _group_command(suite: Path, groups: dict[str, list[str]], cap: int) -> list[str]:
    assignments = suite / "groups.json"
    assignments.write_text(json.dumps(groups), encoding="utf-8")
    return [
        sys.executable,
        str(_ROOT / "tools/gate_groups.py"),
        "--out",
        "evidence",
        "--assignments",
        str(assignments),
        "--cap",
        str(cap),
    ]


def _group_env() -> dict[str, str]:
    return {**os.environ, "PYTEST_ADDOPTS": "", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}


def _group_report(suite: Path, name: str = "report.json") -> PytestReport:
    return PytestReport.model_validate_json((suite / "evidence" / name).read_bytes())


@contextmanager
def _background_groups(
    suite: Path, groups: dict[str, list[str]], cap: int
) -> Iterator[subprocess.Popen[bytes]]:
    with (suite / "scheduler.log").open("wb") as log:
        process = subprocess.Popen(
            _group_command(suite, groups, cap),
            env=_group_env(),
            cwd=suite,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            yield process
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def _wait_for(path: Path, content: str, process: subprocess.Popen[bytes]) -> str:
    deadline = time.monotonic() + 30
    while process.poll() is None and time.monotonic() < deadline:
        if path.is_file() and content in (value := path.read_text()):
            return value
        time.sleep(0.01)
    raise AssertionError(f"missing {content!r} in {path} (scheduler exit {process.poll()})")


@pytest.mark.skipif(len(os.sched_getaffinity(0)) < 2, reason="needs two concurrent groups")
def test_group_scheduler_keeps_modules_whole_and_reports_completion_order(tmp_path: Path) -> None:
    suite = _group_suite(
        tmp_path,
        {
            "conftest.py": """\
            import os
            from pathlib import Path
            import tempfile
            import time
            import pytest
            from hypothesis import settings

            @pytest.fixture
            def wait_for():
                def wait(file):
                    deadline = time.monotonic() + 30
                    while not Path(file).exists():
                        assert time.monotonic() < deadline, file
                        time.sleep(0.01)
                return wait

            @pytest.fixture
            def private_paths(tmp_path, pytestconfig):
                temporary = Path(tempfile.gettempdir())
                hypothesis = Path(os.environ["HYPOTHESIS_STORAGE_DIRECTORY"])
                pytestconfig.cache.set("gate/check", True)
                settings.get_profile("default").database.save(b"gate", b"group")
                group = temporary.parent.name
                assert temporary == Path.cwd() / "evidence" / group / "tmp"
                assert hypothesis == temporary.parent / "hypothesis"
                assert b"group" in [file.read_bytes() for file in hypothesis.glob("examples/*/*")]
                assert tmp_path.is_relative_to(temporary.parent / "pytest-tmp")
                assert (temporary.parent / "pytest-cache/v/gate/check").read_text() == "true"
        """,
            "test_slow.py": """\
            from pathlib import Path
            import pytest

            @pytest.fixture(scope="module")
            def once():
                with Path("slow-started").open("x"):
                    pass
                yield
                Path("slow-teardown").touch()

            @pytest.mark.parametrize("value", [
                pytest.param(1, id="kept[k]::part"),
                pytest.param(2, id="oracle", marks=pytest.mark.oracle),
                pytest.param(3, id="kept-again"),
            ])
            def test_slow(once, wait_for, private_paths, value):
                assert value in (1, 3)
                wait_for("release-slow")
        """,
            "test_fast.py": """\
            from pathlib import Path

            def test_fast(wait_for, private_paths):
                Path("fast-started").touch()
                wait_for("release-fast")
        """,
            "test_new.py": """\
            from pathlib import Path

            def test_new(private_paths):
                assert Path("release-fast").exists()
                assert not Path("slow-teardown").exists()
        """,
            "test_other.py": "def test_other(private_paths): pass\n",
            "test_unavailable.py": """\
                import pytest
                pytest.skip("no module", allow_module_level=True)
            """,
        },
    )
    groups = {"slow": ["tests/test_slow.py"], "fast": ["tests/test_fast.py"]}
    log = suite / "scheduler.log"
    with _background_groups(suite, groups, 2) as process:
        _wait_for(suite / "slow-started", "", process)
        _wait_for(suite / "fast-started", "", process)
        assert not (suite / "evidence/default").exists()
        (suite / "release-fast").touch()
        _wait_for(log, "gate pytest: default: passed", process)
        (suite / "release-slow").touch()
        assert process.wait(timeout=30) == 0, log.read_text()
    output = log.read_text()
    assert (
        output.index("fast: passed")
        < output.index("default: passed")
        < output.index("slow: passed")
    )
    assert "summary: collection=green, slow=green, fast=green, default=green" in output
    assert (suite / "slow-teardown").is_file()
    reference = _group_report(suite, "collection/report.json")
    merged = _group_report(suite)
    assert (
        merged.selected
        == reference.selected
        == (
            "tests/test_fast.py::test_fast",
            "tests/test_new.py::test_new",
            "tests/test_other.py::test_other",
            "tests/test_slow.py::test_slow[kept[k]::part]",
            "tests/test_slow.py::test_slow[kept-again]",
        )
    )
    assert tuple(canonical_outcomes(merged)["cases"]) == tuple(sorted(reference.selected))
    assert merged.collection_issues == reference.collection_issues
    assert merged.collection_issues[0].nodeid == "tests/test_unavailable.py"
    assert _group_report(suite, "default/report.json").selected == reference.selected[1:3]


def test_group_scheduler_bounds_requested_cap_by_cpu_affinity(tmp_path: Path) -> None:
    suite = _group_suite(
        tmp_path,
        {
            "test_benchcad_compound_replay.py": "def test_compound(): pass\n",
            "test_new.py": "def test_new(): pass\n",
        },
    )
    one_cpu = """\
import os
import sys

os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
os.execv(sys.argv[1], sys.argv[1:])
"""
    run = subprocess.run(
        [sys.executable, "-c", one_cpu, *_group_command(suite, {}, 64)],
        env=_group_env(),
        cwd=suite,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run.returncode == 0, run.stdout + run.stderr
    summary = json.loads((suite / "evidence/summary.json").read_text())
    assert summary["cap"] == summary["cpu_count"] == 1
    assert "summary: collection=green, compound=green, default=green" in run.stdout
    assert _group_report(suite, "compound/report.json").selected == (
        "tests/test_benchcad_compound_replay.py::test_compound",
    )


@pytest.mark.parametrize(
    ("source", "diagnostic"),
    [
        pytest.param(
            """\
        import os
        from pathlib import Path

        if Path(os.environ["TMPDIR"]).parent.name == "broken":
            raise RuntimeError("injected collection error")

        def test_collected():
            pass
        """,
            "injected collection error",
            id="collection",
        ),
        pytest.param(
            """\
        import pytest

        @pytest.mark.xfail(reason="injected strict XPASS")
        def test_xpass():
            pass
        """,
            "[XPASS(strict)] injected strict XPASS",
            id="strict-xpass",
        ),
        pytest.param(
            """\
        import atexit

        def test_lose_report(pytestconfig):
            atexit.register(pytestconfig.getoption("--gate-report").unlink)
        """,
            "pytest exit 0, invalid report",
            id="lost-report",
        ),
        pytest.param(
            """\
        import os

        def test_child_exit():
            os._exit(17)
        """,
            "pytest exit 17, invalid report",
            id="failed-child",
        ),
        pytest.param(
            """\
        import os
        from pathlib import Path
        import pytest

        group = Path(os.environ["TMPDIR"]).parent.name

        @pytest.mark.parametrize("value", [pytest.param(1, id=f"{group}::id[k]")])
        def test_id(value):
            assert value
        """,
            "selection changed: missing ['tests/test_broken.py::test_id[collection::id[k]]']",
            id="selection",
        ),
    ],
)
def test_group_failure_is_reported_with_completed_siblings(
    tmp_path: Path, source: str, diagnostic: str
) -> None:
    suite = _group_suite(
        tmp_path,
        {
            "test_broken.py": source,
            "test_sibling.py": "def test_sibling(): pass\n",
        },
    )
    run = subprocess.run(
        _group_command(suite, {"broken": ["tests/test_broken.py"]}, 1),
        env=_group_env(),
        cwd=suite,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run.returncode == 1, run.stdout + run.stderr
    assert diagnostic in run.stdout
    assert run.stdout.index(diagnostic) < run.stdout.index("default: passed")
    assert "summary: collection=green, broken=red, default=green" in run.stdout
    assert _group_report(suite, "default/report.json").selected == (
        "tests/test_sibling.py::test_sibling",
    )
    summary = json.loads((suite / "evidence/summary.json").read_text())
    assert summary["first_failure_seconds"] > 0


def _isolated_git_env() -> dict[str, str]:
    # A linked worktree's commit hook exports an absolute GIT_DIR.
    env = _group_env()
    for key in subprocess.check_output(
        ["git", "rev-parse", "--local-env-vars"], text=True
    ).splitlines():
        env.pop(key, None)
    return env


def test_gate_suite_preserves_linked_worktree_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    parent = tmp_path / "parent"
    linked = tmp_path / "linked"
    clean = _isolated_git_env()
    subprocess.run(["git", "init", "-q", str(parent)], env=clean, check=True)
    git = ["git", "-C", str(parent), "-c", "user.name=test", "-c", "user.email=test@example.org"]
    subprocess.run([*git, "commit", "--allow-empty", "-qm", "base"], env=clean, check=True)
    subprocess.run([*git, "worktree", "add", "-q", "--detach", str(linked)], env=clean, check=True)
    config = parent / ".git/config"
    before = config.read_bytes()
    git_dir = (linked / ".git").read_text().strip().removeprefix("gitdir: ")
    monkeypatch.setenv("GIT_DIR", git_dir)
    monkeypatch.setenv("GIT_INDEX_FILE", str(Path(git_dir) / "index"))
    suite = _group_suite(tmp_path, {})
    env = _gate_env(suite, tmp_path)
    assert config.read_bytes() == before
    assert (suite / ".git/config").is_file()
    assert "GIT_DIR" not in env
    assert "GIT_INDEX_FILE" not in env


def _gate_env(suite: Path, tmp_path: Path) -> dict[str, str]:
    env = _isolated_git_env()
    subprocess.run(["git", "init", "--quiet"], cwd=suite, env=env, check=True)
    tools_path = suite / "tools"
    tools_path.mkdir()
    for filename in ("gate.sh", "gate_groups.py", "gate_pytest.py", "gate-groups.json"):
        shutil.copy2(_ROOT / "tools" / filename, tools_path)
    (tools_path / "check-adr-index.py").touch()
    for filename in (
        "check-fixtures.sh",
        "bash-guard-test.sh",
        "pre-commit-test.sh",
        "release-check-test.sh",
    ):
        (tools_path / filename).symlink_to("/usr/bin/true")
    oracle_python = tools_path / "oracle/.venv/bin/python"
    oracle_python.parent.mkdir(parents=True)
    oracle_python.symlink_to(sys.executable)
    uv = tmp_path / "uv"
    uv.write_text(
        """#!/usr/bin/env bash
if [ "$1" = run ] && [ "$3" = pytest ]; then
  shift 3
  exec "$GATE_TEST_PYTHON" -m pytest "$@"
fi
if [ "$1" = run ] && [ "$3" = python ] && [ "$4" = tools/gate_groups.py ]; then
  shift 3
  exec "$GATE_TEST_UV" run --offline --no-project --python "$GATE_TEST_PYTHON" "$@"
fi
""",
        encoding="utf-8",
    )
    uv.chmod(0o755)
    temporary = tmp_path / "temp"
    temporary.mkdir()
    real_uv = shutil.which("uv")
    assert real_uv is not None
    return {
        **{key: value for key, value in env.items() if not key.startswith("ARRIS_GATE_")},
        "PATH": os.pathsep.join((str(tmp_path), os.environ["PATH"])),
        "TMPDIR": str(temporary),
        "GATE_TEST_PYTHON": sys.executable,
        "GATE_TEST_UV": real_uv,
    }


@pytest.mark.parametrize(
    ("exitstatus", "mode", "keep_evidence"),
    [
        pytest.param(0, None, False, id="default-green"),
        pytest.param(1, None, False, id="default-red"),
        pytest.param(1, None, True, id="recorded-red"),
        pytest.param(0, "serial", True, id="serial-green"),
    ],
)
def test_gate_keeps_running_through_the_offline_oracle_stage(
    tmp_path: Path, exitstatus: int, mode: str | None, keep_evidence: bool
) -> None:
    passes = exitstatus == 0
    suite = _group_suite(
        tmp_path,
        {
            "test_broken.py": f"""\
                def test_group_assertion(tmp_path):
                    (tmp_path / "scratch").touch()
                    assert {passes}
                """,
            "test_cq.py": "def test_long_group(): pass\n",
            "test_oracle.py": f"""\
                import pytest

                @pytest.mark.oracle
                @pytest.mark.external
                def test_external_oracle_is_excluded():
                    assert False

                @pytest.mark.oracle
                def test_offline_oracle():
                    assert {passes}
                """,
        },
    )
    env = _gate_env(suite, tmp_path)
    temporary = Path(env["TMPDIR"])
    evidence = tmp_path / "evidence"
    if keep_evidence:
        env["ARRIS_GATE_EVIDENCE"] = str(evidence)
    if mode is not None:
        env["ARRIS_GATE_MODE"] = mode
    run = subprocess.run(
        ["tools/gate.sh"],
        cwd=suite,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert run.returncode == exitstatus, run.stdout + run.stderr
    if passes:
        assert run.stdout.splitlines()[-1] == "gate: green"
        assert "gate: pytest-oracle elapsed=" in run.stdout
    else:
        assert "gate: RED: pytest pytest-oracle" in run.stderr
        assert "FAILED tests/test_broken.py::test_group_assertion" in run.stdout
        assert "FAILED tests/test_oracle.py::test_offline_oracle" in run.stdout
    if mode is None:
        verdict = "green" if passes else "red"
        assert f"summary: collection=green, long=green, default={verdict}" in run.stdout
    else:
        assert "gate pytest:" not in run.stdout
    if keep_evidence:
        oracle = PytestReport.model_validate_json((evidence / "oracle/report.json").read_bytes())
        assert oracle.selected == ("tests/test_oracle.py::test_offline_oracle",)
        assert oracle.exitstatus == exitstatus
        pytest_report = PytestReport.model_validate_json(
            (evidence / "pytest/report.json").read_bytes()
        )
        assert pytest_report.selected == (
            "tests/test_broken.py::test_group_assertion",
            "tests/test_cq.py::test_long_group",
        )
    if mode is None and not passes:
        if not keep_evidence:
            (evidence,) = temporary.iterdir()
            assert f"gate: pytest evidence at {evidence}" in run.stdout
        summary = json.loads((evidence / "pytest/summary.json").read_text())
        assert summary["cap"] == min(3, len(os.sched_getaffinity(0)))
        default = evidence / "pytest/default"
        assert (
            "FAILED tests/test_broken.py::test_group_assertion"
            in (default / "pytest.log").read_text()
        )
        assert (default / "report.json").is_file()
        assert (default / "pytest-tmp").exists() is keep_evidence
        if not keep_evidence:
            assert {path.name for path in default.iterdir()} == {"report.json", "pytest.log"}
    else:
        assert not list(temporary.iterdir())


def _blocking_suite(tmp_path: Path) -> Path:
    return _group_suite(
        tmp_path,
        {
            "test_blocked.py": """\
            import os
            from pathlib import Path
            import subprocess
            import sys
            import time

            def test_blocked():
                child = subprocess.Popen(
                    [sys.executable, "-c", "import time; time.sleep(60)"],
                    start_new_session=True,
                )
                Path("running").write_text(f"{os.getpid()} {child.pid} ready")
                time.sleep(60)
        """,
            "test_completed.py": "def test_completed(): pass\n",
        },
    )


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM])
def test_group_interruption_reaps_pytest_and_detached_child(tmp_path: Path, signum: int) -> None:
    suite = _blocking_suite(tmp_path)
    groups = {"completed": ["tests/test_completed.py"]}
    with _background_groups(suite, groups, 1) as process:
        running = _wait_for(suite / "running", "ready", process)
        pids = [int(pid) for pid in running.split()[:2]]
        process.send_signal(signum)
        assert process.wait(timeout=15) == 128 + signum, (suite / "scheduler.log").read_text()
        for pid in pids:
            with pytest.raises(ProcessLookupError):
                os.kill(pid, 0)
    assert "completed: passed" in (suite / "scheduler.log").read_text()
    assert _group_report(suite, "completed/report.json").exitstatus == 0


def _parent_pid(pid: int) -> int:
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("PPid:"):
            return int(line.split()[1])
    raise AssertionError(f"missing PPid for process {pid}")


@pytest.mark.parametrize("signum", [signal.SIGINT, signal.SIGTERM])
def test_gate_interruption_reaps_the_uv_process_tree(
    tmp_path: Path, signum: signal.Signals
) -> None:
    suite = _blocking_suite(tmp_path)
    env = _gate_env(suite, tmp_path)
    log_path = suite / "gate.log"
    with (
        log_path.open("wb") as log,
        subprocess.Popen(
            ["tools/gate.sh"],
            cwd=suite,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        ) as gate,
    ):
        scheduler_fd = None
        try:
            running = _wait_for(suite / "running", "ready", gate)
            pytest_pid, detached_pid = [int(pid) for pid in running.split()[:2]]
            scheduler_pid = _parent_pid(pytest_pid)
            scheduler_fd = os.pidfd_open(scheduler_pid)
            uv_pid = _parent_pid(scheduler_pid)
            assert _parent_pid(uv_pid) == gate.pid
            gate.send_signal(signum)
            assert gate.wait(timeout=10) == 128 + signum, log_path.read_text()
            for pid in (uv_pid, scheduler_pid, pytest_pid, detached_pid):
                with pytest.raises(ProcessLookupError):
                    os.kill(pid, 0)
        finally:
            if scheduler_fd is not None:
                # Clean up the scheduler even if the gate exited without signaling it.
                with suppress(ProcessLookupError):
                    signal.pidfd_send_signal(scheduler_fd, signal.SIGTERM)
                os.close(scheduler_fd)
            if gate.poll() is None:
                try:
                    gate.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    gate.kill()
    output = log_path.read_text()
    assert f"gate pytest: interrupted by {signum.name}" in output
    assert "gate: pytest-oracle" not in output
    assert "gate: collect-oracle" not in output
