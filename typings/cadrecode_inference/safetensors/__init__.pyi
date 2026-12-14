from pathlib import Path
from types import TracebackType
from typing import Literal, Self

from torch import Tensor

class safe_open:
    def __init__(
        self, filename: str | Path, framework: Literal["pt"], device: str | int = ...
    ) -> None: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
        /,
    ) -> None: ...
    def get_tensor(self, name: str) -> Tensor: ...
