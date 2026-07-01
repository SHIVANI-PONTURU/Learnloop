"""Web UI layer for LearnLoop — a FastAPI driver around the existing engine.

The browser talks only to this layer; this layer talks only to the public Phase
1/4 method surface and the append-only trace. Importing ``app`` requires the
optional ``web`` dependencies (``pip install -e ".[web]"``).
"""
from __future__ import annotations

__all__ = ["app"]


def __getattr__(name):  # lazy import so the package imports without FastAPI installed
    if name == "app":
        from .app import app

        return app
    raise AttributeError(name)
