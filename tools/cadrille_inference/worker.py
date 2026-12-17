"""Decode frozen Cadrille point clouds in a persistent CUDA process."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import math
import os
import struct
import sys
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TypedDict, cast

_SETTINGS = Path(__file__).with_name("settings.json")
_CHECKPOINTS = ("cadrille", "cadrille-rl")
_DEVICE = "cuda:0"
_WEIGHT = "point_encoder.projection.weight"
_BIAS = "point_encoder.projection.bias"
_XYZ = 3


class _Source(TypedDict):
    repository: str
    revision: str
    files: dict[str, str]


class _Settings(TypedDict):
    sources: dict[str, _Source]
    description: str
    cloud_points: int
    fourier_frequencies: int
    pad_id: int
    eos_ids: list[int]
    max_new_tokens: int
    prompt_ids_sha256: str


@dataclass(frozen=True)
class _Decoded:
    raw: bytes
    tokens: list[int]
    finish_reason: Literal["stop", "length"]

    def reply(self) -> dict[str, object]:
        return {
            "raw": base64.b64encode(self.raw).decode("ascii"),
            "token_count": len(self.tokens),
            "finish_reason": self.finish_reason,
        }


def _verify_source(directory: Path, source: _Source, *, fetch: bool) -> None:
    for name, digest in source["files"].items():
        path = directory / name
        if fetch and not path.is_file():
            from huggingface_hub import hf_hub_download

            hf_hub_download(
                source["repository"], name, revision=source["revision"], local_dir=directory
            )
        with path.open("rb") as asset:
            if hashlib.file_digest(asset, "sha256").hexdigest() != digest:
                raise ValueError(f"{path} differs from its pinned SHA-256")
    extras = sorted(
        path.name
        for path in directory.iterdir()
        if path.name not in source["files"] and path.name != ".cache"
    )
    if extras:
        raise ValueError(f"{directory} contains unpinned files: {extras}")


def _token_digest(ids: list[int]) -> str:
    return hashlib.sha256(struct.pack(f"<{len(ids)}I", *ids)).hexdigest()


def _decoder(assets: Path, checkpoint: str, settings: _Settings) -> Callable[[bytes], _Decoded]:
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    import torch
    from safetensors import safe_open
    from torch.nn import functional as nn
    from transformers import AutoProcessor, GenerationConfig, Qwen2VLForConditionalGeneration

    torch.use_deterministic_algorithms(True)
    point_count = settings["cloud_points"]
    processor = AutoProcessor.from_pretrained(
        assets / "processor",
        min_pixels=256 * 28 * 28,
        max_pixels=1280 * 28 * 28,
        padding_side="left",
        use_fast=False,
        local_files_only=True,
        trust_remote_code=False,
    )
    messages = [{"role": "user", "content": [{"type": "text", "text": settings["description"]}]}]
    chat = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = processor(
        text=[processor.tokenizer.pad_token * point_count + chat],
        padding=True,
        return_tensors="pt",
    )
    prompt_ids = inputs["input_ids"][0].tolist()
    mask_ids = inputs["attention_mask"][0].tolist()
    if (
        _token_digest(prompt_ids) != settings["prompt_ids_sha256"]
        or prompt_ids[:point_count] != [settings["pad_id"]] * point_count
        or mask_ids != [1] * len(prompt_ids)
    ):
        raise ValueError("the processor did not reproduce the pinned point-cloud prompt")
    prompt = inputs["input_ids"].to(_DEVICE)
    mask = inputs["attention_mask"].to(_DEVICE)

    model, loading = Qwen2VLForConditionalGeneration.from_pretrained(
        assets / checkpoint,
        local_files_only=True,
        use_safetensors=True,
        torch_dtype=torch.bfloat16,
        attn_implementation="eager",
        output_loading_info=True,
    )
    if any(loading[key] for key in ("missing_keys", "mismatched_keys", "error_msgs")) or sorted(
        loading["unexpected_keys"]
    ) != [_BIAS, _WEIGHT]:
        raise ValueError(f"checkpoint weights differ from the Cadrille architecture: {loading}")
    model.eval().to(_DEVICE)
    with safe_open(assets / checkpoint / "model.safetensors", framework="pt") as weights:
        weight = weights.get_tensor(_WEIGHT).to(_DEVICE, dtype=torch.float32)
        bias = weights.get_tensor(_BIAS).to(_DEVICE, dtype=torch.float32)
    frequencies = 2 ** torch.arange(
        settings["fourier_frequencies"], dtype=torch.float32, device=_DEVICE
    )
    generation = GenerationConfig(
        use_cache=True,
        pad_token_id=settings["pad_id"],
        eos_token_id=settings["eos_ids"],
        max_new_tokens=settings["max_new_tokens"],
        do_sample=False,
        num_beams=1,
    )

    def decode(payload: bytes) -> _Decoded:
        with torch.inference_mode():
            points = torch.frombuffer(bytearray(payload), dtype=torch.float32)
            points = points.reshape(1, point_count, _XYZ).to(_DEVICE)
            angles = (points.unsqueeze(-1) * frequencies).flatten(-2)
            features = torch.cat((points, angles.sin(), angles.cos()), dim=-1)
            embeddings = model.get_input_embeddings()(prompt)
            embeddings[:, :point_count] = nn.linear(features, weight, bias).to(dtype=torch.bfloat16)
            output = model.generate(
                input_ids=prompt,
                inputs_embeds=embeddings,
                attention_mask=mask,
                generation_config=generation,
                use_model_defaults=False,
            )[0].tolist()
        if output[: len(prompt_ids)] != prompt_ids:
            raise ValueError("the decoder changed the prompt prefix")
        tokens = output[len(prompt_ids) :]
        if tokens and tokens[-1] in settings["eos_ids"]:
            finish: Literal["stop", "length"] = "stop"
        elif len(tokens) == settings["max_new_tokens"]:
            finish = "length"
        else:
            raise ValueError("generation ended without an EOS token or the token ceiling")
        raw = processor.batch_decode(
            [tokens], skip_special_tokens=True, clean_up_tokenization_spaces=False
        )[0].encode("utf-8")
        return _Decoded(raw, tokens, finish)

    return decode


def _replies(
    requests: Iterable[bytes], decode: Callable[[bytes], _Decoded], point_count: int
) -> Iterator[dict[str, object]]:
    cloud_format = struct.Struct(f"<{point_count * _XYZ}f")
    for line in requests:
        try:
            cloud = base64.b64decode(line.rstrip(b"\n"), validate=True)
            if len(cloud) != cloud_format.size:
                raise ValueError(f"expected {cloud_format.size} bytes of float32 XYZ positions")
            if not all(map(math.isfinite, cloud_format.unpack(cloud))):
                raise ValueError("cloud contains nonfinite positions")
            yield decode(cloud).reply()
        except (RuntimeError, ValueError) as exc:
            yield {"error": f"{type(exc).__name__}: {exc}"}


def _probe_cloud() -> bytes:
    # Four eight-by-eight XY grids at distinct Z offsets.
    # All coordinates are exact binary fractions in the shared cloud frame.
    return b"".join(
        struct.pack("<3f", (2 * x - 7) / 8, (2 * y - 7) / 16, z)
        for z in (-0.375, -0.125, 0.125, 0.375)
        for y in range(8)
        for x in range(8)
    )


def _probe(assets: Path, checkpoint: str, settings: _Settings) -> None:
    start = time.monotonic()
    decode = _decoder(assets, checkpoint, settings)
    load_seconds = time.monotonic() - start
    cloud = _probe_cloud()
    timings = []
    results = []
    for _ in range(2):
        start = time.monotonic()
        results.append(decode(cloud))
        timings.append(round(time.monotonic() - start, 3))
    if results[0] != results[1]:
        raise ValueError("repeated synthetic decoding produced different bytes or tokens")
    result = results[0]
    print(
        json.dumps(
            {
                "checkpoint": checkpoint,
                "cloud_sha256": hashlib.sha256(cloud).hexdigest(),
                "prompt_ids_sha256": settings["prompt_ids_sha256"],
                "token_ids_sha256": _token_digest(result.tokens),
                "first_token_ids": result.tokens[:8],
                "last_token_ids": result.tokens[-8:],
                "raw_sha256": hashlib.sha256(result.raw).hexdigest(),
                "load_seconds": round(load_seconds, 3),
                "decode_seconds": timings,
                **result.reply(),
            },
            sort_keys=True,
        )
    )


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--checkpoint", choices=_CHECKPOINTS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fetch", action="store_true", help="Download and verify the pins.")
    mode.add_argument("--verify", action="store_true", help="Verify local pins without CUDA.")
    mode.add_argument("--probe", action="store_true", help="Decode a synthetic cloud twice.")
    args = parser.parse_args()
    settings = cast(_Settings, json.loads(_SETTINGS.read_bytes()))
    if args.checkpoint is None and not (args.fetch or args.verify):
        parser.error("--checkpoint is required for decoding")
    checkpoints = _CHECKPOINTS if args.checkpoint is None else (args.checkpoint,)
    for name in (*checkpoints, "processor"):
        _verify_source(args.assets / name, settings["sources"][name], fetch=args.fetch)
    if args.fetch or args.verify:
        return
    if args.probe:
        _probe(args.assets, args.checkpoint, settings)
        return
    decode = _decoder(args.assets, args.checkpoint, settings)
    print("ready", flush=True)
    for response in _replies(sys.stdin.buffer, decode, settings["cloud_points"]):
        print(json.dumps(response), flush=True)


if __name__ == "__main__":
    _main()
