"""
Legacy compatibility module - the algorithm has been moved to services.py.

This module exists solely for backward compatibility with older imports.
It re-exports calculate_compatibility from services.py.
"""
from match_engine.services import calculate_compatibility  # noqa: F401
