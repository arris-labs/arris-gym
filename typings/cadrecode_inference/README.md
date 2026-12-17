# CUDA inference typing

The gate checks both CUDA inference workers with the repository's strict mypy
configuration and the declarations in this directory. The declarations cover
the workers' calls to the Torch 2.7.1, Transformers 4.47.1 and 4.50.3,
safetensors 0.4.5
and Hugging Face Hub 0.27.0 APIs pinned by
the inference environments.
[CAD-Recode](../../tools/cadrecode_inference/pyproject.toml) ·
[Cadrille](../../tools/cadrille_inference/pyproject.toml)
They are only on mypy's search path for this check, which runs in the root
environment on both CI architectures.

The tokenizer and generation declarations describe the
[verified local assets](../../tools/cadrecode_inference/settings.json).
The tokenizer has the configured padding token and the model's generation
config returns token IDs by default.
