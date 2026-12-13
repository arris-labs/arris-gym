"""Run the pinned CAD-Recode decoder on frozen point clouds, without executing its output."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

_SETTINGS = Path(__file__).with_name("settings.json")


def _assets(assets: Path, settings: dict[str, Any], *, fetch: bool) -> None:
    for kind in ("checkpoint", "tokenizer"):
        source = settings[kind]
        directory = assets / kind
        for filename, pin in source["files"].items():
            path = directory / filename
            if fetch and not path.is_file():
                from huggingface_hub import hf_hub_download

                hf_hub_download(
                    source["repository"],
                    filename,
                    revision=source["revision"],
                    local_dir=path.parent,
                )
            with path.open("rb") as asset:
                if hashlib.file_digest(asset, "sha256").hexdigest() != pin:
                    raise ValueError(f"{path} differs from its pinned SHA-256")
        if extras := sorted(
            item.name
            for item in directory.iterdir()
            if item.name not in source["files"] and item.name != ".cache"
        ):
            raise ValueError(f"{directory} contains unpinned files: {extras}")


def _decoder(assets: Path, settings: dict[str, Any]) -> Callable[[bytes], bytes]:
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    import torch
    from safetensors import safe_open
    from torch.nn import functional as nn
    from transformers import AutoTokenizer, Qwen2ForCausalLM

    torch.manual_seed(settings["seed"])
    torch.use_deterministic_algorithms(True)
    device = settings["device"]
    point_dtype = getattr(torch, settings["point_encoder_dtype"])
    decoder_dtype = getattr(torch, settings["decoder_dtype"])
    checkpoint = assets / "checkpoint"
    tokenizer = AutoTokenizer.from_pretrained(
        assets / "tokenizer",
        pad_token=settings["pad_token"],
        padding_side="left",
        local_files_only=True,
        trust_remote_code=False,
    )
    model, loading = Qwen2ForCausalLM.from_pretrained(
        checkpoint,
        local_files_only=True,
        use_safetensors=True,
        torch_dtype=decoder_dtype,
        attn_implementation=settings["attention"],
        output_loading_info=True,
    )
    weight_key = "point_encoder.projection.weight"
    bias_key = "point_encoder.projection.bias"
    expected_loading = {
        "missing_keys": [],
        "unexpected_keys": [bias_key, weight_key],
        "mismatched_keys": [],
        "error_msgs": [],
    }
    if {key: sorted(value) for key, value in loading.items()} != expected_loading:
        raise ValueError(f"checkpoint weights differ from the original architecture: {loading}")
    model.eval().to(device)

    # Keep the encoder in float32, as in the pinned demo. Safetensors maps CPU
    # weights and only these two tensors are moved to the GPU a second time.
    with safe_open(checkpoint / "model.safetensors", framework="pt") as weights:
        weight = weights.get_tensor(weight_key).to(device, dtype=point_dtype)
        bias = weights.get_tensor(bias_key).to(device, dtype=point_dtype)

    point_count = settings["cloud_points"]
    pad_id = tokenizer.pad_token_id
    (start_id,) = tokenizer.encode(settings["start_token"], add_special_tokens=False)
    (end_id,) = tokenizer.encode(settings["end_token"], add_special_tokens=False)
    prompt = torch.tensor([[pad_id] * point_count + [start_id]], device=device)
    mask = torch.ones_like(prompt)
    frequencies = 2 ** torch.arange(8, dtype=point_dtype, device=device)

    def decode(payload: bytes) -> bytes:
        with torch.inference_mode():
            cloud = torch.frombuffer(bytearray(payload), dtype=point_dtype)
            cloud = cloud.reshape(1, point_count, 6).to(device)
            xyz, normals = cloud[..., :3], cloud[..., 3:]
            angles = (xyz.unsqueeze(-1) * frequencies).flatten(-2)
            features = torch.cat((xyz, angles.sin(), angles.cos(), normals), dim=-1)
            points = nn.linear(features, weight, bias).to(dtype=decoder_dtype)
            embeddings = model.get_input_embeddings()(prompt)
            embeddings[:, :point_count] = points
            ids = model.generate(
                input_ids=prompt,
                inputs_embeds=embeddings,
                attention_mask=mask,
                pad_token_id=pad_id,
                eos_token_id=end_id,
                max_new_tokens=settings["max_new_tokens"],
                do_sample=settings["do_sample"],
                num_beams=settings["num_beams"],
            )
            text = tokenizer.decode(
                ids[0], skip_special_tokens=False, clean_up_tokenization_spaces=False
            )
            return text.encode("utf-8")

    return decode


def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument(
        "--fetch", action="store_true", help="Download and verify the pinned assets."
    )
    args = parser.parse_args()
    settings = json.loads(_SETTINGS.read_bytes())
    _assets(args.assets, settings, fetch=args.fetch)
    if args.fetch:
        return
    decode = _decoder(args.assets, settings)
    print("ready", flush=True)
    for line in sys.stdin.buffer:
        cloud = base64.b64decode(line.rstrip(b"\n"), validate=True)
        try:
            raw = decode(cloud)
        except (RuntimeError, ValueError) as exc:
            response = {"error": f"{type(exc).__name__}: {exc}"}
        else:
            response = {"raw": base64.b64encode(raw).decode("ascii")}
        print(json.dumps(response), flush=True)


if __name__ == "__main__":
    _main()
