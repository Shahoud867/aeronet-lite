"""
Grid Model
==========

Defines the :class:`Cell` dataclass and the factory function
:func:`create_sample_grid` that builds the 10×10 simulation grid.

The grid is the **shared data model** consumed by every other module:

- Layout Validator reads ``zone``, ``is_hub``, ``is_charging``, ``is_medical_pickup``
- A* Planner reads ``no_fly`` and ``zone`` (for step cost)
- Fleet Selector reads ``is_hub``
- Visualization reads all fields for color mapping and annotations

Design decisions:
    * Uses a :class:`~dataclasses.dataclass` for explicit, typed field definitions.
    * Grid creation is deterministic when a *seed* is provided.
    * Configuration is read once via the centralized :mod:`src.core.config` module.
    * Density data falls back gracefully when the CSV dataset is absent.
"""

from __future__ import annotations

import csv
import logging
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from src.core.config import get_config

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "raw"
_DENSITY_CSV = _DATA_DIR / "uscitypopdensity.csv"
_DENSITY_COLUMN = "Population Density (Persons/Square Mile)"

# Density thresholds (persons / sq. mile)
_HIGH_DENSITY_THRESHOLD = 6_000
_MEDIUM_DENSITY_THRESHOLD = 2_500

# Fallback densities when CSV is unavailable
_FALLBACK_DENSITIES = [1_000, 3_000, 8_000]

# Hub and special-cell positions (row, col) — defined as constants so they can
# be referenced in tests without duplicating the business logic.
HUB_POSITIONS = frozenset([(0, 0), (9, 9), (5, 5), (3, 3)])
CHARGING_POSITIONS = frozenset([(0, 1), (8, 9), (5, 6), (3, 4)])
HOSPITAL_POSITION = (7, 7)
MEDICAL_PICKUP_POSITION = (7, 8)
SCHOOL_POSITION = (1, 1)


# ---------------------------------------------------------------------------
# Cell dataclass
# ---------------------------------------------------------------------------


@dataclass
class Cell:
    """
    Represents a single cell in the city grid.

    Attributes:
        row:               Zero-based row index.
        col:               Zero-based column index.
        zone:              Zone classification (e.g. "Residential", "Industrial").
        density:           Approximate population density (persons / sq. mile).
        density_level:     Categorical density label: ``"Low"``, ``"Medium"``, or ``"High"``.
        is_hub:            ``True`` when this cell contains a drone hub.
        is_charging:       ``True`` when a charging pad is present.
        is_medical_pickup: ``True`` when a medical supply pickup point is here.
        no_fly:            ``True`` when drones must avoid this cell.
        demand:            Estimated delivery demand for this cell.
    """

    row: int
    col: int
    zone: str
    density: int
    density_level: str = "Low"
    is_hub: bool = False
    is_charging: bool = False
    is_medical_pickup: bool = False
    no_fly: bool = False
    demand: float = 0.0

    def __repr__(self) -> str:  # pragma: no cover
        flags = []
        if self.is_hub:
            flags.append("HUB")
        if self.is_charging:
            flags.append("CHARGE")
        if self.is_medical_pickup:
            flags.append("MEDICAL")
        if self.no_fly:
            flags.append("NO-FLY")
        flag_str = f" [{', '.join(flags)}]" if flags else ""
        return (
            f"Cell({self.row},{self.col} zone={self.zone!r} "
            f"density={self.density}{flag_str})"
        )


# ---------------------------------------------------------------------------
# Helper: density data loader
# ---------------------------------------------------------------------------


def _load_density_data() -> List[float]:
    """
    Load population density values from the Kaggle US City Population
    Densities dataset.

    Returns:
        A list of float density values, or fallback values when the CSV is
        missing or malformed.
    """
    try:
        with open(_DENSITY_CSV, "r", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            densities = [
                float(row[_DENSITY_COLUMN])
                for row in reader
                if row.get(_DENSITY_COLUMN, "").strip()
            ]
        if not densities:
            raise ValueError("Density CSV is empty.")
        logger.debug("Loaded %d density values from %s", len(densities), _DENSITY_CSV)
        return densities
    except FileNotFoundError:
        logger.warning(
            "Density dataset not found at %s — using fallback values.", _DENSITY_CSV
        )
    except (KeyError, ValueError) as exc:
        logger.warning(
            "Could not parse density dataset (%s) — using fallback values.", exc
        )
    return list(_FALLBACK_DENSITIES)


# ---------------------------------------------------------------------------
# Helper: density level classifier
# ---------------------------------------------------------------------------


def _classify_density(density: float) -> str:
    """Return the categorical density label for a numeric density value."""
    if density > _HIGH_DENSITY_THRESHOLD:
        return "High"
    if density > _MEDIUM_DENSITY_THRESHOLD:
        return "Medium"
    return "Low"


# ---------------------------------------------------------------------------
# Grid factory
# ---------------------------------------------------------------------------


def create_sample_grid(seed: Optional[int] = None) -> List[List[Cell]]:
    """
    Build and return a populated city grid.

    The grid layout is deterministic when *seed* is provided, which is
    required for reproducible tests and simulation runs.

    Args:
        seed: Optional RNG seed for deterministic density assignment.

    Returns:
        A 2-D list of :class:`Cell` objects with dimensions read from
        ``config.json`` (default 10×10).
    """
    config = get_config()
    rows, cols = config.get("grid_dimensions", [10, 10])

    rng = random.Random(seed)
    density_values = _load_density_data()

    grid: List[List[Optional[Cell]]] = [[None] * cols for _ in range(rows)]

    for r in range(rows):
        for c in range(cols):
            pos = (r, c)

            # --- Defaults ---
            zone = "Open Field"
            density = rng.choice(density_values)
            is_hub = False
            is_charging = False
            is_medical_pickup = False
            no_fly = False
            demand = 0.0

            # --- Special cell assignments ---
            if pos in HUB_POSITIONS:
                is_hub = True
                zone = "Industrial"  # Hubs are typically in industrial zones

            if pos in CHARGING_POSITIONS:
                is_charging = True

            # Residential block (rows 2–4, cols 2–4)
            if 2 <= r <= 4 and 2 <= c <= 4:
                zone = "Residential"
                density = 5_000
                demand = 5.0

            if pos == HOSPITAL_POSITION:
                zone = "Hospital"
                density = 2_000

            if pos == MEDICAL_PICKUP_POSITION:
                is_medical_pickup = True

            if pos == SCHOOL_POSITION:
                zone = "School"

            grid[r][c] = Cell(
                row=r,
                col=c,
                zone=zone,
                density=int(density),
                density_level=_classify_density(density),
                is_hub=is_hub,
                is_charging=is_charging,
                is_medical_pickup=is_medical_pickup,
                no_fly=no_fly,
                demand=demand,
            )

    logger.debug("Created %dx%d simulation grid.", rows, cols)
    return grid  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Backward-compat shim — delegates to centralized config
# ---------------------------------------------------------------------------


def load_config() -> dict:
    """
    .. deprecated::
        Use :func:`src.core.config.get_config` instead.
        This shim exists for backward compatibility only.
    """
    import warnings

    warnings.warn(
        "grid_model.load_config() is deprecated. "
        "Use src.core.config.get_config() instead.",
        DeprecationWarning,
        stacklevel=2,
    )
    return get_config()


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    g = create_sample_grid(seed=42)
    print(f"Created {len(g)}×{len(g[0])} grid.")
    print(f"Hub cells: {[(r, c) for r in range(len(g)) for c in range(len(g[0])) if g[r][c].is_hub]}")
    print(f"Sample cell (0,0): {g[0][0]}")
