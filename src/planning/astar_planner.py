"""
A* Path Planner & Disruption Handler
=====================================

This module implements the core navigation intelligence for AeroNet Lite.

Responsibilities
----------------
- **Point-to-point routing** via the A* search algorithm with a Manhattan
  distance heuristic (admissible and consistent for 4-directional grids).
- **Multi-segment mission orchestration**: Hub → Pickup → Drop-off → Hub.
- **Real-time disruption detection**: scans active routes for newly-activated
  no-fly cells.
- **Dynamic rerouting**: replans from the current drone position when a
  collision is detected.
- **Path comparison**: shows routing cost difference with/without no-fly zones
  for analysis and visualization.

Design notes
------------
- No global mutable state.  The ``event_log`` previously present as a module
  global has been removed; callers use Python's ``logging`` module instead.
- The A* implementation is a pure function — it does not modify the grid.
- All public functions have full type annotations.
"""

from __future__ import annotations

import heapq
import logging
import random
from typing import Any, Dict, List, Optional, Tuple

from src.core.config import get_config
from src.core.grid_model import Cell
from src.core.layout_validator import get_neighbors, manhattan

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------

Grid = List[List[Cell]]
Pos = Tuple[int, int]
Route = List[Pos]
DeliveryDict = Dict[str, Any]

# ---------------------------------------------------------------------------
# Step-cost model
# ---------------------------------------------------------------------------


def get_step_cost(cell: Cell) -> float:
    """
    Return the traversal cost for a grid cell.

    Commercial Corridor cells are preferred by drones (20% cost reduction),
    modelling dedicated airspace lanes. All other zones cost 1.0.

    Args:
        cell: The grid cell to evaluate.

    Returns:
        Traversal cost (``0.8`` for Commercial, ``1.0`` otherwise).
    """
    config = get_config()
    commercial_discount: float = config.get("routing_params", {}).get(
        "commercial_discount", 0.8
    )
    default_cost: float = config.get("routing_params", {}).get("default_cost", 1.0)
    return commercial_discount if cell.zone == "Commercial" else default_cost


# ---------------------------------------------------------------------------
# A* search
# ---------------------------------------------------------------------------


def astar(
    start_pos: Pos,
    goal_pos: Pos,
    grid: Grid,
) -> Tuple[Optional[Route], float, str]:
    """
    Find the lowest-cost path from *start_pos* to *goal_pos* using A*.

    The heuristic is the Manhattan distance, which is admissible (never
    over-estimates) and consistent for 4-directional grid movement.

    Args:
        start_pos: ``(row, col)`` of the starting cell.
        goal_pos:  ``(row, col)`` of the destination cell.
        grid:      2-D list of :class:`~src.core.grid_model.Cell` objects.

    Returns:
        A 3-tuple ``(path, total_cost, status)`` where:

        - *path* is a list of ``(row, col)`` tuples from start to goal, or
          ``None`` when no path exists.
        - *total_cost* is the sum of step costs along the path, or ``inf``
          when no path was found.
        - *status* is ``"Success"`` or a descriptive error message.
    """
    start: Pos = tuple(start_pos)  # type: ignore[assignment]
    goal: Pos = tuple(goal_pos)    # type: ignore[assignment]

    if grid[start[0]][start[1]].no_fly:
        return None, float("inf"), "Start position is in a no-fly zone."
    if grid[goal[0]][goal[1]].no_fly:
        return None, float("inf"), "Goal position is in a no-fly zone."

    # Handle trivial case
    if start == goal:
        return [start], 0.0, "Success"

    # Priority queue entries: (f_score, g_score, node)
    pq: List[Tuple[float, float, Pos]] = [(0.0, 0.0, start)]
    came_from: Dict[Pos, Pos] = {}
    cost_so_far: Dict[Pos, float] = {start: 0.0}

    while pq:
        _, current_cost, current = heapq.heappop(pq)

        if current == goal:
            break

        for next_pos in get_neighbors(current[0], current[1], grid):
            nr, nc = next_pos
            if grid[nr][nc].no_fly:
                continue

            new_cost = current_cost + get_step_cost(grid[nr][nc])

            if next_pos not in cost_so_far or new_cost < cost_so_far[next_pos]:
                cost_so_far[next_pos] = new_cost
                priority = new_cost + manhattan(next_pos, goal)
                heapq.heappush(pq, (priority, new_cost, next_pos))
                came_from[next_pos] = current

    if goal not in came_from:
        return None, float("inf"), "No valid path found — all routes blocked."

    # Reconstruct path via parent pointers
    path: Route = []
    curr = goal
    while curr != start:
        path.append(curr)
        curr = came_from[curr]
    path.append(start)
    path.reverse()

    logger.debug(
        "A* path found: %s → %s  cost=%.2f  length=%d",
        start, goal, cost_so_far[goal], len(path),
    )
    return path, cost_so_far[goal], "Success"


