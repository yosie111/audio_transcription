"""Builds a Transcriber from config.

Auto-discovers every module in ``app/adapters/`` so the registry is populated
simply by dropping a file in. Adapter modules import their heavy dependencies
lazily (inside methods), so discovery never fails on a missing optional lib.
"""
from __future__ import annotations

import importlib
import logging
import pkgutil
from typing import Any

from app import adapters
from app.core.base import Transcriber
from app.core.registry import get_transcriber_class

log = logging.getLogger(__name__)


def _autoload_adapters() -> None:
    for _, modname, _ in pkgutil.iter_modules(adapters.__path__):
        try:
            importlib.import_module(f"app.adapters.{modname}")
        except Exception as exc:  # pragma: no cover - defensive
            log.warning("Skipping adapter '%s': %s", modname, exc)


_autoload_adapters()


def build_transcriber(cfg: dict[str, Any], provider: str | None = None) -> Transcriber:
    """Instantiate the active (or explicitly requested) transcriber."""
    tc = cfg["transcription"]
    provider = provider or tc["provider"]
    providers = tc.get("providers", {}) or {}
    params = (providers.get(provider) or {}).get("params", {}) or {}
    cls = get_transcriber_class(provider)
    return cls(**params)
