"""Trusted test zygote with controlled comparison worker failures."""

from __future__ import annotations

import os
import sys
from unittest.mock import patch

import arris

from arris_gym.sandbox import _comparison, _zygote

EXIT_MARKER = b"controlled comparison exit"
EXIT_CODE = 17
READBACK_MARKER = b"controlled readback refusal\0"
READBACK_MESSAGE = "native body refused\n  face 3"
READBACK_ENTITY = "+f3"
WRITE_MARKER = b"controlled JSON write refusal\0"
WRITE_MESSAGE = "native JSON write refused\n  face 0"
TRIM_MARKER = b"controlled trim query refusal\0"
TRIM_MESSAGE = "native trim query refused\n  face 0"

_MODEL = arris.Model


class _FaultModel:
    def __init__(self) -> None:
        self._model = _MODEL()
        self._fail_write = False
        self._fail_trim = False

    def read_body(self, data: bytes) -> arris.Imported:
        if data.startswith(READBACK_MARKER):
            error = arris.BodyPrecisionError(READBACK_MESSAGE)
            error.entity = READBACK_ENTITY
            raise error
        self._fail_write = data.startswith(WRITE_MARKER)
        self._fail_trim = data.startswith(TRIM_MARKER)
        return self._model.read_body(data.removeprefix(WRITE_MARKER).removeprefix(TRIM_MARKER))

    def check(self, body: arris.Body, level: str) -> arris.Report:
        return self._model.check(body, level)

    def write_body_json(self, body: arris.Body) -> str:
        if self._fail_write:
            error = arris.StaleHandleError(WRITE_MESSAGE)
            error.entity = next(face for face in self._model.faces(body) if face.index == 0)
            raise error
        return self._model.write_body_json(body)

    def world_trim_images(self, body: arris.Body) -> arris.TrimEvidence:
        if self._fail_trim:
            error = arris.StaleHandleError(TRIM_MESSAGE)
            error.entity = next(face for face in self._model.faces(body) if face.index == 0)
            raise error
        return self._model.world_trim_images(body)


def _compare(payload_fd: int, result_fd: int) -> None:
    job = _comparison.ComparisonJob.model_validate_json(
        os.pread(payload_fd, os.fstat(payload_fd).st_size, 0)
    )
    if job.candidate == EXIT_MARKER:
        os._exit(EXIT_CODE)
    with patch.object(arris, "Model", _FaultModel):
        _comparison.execute(payload_fd, result_fd)


if __name__ == "__main__":
    _zygote._HANDLERS[_zygote.JobKind.COMPARE_BODIES] = _compare
    sys.exit(_zygote.main(sys.argv))