# ---------------------------------------------------------------------------
# Mission orchestration
# ---------------------------------------------------------------------------


def get_delivery_route(
    hub_pos: Pos,
    pickup_pos: Pos,
    dropoff_pos: Pos,
    grid: Grid,
) -> Tuple[Optional[Route], float, List[Dict[str, Any]], str]:
    """
    Chain three A* segments into a complete round-trip delivery mission.

    Mission sequence: **Hub → Pickup → Drop-off → Hub**

    Args:
        hub_pos:    Starting and return hub coordinates.
        pickup_pos: Package pickup coordinates.
        dropoff_pos: Package delivery coordinates.
        grid:       Simulation grid.

    Returns:
        A 4-tuple ``(full_path, total_cost, segments, status)`` where:

        - *full_path* is the combined route (junction nodes de-duplicated).
        - *total_cost* is the sum of all segment costs.
        - *segments* is a list of per-segment detail dicts.
        - *status* is ``"Success"`` or a failure message.
    """
    waypoints = [
        (hub_pos, pickup_pos, "Hub → Pickup"),
        (pickup_pos, dropoff_pos, "Pickup → Drop-off"),
        (dropoff_pos, hub_pos, "Drop-off → Hub"),
    ]

    full_path: Route = []
    total_cost = 0.0
    segments: List[Dict[str, Any]] = []

    for start, goal, label in waypoints:
        path, cost, status = astar(start, goal, grid)
        if path is None:
            logger.warning("Route planning failed at segment '%s': %s", label, status)
            return None, float("inf"), [], f"Failed at '{label}': {status}"

        # Avoid duplicating the junction node shared between consecutive segments
        full_path.extend(path[1:] if full_path else path)
        total_cost += cost
        segments.append({"label": label, "path": path, "cost": cost})

    logger.info(
        "Delivery route planned: hub=%s pickup=%s dropoff=%s  total_cost=%.2f",
        hub_pos, pickup_pos, dropoff_pos, total_cost,
    )
    return full_path, total_cost, segments, "Success"


# ---------------------------------------------------------------------------
# Disruption detection & rerouting
# ---------------------------------------------------------------------------


def check_path_collision(path: Route, grid: Grid) -> int:
    """
    Scan *path* for cells that have become no-fly zones.

    Args:
        path: Ordered list of ``(row, col)`` positions.
        grid: Current simulation grid (may have updated no-fly flags).

    Returns:
        Index of the first blocked cell, or ``-1`` when the path is safe.
    """
    for i, (r, c) in enumerate(path):
        if grid[r][c].no_fly:
            logger.debug("Collision detected at path index %d: cell (%d,%d)", i, r, c)
            return i
    return -1


def reroute_drone(
    current_pos: Pos,
    destination_list: List[Pos],
    grid: Grid,
) -> Tuple[Optional[Route], float, str]:
    """
    Replan a drone mission from *current_pos* through *destination_list*.

    Called when a no-fly zone is activated mid-flight.  Replans all
    remaining segments in sequence.

    Args:
        current_pos:      The drone's current grid position.
        destination_list: Ordered list of remaining waypoints.
        grid:             Updated simulation grid with new no-fly constraints.

    Returns:
        ``(new_path, total_cost, status)`` — same shape as :func:`astar`.
    """
    full_path: Route = []
    total_cost = 0.0
    curr = current_pos

    for dest in destination_list:
        path, cost, status = astar(curr, dest, grid)
        if path is None:
            logger.warning("Reroute failed from %s to %s: %s", curr, dest, status)
            return None, float("inf"), f"Reroute failed: {status}"
        full_path.extend(path[1:] if full_path else path)
        total_cost += cost
        curr = dest

    logger.info("Reroute successful. New path length=%d cost=%.2f", len(full_path), total_cost)
    return full_path, total_cost, "Success"


