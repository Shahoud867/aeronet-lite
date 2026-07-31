"""
Layout Validator — CSP Constraint Checker
==========================================

Validates a city grid against four Constraint Satisfaction Problem (CSP)
rules that ensure safe and efficient drone operations.

Rules
-----
R1  Industrial cells must **not** be directly adjacent to Schools or Hospitals.
R2  Every Residential cell must be within **3 Manhattan cells** of a Drone Hub.
R3  Every Drone Hub must have a Charging Pad within **2 cells**.
R4  At least one Hospital must have a Medical Pickup point within **1 cell**.

The :func:`run_validation` function runs all four checks and returns a
structured result suitable for both the CLI and the Streamlit dashboard.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Tuple

from src.core.config import get_config
from src.core.grid_model import Cell

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------

Grid = List[List[Cell]]
# (rule_id, row, col, message)
ValidationError = Tuple[str, int, int, str]

# ---------------------------------------------------------------------------
# Geometry helpers
# ---------------------------------------------------------------------------


def manhattan(a: Tuple[int, int], b: Tuple[int, int]) -> int:
    """
    Return the Manhattan distance between two grid positions.

    Args:
        a: ``(row, col)`` of the first point.
        b: ``(row, col)`` of the second point.

    Returns:
        Integer Manhattan distance ``|r1 - r2| + |c1 - c2|``.
    """
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def get_neighbors(
    row: int, col: int, grid: Grid
) -> List[Tuple[int, int]]:
    """
    Return valid 4-directional (up/down/left/right) neighbors of *(row, col)*.

    Args:
        row:  Row index of the source cell.
        col:  Column index of the source cell.
        grid: 2-D grid of :class:`~src.core.grid_model.Cell` objects.

    Returns:
        A list of ``(row, col)`` tuples for in-bounds neighbors.
    """
    rows = len(grid)
    cols = len(grid[0])
    return [
        (row + dr, col + dc)
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]
        if 0 <= row + dr < rows and 0 <= col + dc < cols
    ]


# ---------------------------------------------------------------------------
# Individual rule checkers
# ---------------------------------------------------------------------------


def check_industrial_safety(grid: Grid) -> List[ValidationError]:
    """
    Rule R1: Industrial cells must not be adjacent to Schools or Hospitals.

    Args:
        grid: Simulation grid.

    Returns:
        List of :data:`ValidationError` tuples for every violation.
    """
    errors: List[ValidationError] = []
    for r, row in enumerate(grid):
        for c, cell in enumerate(row):
            if cell.zone != "Industrial":
                continue
            for nr, nc in get_neighbors(r, c, grid):
                neighbor_zone = grid[nr][nc].zone
                if neighbor_zone in ("School", "Hospital"):
                    errors.append(
                        (
                            "R1",
                            r,
                            c,
                            f"Industrial cell ({r},{c}) is adjacent to "
                            f"{neighbor_zone} ({nr},{nc}).",
                        )
                    )
    return errors


def check_residential_coverage(grid: Grid) -> List[ValidationError]:
    """
    Rule R2: Every Residential cell must be within ``residential_hub_dist``
    Manhattan cells of a Drone Hub.

    Args:
        grid: Simulation grid.

    Returns:
        List of :data:`ValidationError` tuples for every violation.
    """
    errors: List[ValidationError] = []
    config = get_config()
    threshold: int = config.get("csp_thresholds", {}).get("residential_hub_dist", 3)

    hubs = [
        (r, c)
        for r, row in enumerate(grid)
        for c, cell in enumerate(row)
        if cell.is_hub
    ]

    for r, row in enumerate(grid):
        for c, cell in enumerate(row):
            if cell.zone != "Residential":
                continue
            if not hubs:
                errors.append(
                    ("R2", r, c, f"Residential cell ({r},{c}) has no hubs in the grid.")
                )
                continue
            min_dist = min(manhattan((r, c), hub) for hub in hubs)
            if min_dist > threshold:
                errors.append(
                    (
                        "R2",
                        r,
                        c,
                        f"Residential cell ({r},{c}) is {min_dist} cells from the "
                        f"nearest hub (limit: {threshold}).",
                    )
                )
    return errors


def check_hub_charging(grid: Grid) -> List[ValidationError]:
    """
    Rule R3: Every Drone Hub must have a Charging Pad within
    ``hub_charging_dist`` cells.

    Args:
        grid: Simulation grid.

    Returns:
        List of :data:`ValidationError` tuples for every violation.
    """
    errors: List[ValidationError] = []
    config = get_config()
    threshold: int = config.get("csp_thresholds", {}).get("hub_charging_dist", 2)

    charging_pads = [
        (r, c)
        for r, row in enumerate(grid)
        for c, cell in enumerate(row)
        if cell.is_charging
    ]

    for r, row in enumerate(grid):
        for c, cell in enumerate(row):
            if not cell.is_hub:
                continue
            if not charging_pads:
                errors.append(
                    ("R3", r, c, f"Drone Hub ({r},{c}) has no charging pads in the grid.")
                )
                continue
            min_dist = min(manhattan((r, c), pad) for pad in charging_pads)
            if min_dist > threshold:
                errors.append(
                    (
                        "R3",
                        r,
                        c,
                        f"Drone Hub ({r},{c}) is {min_dist} cells from the nearest "
                        f"charging pad (limit: {threshold}).",
                    )
                )
    return errors


def check_medical_access(grid: Grid) -> List[ValidationError]:
    """
    Rule R4: At least one Hospital must have a Medical Pickup point within
    ``hospital_medical_pickup_dist`` cells.

    Args:
        grid: Simulation grid.

    Returns:
        List of :data:`ValidationError` tuples; empty when the rule is satisfied.
    """
    config = get_config()
    threshold: int = config.get("csp_thresholds", {}).get(
        "hospital_medical_pickup_dist", 1
    )

    hospitals = [
        (r, c)
        for r, row in enumerate(grid)
        for c, cell in enumerate(row)
        if cell.zone == "Hospital"
    ]
    pickups = [
        (r, c)
        for r, row in enumerate(grid)
        for c, cell in enumerate(row)
        if cell.is_medical_pickup
    ]

    # No hospitals → rule is vacuously satisfied
    if not hospitals:
        return []

    for hr, hc in hospitals:
        for pr, pc in pickups:
            if manhattan((hr, hc), (pr, pc)) <= threshold:
                return []  # At least one hospital satisfies the rule

    first_hr, first_hc = hospitals[0]
    return [
        (
            "R4",
            first_hr,
            first_hc,
            "No Hospital has a Medical Pickup point within "
            f"{threshold} cell(s) of it.",
        )
    ]


# ---------------------------------------------------------------------------
# Suggestion engine
# ---------------------------------------------------------------------------


def get_suggestion(rule_id: str, r: int, c: int, grid: Grid) -> str:
    """
    Return a human-readable remediation suggestion for a CSP violation.

    Args:
        rule_id: One of ``"R1"``, ``"R2"``, ``"R3"``, ``"R4"``.
        r:       Row of the violating cell.
        c:       Column of the violating cell.
        grid:    Simulation grid.

    Returns:
        A string describing the recommended fix.
    """
    if rule_id == "R1":
        return (
            f"Convert cell ({r},{c}) to 'Open Field' or relocate the "
            f"adjacent sensitive facility."
        )
    if rule_id == "R2":
        return f"Place a Drone Hub near ({r},{c}) to cover this Residential area."
    if rule_id == "R3":
        neighbors = get_neighbors(r, c, grid)
        if neighbors:
            nr, nc = neighbors[0]
            return f"Add a Charging Pad at ({nr},{nc}) to support Hub at ({r},{c})."
        return f"Add a Charging Pad adjacent to Hub ({r},{c})."
    if rule_id == "R4":
        neighbors = get_neighbors(r, c, grid)
        if neighbors:
            nr, nc = neighbors[0]
            return (
                f"Add a Medical Pickup point at ({nr},{nc}) "
                f"near Hospital at ({r},{c})."
            )
        return f"Add a Medical Pickup point adjacent to Hospital ({r},{c})."
    return "Relocate facilities to satisfy the constraint."


# ---------------------------------------------------------------------------
# Public validation entry-point
# ---------------------------------------------------------------------------


def run_validation(grid: Grid) -> Tuple[bool, List[ValidationError]]:
    """
    Run all four CSP rule checkers and return a structured validation result.

    Args:
        grid: 2-D list of :class:`~src.core.grid_model.Cell` objects.

    Returns:
        A ``(is_valid, errors)`` tuple where *is_valid* is ``True`` when all
        rules pass and *errors* is a (possibly empty) list of
        :data:`ValidationError` tuples.
    """
    errors: List[ValidationError] = []
    errors.extend(check_industrial_safety(grid))
    errors.extend(check_residential_coverage(grid))
    errors.extend(check_hub_charging(grid))
    errors.extend(check_medical_access(grid))

    is_valid = len(errors) == 0

    if is_valid:
        logger.info("Layout validation PASSED — all CSP rules satisfied.")
    else:
        for rule_id, r, c, message in errors:
            logger.warning("CSP violation [%s] at (%d,%d): %s", rule_id, r, c, message)
            suggestion = get_suggestion(rule_id, r, c, grid)
            logger.info("  → Suggested fix: %s", suggestion)

    return is_valid, errors


def validation_report(grid: Grid) -> Dict[str, Any]:
    """
    Build a serializable validation report dictionary for the dashboard.

    Args:
        grid: Simulation grid.

    Returns:
        Dictionary with keys ``is_valid``, ``error_count``, and ``errors``
        (a list of dicts with ``rule``, ``row``, ``col``, ``message``,
        ``suggestion``).
    """
    is_valid, raw_errors = run_validation(grid)
    return {
        "is_valid": is_valid,
        "error_count": len(raw_errors),
        "errors": [
            {
                "rule": rule_id,
                "row": r,
                "col": c,
                "message": msg,
                "suggestion": get_suggestion(rule_id, r, c, grid),
            }
            for rule_id, r, c, msg in raw_errors
        ],
    }


# ---------------------------------------------------------------------------
# Module self-test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import logging

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    from src.core.grid_model import create_sample_grid

    grid = create_sample_grid(seed=42)
    run_validation(grid)
