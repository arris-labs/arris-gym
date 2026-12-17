from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Literal, Self

from torch import Size, Tensor, dtype

type _LoadingInfo = Mapping[str, Sequence[str] | Sequence[tuple[str, Size, Size]]]

class _Tokenizer:
    # The pinned tokenizer defines the configured padding token in its vocabulary.
    @property
    def pad_token_id(self) -> int: ...
    def encode(self, text: str, *, add_special_tokens: bool = ...) -> list[int]: ...
    def decode(
        self,
        token_ids: Tensor,
        skip_special_tokens: bool = ...,
        clean_up_tokenization_spaces: bool | None = ...,
    ) -> str: ...

class AutoTokenizer:
    @classmethod
    def from_pretrained(
        cls,
        pretrained_model_name_or_path: Path,
        *,
        pad_token: Literal["<|im_end|>"],
        padding_side: Literal["left"],
        local_files_only: Literal[True],
        trust_remote_code: Literal[False],
    ) -> _Tokenizer: ...

class Qwen2ForCausalLM:
    @classmethod
    def from_pretrained(
        cls,
        pretrained_model_name_or_path: Path,
        *,
        local_files_only: Literal[True],
        use_safetensors: Literal[True],
        torch_dtype: dtype,
        attn_implementation: str,
        output_loading_info: Literal[True],
    ) -> tuple[Self, _LoadingInfo]: ...
    def eval(self) -> Self: ...
    def to(self, device: str, /) -> Self: ...
    def get_input_embeddings(self) -> Callable[[Tensor], Tensor]: ...
    # The pinned generation config returns token IDs when using these arguments.
    def generate(
        self,
        *,
        input_ids: Tensor,
        inputs_embeds: Tensor,
        attention_mask: Tensor,
        pad_token_id: int,
        eos_token_id: int,
        max_new_tokens: int,
        do_sample: bool,
        num_beams: int,
    ) -> Tensor: ...

class _ProcessorTokenizer:
    @property
    def pad_token(self) -> str: ...

class AutoProcessor:
    tokenizer: _ProcessorTokenizer

    @classmethod
    def from_pretrained(
        cls,
        pretrained_model_name_or_path: Path,
        *,
        min_pixels: int,
        max_pixels: int,
        padding_side: Literal["left"],
        use_fast: Literal[False],
        local_files_only: Literal[True],
        trust_remote_code: Literal[False],
    ) -> Self: ...
    def apply_chat_template(
        self,
        conversation: Sequence[Mapping[str, object]],
        *,
        tokenize: Literal[False],
        add_generation_prompt: Literal[True],
    ) -> str: ...
    def __call__(
        self, *, text: list[str], padding: Literal[True], return_tensors: Literal["pt"]
    ) -> Mapping[str, Tensor]: ...
    def batch_decode(
        self,
        sequences: list[list[int]],
        *,
        skip_special_tokens: bool,
        clean_up_tokenization_spaces: bool,
    ) -> list[str]: ...

class GenerationConfig:
    def __init__(
        self,
        *,
        use_cache: bool,
        pad_token_id: int,
        eos_token_id: list[int],
        max_new_tokens: int,
        do_sample: bool,
        num_beams: int,
    ) -> None: ...

class Qwen2VLForConditionalGeneration:
    @classmethod
    def from_pretrained(
        cls,
        pretrained_model_name_or_path: Path,
        *,
        local_files_only: Literal[True],
        use_safetensors: Literal[True],
        torch_dtype: dtype,
        attn_implementation: str,
        output_loading_info: Literal[True],
    ) -> tuple[Self, _LoadingInfo]: ...
    def eval(self) -> Self: ...
    def to(self, device: str, /) -> Self: ...
    def get_input_embeddings(self) -> Callable[[Tensor], Tensor]: ...
    def generate(
        self,
        *,
        input_ids: Tensor,
        inputs_embeds: Tensor,
        attention_mask: Tensor,
        generation_config: GenerationConfig,
        use_model_defaults: Literal[False],
    ) -> Tensor: ...
