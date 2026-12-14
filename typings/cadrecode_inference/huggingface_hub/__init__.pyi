from pathlib import Path

def hf_hub_download(
    repo_id: str,
    filename: str,
    *,
    revision: str | None = ...,
    local_dir: str | Path | None = ...,
) -> str: ...
