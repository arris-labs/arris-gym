"""Stand in for the oracle processes without executing the received program."""

import json
import os
import subprocess
import sys
from pathlib import Path

import cadrille
from arris_gym.sandbox._isolate import Ending, EndKind
from arris_gym.sandbox._zygote import Outcome


class MockZygote:
    def __enter__(self):
        self.process = subprocess.Popen(
            [sys.executable, "-c", "import sys; sys.stdin.buffer.read()"],
            stdin=subprocess.PIPE,
        )
        return self

    def __exit__(self, *_):
        self.process.communicate(timeout=10)


class MockOracle:
    def __init__(self, zygote, _):
        self.zygote = zygote

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def run(self, _program, *, timeout):
        dispatch = Path(os.environ["CADRILLE_TEST_FROZEN"]) / "mesh-dispatch.jsonl"
        with subprocess.Popen([sys.executable, "-c", "import signal; signal.pause()"]) as worker:
            with dispatch.open("a", encoding="utf-8") as log:
                log.write(json.dumps({"zygote": self.zygote.process.pid, "worker": worker.pid}) + "\n")
            try:
                code = worker.wait(timeout=timeout)
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()
        return Outcome(Ending(EndKind.SIGNALLED, -code, True), b"", overflow=False)


cadrille.Zygote = MockZygote
cadrille.oracle_run.OracleZygote = MockOracle
cadrille.prediction_mesh_spec = lambda: None
