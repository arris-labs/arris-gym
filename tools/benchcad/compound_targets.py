"""Capture controls for BenchCAD's compound STEP paths and measure their geometry."""

from __future__ import annotations

import argparse
import gzip
import json
import subprocess
import sys
from pathlib import Path

from arris_gym.census import benchcad
from arris_gym.sandbox._run import DEFAULT_TIMEOUT, check_timeout
from arris_gym.sandbox._target import step_sha256
from arris_gym.sandbox._zygote import ENVIRONMENT

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchcad._bundle import _ORACLE_LOCK, _UPSTREAM_COMMIT, _sha
from benchcad._compound_audit import _audit_capture
from benchcad._compound_capture import _DEFAULT_WORKERS, _capture_compounds, _corpus
from benchcad._compound_replay import _replay_compounds
from benchcad._compound_upstream import _trace_render, _trace_score
from benchcad.vision2code import Upstream, open_upstream

_FIXTURES = Path(__file__).resolve().parents[2] / "tests/fixtures"
_CONTROLS = _FIXTURES / "benchcad-compound-targets/controls"
_C2_ORACLE = _FIXTURES / "c2/benchcad/oracle.jsonl.gz"
_BALL_KNOB = "ball_knob_000027_s20260506"
_HINGE = "hinge_000013_s20260506"
_REAL = (_BALL_KNOB, _HINGE)
_PROGRAMS = ("boxes", "box-large", "box-occurrence", "box-small", *_REAL)
_SCORE_PAIRS = {
    "both": ("boxes", "boxes"),
    "omit-large": ("boxes", "box-small"),
    "omit-small": ("boxes", "box-large"),
    "placed": ("boxes", "box-occurrence"),
    _BALL_KNOB: (_BALL_KNOB, _BALL_KNOB),
    _HINGE: (_HINGE, _HINGE),
}


def _oracle_controls() -> dict[str, dict[str, str | int]]:
    expected: dict[str, dict[str, str | int]] = {}
    with gzip.open(_C2_ORACLE, "rt", encoding="utf-8") as rows:
        for line in rows:
            row = json.loads(line)
            stem = row["stem"]
            if stem in _REAL:
                report = row["report"]
                if (
                    row["revision"] != benchcad.REVISION
                    or row["licence"] != benchcad.LICENCE
                    or report["status"] != "ok"
                    or stem in expected
                ):
                    raise ValueError(f"C2 oracle row differs at {stem}")
                expected[stem] = {
                    "family": row["family"],
                    "licence": row["licence"],
                    "revision": row["revision"],
                    "source": benchcad.REPO,
                    "program_sha256": report["program_sha256"],
                    "oracle_step_sha256": report["step_sha256"],
                    "oracle_pieces": report["measures"]["solids"],
                }
    if sorted(expected) != sorted(_REAL):
        raise ValueError("the C2 oracle lacks the selected compound controls")
    return expected


def _capture_controls(upstream: Upstream, out: Path) -> None:
    expected = _oracle_controls()
    programs = {name: (_CONTROLS / f"{name}.py").read_bytes() for name in _PROGRAMS}
    for stem, reference in expected.items():
        if _sha(programs[stem]) != reference["program_sha256"]:
            raise ValueError(f"C2 oracle program hash differs at {stem}")
    out.mkdir(parents=True)

    exports: dict[str, bytes] = {}
    observations = {}
    for name, program in programs.items():
        step = upstream.export(program)
        mesh, png = _trace_render(upstream, step)
        exports[name] = step
        (out / f"{name}.step.gz").write_bytes(gzip.compress(step, mtime=0))
        (out / f"{name}.png").write_bytes(png)
        observations[name] = {
            "provenance": expected.get(
                name,
                {
                    "source": "arris-gym",
                    "licence": "MIT OR Apache-2.0",
                    "program_sha256": _sha(program),
                },
            ),
            "file_sha256": _sha(step),
            "step_sha256": step_sha256(step.decode()),
            "render_sha256": _sha(png),
            "render_mesh": mesh.model_dump(mode="json"),
        }

    scores = {
        name: {
            "target": target,
            "candidate": candidate,
            **_trace_score(upstream, exports[target], exports[candidate]).model_dump(mode="json"),
        }
        for name, (target, candidate) in _SCORE_PAIRS.items()
    }
    evidence = {
        "upstream_commit": _UPSTREAM_COMMIT,
        "oracle_lock_sha256": _sha(_ORACLE_LOCK.read_bytes()),
        "exports": observations,
        "scores": scores,
    }
    (out / "evidence.json").write_text(
        json.dumps(evidence, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _capture_geometry(out: Path) -> None:
    # Fork the geometry workers from the same single-threaded interpreter
    # environment as the zygote, even when the caller has imported NumPy.
    subprocess.run(
        [
            sys.executable,
            "-s",
            "-P",
            str(Path(__file__).with_name("_compound_geometry.py")),
            str(_CONTROLS.parent),
            str(out),
        ],
        env=ENVIRONMENT,
        check=True,
    )


def _parse_timeout(value: str) -> float:
    timeout = float(value)
    try:
        check_timeout(timeout)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    return timeout


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    controls = commands.add_parser("controls", help="capture the six compound STEP controls")
    controls.add_argument("--upstream", type=Path, required=True)
    controls.add_argument("--out", type=Path, required=True)
    geometry = commands.add_parser("geometry", help="measure the frozen STEP controls in arris")
    geometry.add_argument("--out", type=Path, required=True)
    capture = commands.add_parser("capture", help="freeze the pinned C2 compound STEP targets")
    capture.add_argument("--upstream", type=Path, required=True)
    capture.add_argument("--out", type=Path, required=True)
    capture.add_argument("--workers", type=int, default=_DEFAULT_WORKERS)
    capture.add_argument("--stem", action="append", help="restrict to these compound IDs")
    capture.add_argument("--parquet", type=Path, nargs="+", help="read pinned corpus files locally")
    audit = commands.add_parser(
        "audit", help="check the capture's missing and unmatched mesh traces"
    )
    audit.add_argument("--upstream", type=Path, required=True)
    audit.add_argument("--bundle", type=Path, required=True)
    audit.add_argument("--out", type=Path, required=True)
    replay = commands.add_parser("replay", help="preflight frozen compound STEP targets offline")
    replay.add_argument("--bundle", type=Path, required=True)
    replay.add_argument("--out", type=Path, required=True)
    replay.add_argument("--stem", action="append", help="restrict to these manifest IDs")
    replay.add_argument(
        "--target-timeout",
        type=_parse_timeout,
        default=DEFAULT_TIMEOUT,
        metavar="SECONDS",
        help="shared deadline for both workers per target (default: %(default)s seconds)",
    )
    args = parser.parse_args()
    if args.command == "geometry":
        _capture_geometry(args.out)
    elif args.command == "capture":
        cohort, programs = _corpus(_C2_ORACLE.parent, args.parquet, args.stem)
        with open_upstream(args.upstream) as upstream:
            _capture_compounds(upstream, cohort, programs, args.out, args.workers)
    elif args.command == "audit":
        with open_upstream(args.upstream) as upstream:
            _audit_capture(upstream, args.bundle, args.out)
    elif args.command == "replay":
        _replay_compounds(
            args.bundle, args.out, _C2_ORACLE.parent, args.stem, target_timeout=args.target_timeout
        )
    else:
        with open_upstream(args.upstream) as upstream:
            _capture_controls(upstream, args.out)


if __name__ == "__main__":
    _main()
