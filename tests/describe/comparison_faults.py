"""Trusted test zygote that exits one comparison worker on a marker payload."""

from __future__ import annotations

import os
import sys

from arris_gym.sandbox import _comparison, _zygote

EXIT_MARKER = b"controlled comparison exit"
EXIT_CODE = 17


def _compare(payload_fd: int, result_fd: int) -> None:
    job = _comparison.ComparisonJob.model_validate_json(
        os.pread(payload_fd, os.fstat(payload_fd).st_size, 0)
    )
    if job.candidate == EXIT_MARKER:
        os._exit(EXIT_CODE)
    _comparison.execute(payload_fd, result_fd)


if __name__ == "__main__":
    _zygote._HANDLERS[_zygote.JobKind.COMPARE_BODIES] = _compare
    sys.exit(_zygote.main(sys.argv))
