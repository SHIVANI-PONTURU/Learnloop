"""Web UI layer for LearnLoop: a FastAPI driver around the existing engine."""
from __future__ import annotations

__all__ = ["app"]


def __getattr__(name):
    if name == "app":
        from .app import app

        return app
    raise AttributeError(name)
