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
