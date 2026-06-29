"""Adapter registry.

Adapters self-register via the ``@register`` decorator, so adding a model
never requires editing the factory. To add an engine: drop a file in
``app/adapters/``, decorate the class, add a ``providers`` entry in config.
"""
from __future__ import annotations

from typing import Type

from app.core.base import Transcriber

_REGISTRY: dict[str, Type[Transcriber]] = {}


def register(name: str):
    """Class decorator that registers a Transcriber under a provider key."""

    def decorator(cls: Type[Transcriber]) -> Type[Transcriber]:
        cls.name = name
        _REGISTRY[name] = cls
        return cls

    return decorator


def get_transcriber_class(name: str) -> Type[Transcriber]:
    if name not in _REGISTRY:
        raise ValueError(
            f"Unknown provider '{name}'. Registered: {sorted(_REGISTRY)}"
        )
    return _REGISTRY[name]


def available_providers() -> list[str]:
    return sorted(_REGISTRY)
