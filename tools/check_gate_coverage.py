"""Account for production modules outside root mypy."""

import subprocess
import sys

from mypy.main import process_options

# These executables use CadQuery/OCP from the separate oracle environment.
# Keep the exemption per file so another worker needs an explicit decision.
_ORACLE = {
    "tools/oracle/benchcad_score.py",
    "tools/oracle/selftest.py",
    "tools/oracle/sketch_boundary.py",
    "tools/oracle/vision2code_worker.py",
    "tools/oracle/worker.py",
}


def uncovered(paths: set[str], separate: set[str]) -> list[str]:
    """Compare indexed sources to the locked mypy version's own file discovery."""
    sources, _ = process_options([])
    return sorted(paths - {source.path for source in sources} - separate - _ORACLE)


def main() -> int:
    """Check the indexed tree against the gate's explicit secondary mypy inputs."""
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "src/*.py", "tools/*.py"], text=True
    ).split("\0")
    missing = uncovered(set(paths[:-1]), set(sys.argv[1:]))
    for path in missing:
        print(f"{path} needs a separate mypy stage or documented exemption", file=sys.stderr)
    return int(bool(missing))


if __name__ == "__main__":
    sys.exit(main())
