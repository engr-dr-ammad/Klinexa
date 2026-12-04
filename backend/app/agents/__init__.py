"""Klinexa AI agents. Importing this package registers every agent in REGISTRY."""
from . import clinical, copilot, operations  # noqa: F401
from .base import REGISTRY

__all__ = ["REGISTRY"]