# ---------------------------------------------------------------------------
# Delivery generation & assignment
# ---------------------------------------------------------------------------


def generate_deliveries(
    grid: Grid,
    count: int = 5,
    seed: Optional[int] = None,
) -> List[DeliveryDict]:
    """
    Generate *count* random delivery requests on valid (non-no-fly) cells.

    Args:
        grid:  Simulation grid.
        count: Number of delivery requests to create (default 5).
        seed:  Optional RNG seed for reproducibility.

    Returns:
        List of delivery dictionaries with keys ``id``, ``pickup``,
        ``dropoff``, and ``status``.
    """
    rows, cols = len(grid), len(grid[0])
    rng = random.Random(seed)

    valid_cells: List[Pos] = [
        (r, c)
        for r in range(rows)
        for c in range(cols)
        if not grid[r][c].no_fly
    ]

    if len(valid_cells) < 2:
        logger.error("Not enough valid cells to generate deliveries.")
        return []

    deliveries: List[DeliveryDict] = []
    for i in range(count):
        pickup = rng.choice(valid_cells)
        dropoff = rng.choice([c for c in valid_cells if c != pickup])
        deliveries.append(
            {
                "id": i + 1,
                "pickup": pickup,
                "dropoff": dropoff,
                "status": "Pending",
            }
        )

    logger.info("Generated %d delivery requests.", count)
    return deliveries


def assign_drones_to_deliveries(
    deliveries: List[DeliveryDict],
    hubs: List[Pos],
) -> List[DeliveryDict]:
    """
    Assign each delivery to its nearest hub using Manhattan distance.

    Args:
        deliveries: List of delivery dicts (must contain ``"pickup"`` key).
        hubs:       List of hub ``(row, col)`` positions.

    Returns:
        The same *deliveries* list, mutated in-place with ``"hub"`` and
        updated ``"status"`` keys.
    """
    if not hubs:
        logger.error("No hubs available for delivery assignment.")
        return deliveries

    for d in deliveries:
        nearest_hub = min(hubs, key=lambda h: manhattan(h, d["pickup"]))
        d["hub"] = nearest_hub
        d["status"] = "Assigned"
        logger.debug(
            "Delivery %d assigned to hub %s (distance=%d).",
            d["id"], nearest_hub, manhattan(nearest_hub, d["pickup"]),
        )

    logger.info("Assigned %d deliveries to hubs.", len(deliveries))
    return deliveries


# ---------------------------------------------------------------------------
# Path comparison utility
# ---------------------------------------------------------------------------


def compare_paths(
    start: Pos,
    goal: Pos,
    grid: Grid,
) -> Dict[str, Any]:
    """
    Compare routing cost with and without the current no-fly constraints.

    Temporarily lifts all no-fly flags to compute an unrestricted path, then
    restores them and computes the constrained path. The difference shows the
    operational cost of safety restrictions.

    .. warning::
        This function temporarily mutates the grid.  It is **not thread-safe**.

    Args:
        start: Start position ``(row, col)``.
        goal:  Goal position ``(row, col)``.
        grid:  Simulation grid.

    Returns:
        Dictionary with ``"without_disruption"``, ``"with_disruption"``,
        and ``"cost_overhead"`` keys.
    """
    # Collect and temporarily clear all no-fly flags
    no_fly_cells: List[Pos] = [
        (r, c)
        for r in range(len(grid))
        for c in range(len(grid[0]))
        if grid[r][c].no_fly
    ]
    for r, c in no_fly_cells:
        grid[r][c].no_fly = False

    path_free, cost_free, _ = astar(start, goal, grid)

    # Restore no-fly constraints
    for r, c in no_fly_cells:
        grid[r][c].no_fly = True

    path_constrained, cost_constrained, status = astar(start, goal, grid)

    overhead = (
        cost_constrained - cost_free
        if cost_constrained < float("inf") and cost_free < float("inf")
        else None
    )

    return {
        "without_disruption": {"path": path_free, "cost": cost_free},
        "with_disruption": {"path": path_constrained, "cost": cost_constrained, "status": status},
        "cost_overhead": overhead,
    }
