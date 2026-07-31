"""Shared pytest fixtures for the AeroNet Lite test suite."""

from __future__ import annotations

import pytest

from src.core.grid_model import create_sample_grid


@pytest.fixture
def grid():
    """A deterministic 10x10 simulation grid (seed=42)."""
    return create_sample_grid(seed=42)


@pytest.fixture
def hubs(grid):
    """Hub positions on the fixture grid."""
    return [(r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell.is_hub]
