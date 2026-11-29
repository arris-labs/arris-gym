"""The local one-shot Qwen3-VL worker and its text-and-image interface."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager, redirect_stdout
from dataclasses import asdict, dataclass
from importlib.metadata import version
from io import BytesIO
from pathlib import Path
from typing import Literal

_MODEL = "Qwen/Qwen3-VL-4B-Instruct"
_REVISION = "ebb281ec70b05090aa6165b016eac8ec08e71b17"
_LICENCE = "Apache-2.0"
_DEVICE = "cuda"
_DTYPE = "bfloat16"
_MAX_NEW_TOKENS = 2048
_DECODING = {"do_sample": False, "max_new_tokens": _MAX_NEW_TOKENS}
_RUNTIME = {
    "torch": "2.10.0+cu128",
    "torchvision": "0.25.0+cu128",
    "transformers": "4.57.6",
    "pillow": "12.1.1",
    "safetensors": "0.8.0",
    "huggingface_hub": "0.36.2",
}

_StopReason = Literal["eos", "token_cap", "unexpected"]


def _check_telemetry(count: int | None, reason: _StopReason | None) -> None:
    if count is None and reason is None:
        return
    if type(count) is not int or count < 0 or reason not in ("eos", "token_cap", "unexpected"):
        raise ValueError("invalid Qwen token telemetry")
    if (
        (reason == "eos" and not 0 < count <= _MAX_NEW_TOKENS)
        or (reason == "token_cap" and count != _MAX_NEW_TOKENS)
        or (reason == "unexpected" and count == _MAX_NEW_TOKENS)
    ):
        raise ValueError("Qwen stop reason disagrees with its token count")


def _stop_reason(generated: list[int], eos_token_id: int | list[int] | None) -> _StopReason:
    eos_ids = (eos_token_id,) if isinstance(eos_token_id, int) else eos_token_id or ()
    if generated and len(generated) <= _MAX_NEW_TOKENS and generated[-1] in eos_ids:
        return "eos"
    return "token_cap" if len(generated) == _MAX_NEW_TOKENS else "unexpected"


@dataclass(frozen=True)
class _Generation:
    raw_response: str | None
    generated_tokens: int | None
    stop_reason: _StopReason | None

    def __post_init__(self) -> None:
        if self.raw_response is not None:
            if not isinstance(self.raw_response, str):
                raise ValueError("generation worker returned an invalid response")
            self.raw_response.encode("utf-8")
        _check_telemetry(self.generated_tokens, self.stop_reason)


_Generate = Callable[[str, str, bytes], _Generation]


@contextmanager
def _model_process(python: Path) -> Iterator[Callable[[str, str, bytes], str | None]]:
    """Expose the response text to the legacy generation command."""
    with _telemetry_model_process(python) as generate:
        yield lambda system, user, render: generate(system, user, render).raw_response


@contextmanager
def _telemetry_model_process(python: Path) -> Iterator[_Generate]:
    """Keep the pinned VLM loaded once in its separate Python environment."""
    with subprocess.Popen(
        [str(python.absolute()), str(Path(__file__).resolve())],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        encoding="utf-8",
    ) as process:
        feed, responses = process.stdin, process.stdout
        assert feed is not None
        assert responses is not None

        def generate(system: str, user: str, render: bytes) -> _Generation:
            feed.write(
                json.dumps(
                    {"system": system, "user": user, "render": base64.b64encode(render).decode()}
                )
                + "\n"
            )
            feed.flush()
            line = responses.readline()
            if not line:
                raise RuntimeError(f"generation worker exited with status {process.wait()}")
            try:
                return _Generation(**json.loads(line))
            except TypeError as exc:
                raise ValueError("generation worker returned an invalid response") from exc

        try:
            yield generate
        finally:
            feed.close()
        if status := process.wait():
            raise RuntimeError(f"generation worker exited with status {status}")


def _run() -> None:
    import torch  # type: ignore[import-not-found]
    from PIL import Image  # type: ignore[import-not-found]
    from transformers import AutoProcessor, Qwen3VLForConditionalGeneration  # type: ignore[import-not-found]

    processor = AutoProcessor.from_pretrained(_MODEL, revision=_REVISION, local_files_only=True)
    model = (
        Qwen3VLForConditionalGeneration.from_pretrained(
            _MODEL, revision=_REVISION, local_files_only=True, dtype=_DTYPE
        )
        .to(_DEVICE)
        .eval()
    )
    for line in sys.stdin:
        request = json.loads(line)
        raw = None
        count = None
        reason = None
        try:
            with Image.open(BytesIO(base64.b64decode(request["render"]))) as opened:
                image = opened.convert("RGB")
            messages = [
                {"role": "system", "content": [{"type": "text", "text": request["system"]}]},
                {
                    "role": "user",
                    "content": [
                        {"type": "image", "image": image},
                        {"type": "text", "text": request["user"]},
                    ],
                },
            ]
            inputs = processor.apply_chat_template(
                messages,
                tokenize=True,
                add_generation_prompt=True,
                return_dict=True,
                return_tensors="pt",
            ).to(_DEVICE)
            with torch.inference_mode():
                tokens = model.generate(**inputs, **_DECODING)
            generated = tokens[0, inputs.input_ids.shape[1] :].tolist()
            # The pinned model's generation config supplies EOS. _DECODING
            # overrides sampling and length only.
            count = len(generated)
            reason = _stop_reason(generated, model.generation_config.eos_token_id)
            raw = processor.decode(generated, skip_special_tokens=True)
        except (OSError, RuntimeError, ValueError) as exc:
            print(f"generation failed: {exc}", file=sys.stderr)
        # Use the protocol stream even when library output goes to stderr.
        print(json.dumps(asdict(_Generation(raw, count, reason))), file=sys.__stdout__, flush=True)


if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        for package, expected in _RUNTIME.items():
            actual = version(package)
            if actual != expected:
                raise RuntimeError(f"generation needs {package} {expected}, found {actual}")
        _run()
