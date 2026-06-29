"""Config loading with ${ENV_VAR} substitution for secrets.

Values like ``api_key: ${OPENAI_API_KEY}`` are resolved from the environment
at load time, so no credentials live in config.yaml.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml

_ENV_RE = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _expand(value: Any) -> Any:
    if isinstance(value, str):
        return _ENV_RE.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, dict):
        return {k: _expand(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand(v) for v in value]
    return value


def load_config(path: str | None = None) -> dict[str, Any]:
    path = path or os.environ.get("ASR_CONFIG", "config.yaml")
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return _expand(raw)
