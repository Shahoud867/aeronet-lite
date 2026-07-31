"""
Delivery Simulator
==================

End-to-end orchestrator for an AeroNet Lite simulation run.

The :func:`run_simulation` function wires all modules together and executes a
physics-style tick loop that moves drones along their planned routes, triggers
disruptions, runs anomaly detection, and forecasts demand.

Bug fixes vs original
---------------------
- **Runtime crash fixed**: ``anomaly_label`` was referenced in the return
  value (line 243 of the original) but was only assigned inside the
  ``if ticks == anomaly_tick`` branch.  It is now initialised to ``"Normal"``
  before the loop, guaranteeing it is always defined.
- **Global event_log removed**: logging is now done through Python's standard
  ``logging`` module plus an explicit ``event_log`` list that is local to each
  simulation run and returned in the result dict — no shared mutable state.
- **Non-determinism fixed**: grid creation and delivery generation both accept
  a ``seed`` parameter for reproducible runs.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

from src.core.config import get_config
from src.core.grid_model import create_sample_grid
from src.core.layout_validator import run_validation
from src.fleet.fleet_selector import integrate_demand_estimates, select_best_fleet
from src.ml.ml_pipeline import get_pipeline
from src.planning.astar_planner import (
    assign_drones_to_deliveries,
    check_path_collision,
    generate_deliveries,
    get_delivery_route,
    reroute_drone,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------

Grid = List[List[Any]]
Pos = Tuple[int, int]
DeliveryDict = Dict[str, Any]
SimResult = Dict[str, Any]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _extract_hubs(grid: Grid) -> List[Pos]:
    """Return all hub positions from the grid."""
    return [(r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell.is_hub]


def _record_step(step_log: List[Dict[str, Any]], step: int, message: str) -> None:
    """Append a structured step entry to *step_log*."""
    step_log.append({"step": step, "message": message})
    logger.debug("[Step %d] %s", step, message)


def _normalize_demand(demand: float, scale: float) -> float:
    """Normalize *demand* to [0, 1] using *scale* as the maximum."""
    if scale <= 0:
        return 0.0
    return min(1.0, max(0.0, demand / scale))


def _init_delivery(d: DeliveryDict, grid: Grid, ticks_offset: int = 0) -> None:
    """
    Compute and attach route fields to a delivery dict in-place.

    Args:
        d:            Delivery dictionary (mutated in-place).
        grid:         Current simulation grid.
        ticks_offset: Number of ticks already elapsed (for late-joining drones).
    """
    hub = d["hub"]
    pickup = d["pickup"]
    dropoff = d["dropoff"]

    path, cost, segments, status = get_delivery_route(hub, pickup, dropoff, grid)

    d["route"] = path or []
    d["route_cost"] = cost
    d["route_segments"] = segments
    d["route_index"] = 0
    d["current_pos"] = hub
    d["remaining_goals"] = [pickup, dropoff, hub]
    d["delayed"] = False
    d["failed_reason"] = None
    d["status"] = "In-Transit" if status == "Success" else "Failed"
    d["full_path"] = [hub] * max(1, ticks_offset)

    if status != "Success":
        d["failed_reason"] = status

    logger.info(
        "Delivery %s: route_status=%s  cost=%.2f",
        d["id"], status, cost,
    )


# ---------------------------------------------------------------------------
# Public simulation entry-point
# ---------------------------------------------------------------------------


def run_simulation(
    max_steps: int = 20,
    num_deliveries: Optional[int] = None,
    budget: Optional[int] = None,
    demand_inputs: Optional[Dict[str, float]] = None,
    demand_scale: float = 400.0,
    disruption_cell: Optional[Pos] = None,
    anomaly_inputs: Optional[Dict[str, float]] = None,
    seed: int = 42,
) -> SimResult:
    """
    Run a full AeroNet simulation and return a structured result.

    The result dictionary is designed for direct consumption by the Streamlit
    dashboard and the integration test suite.

    Args:
        max_steps:       Target number of simulation steps (for logging).
        num_deliveries:  Initial delivery count (falls back to config value).
        budget:          Drone selection budget (falls back to config value).
        demand_inputs:   ``{"hour": int, "temp": float, "humidity": float}``
                         for the ML demand prediction.
        demand_scale:    Divisor used to normalize the raw demand prediction.
        disruption_cell: ``(row, col)`` of the cell to mark as no-fly at
                         ``disruption_tick``.  Defaults to ``(5, 5)``.
        anomaly_inputs:  ``{"battery_drop": float, "speed": float,
                           "route_deviation": float}`` for anomaly detection.
        seed:            RNG seed for grid creation and delivery generation,
                         ensuring reproducible simulation runs.

    Returns:
        Dictionary with keys:

        - ``grid``             – 2-D list of :class:`~src.core.grid_model.Cell`
        - ``hubs``             – list of hub positions
        - ``deliveries``       – list of delivery dicts with full route history
        - ``fleet_result``     – fleet selection result dict
        - ``demand``           – ``{"value": int, "normalized": float}``
        - ``anomaly_label``    – detected anomaly label string
        - ``step_log``         – list of ``{"step": int, "message": str}`` dicts
        - ``event_log``        – list of log message strings
        - ``summary``          – ``{"completed": n, "delayed": n, "failed": n, "total": n}``
        - ``disruption_tick``  – tick at which the disruption was activated
        - ``disruption_cell``  – ``(row, col)`` of the disrupted cell
    """
    # ------------------------------------------------------------------
    # Initialise
    # ------------------------------------------------------------------
    config = get_config()
    if num_deliveries is None:
        num_deliveries = config.get("simulation_defaults", {}).get("initial_deliveries", 5)
    if budget is None:
        budget = config.get("drone_budget", 5000)
    if demand_inputs is None:
        demand_inputs = {"hour": 12, "temp": 20.0, "humidity": 65.0}
    if anomaly_inputs is None:
        anomaly_inputs = {"battery_drop": 0.9, "speed": 0.5, "route_deviation": 0.2}
    if disruption_cell is None:
        disruption_cell = (5, 5)

    event_log: List[str] = []
    step_log: List[Dict[str, Any]] = []

    def log(message: str) -> None:
        event_log.append(message)
        logger.info("[SIM] %s", message)

    # ------------------------------------------------------------------
    # Step 1: Initialise grid
    # ------------------------------------------------------------------
    grid = create_sample_grid(seed=seed)
    _record_step(step_log, 1, "Initialized 10×10 grid and cell metadata.")

    # ------------------------------------------------------------------
    # Step 2: CSP layout validation
    # ------------------------------------------------------------------
    is_valid, validation_errors = run_validation(grid)
    _record_step(
        step_log, 2,
        f"Layout validation complete (valid={is_valid}, issues={len(validation_errors)}).",
    )

    # ------------------------------------------------------------------
    # Step 3: Fleet selection
    # ------------------------------------------------------------------
    hubs = _extract_hubs(grid)
    fleet_result = select_best_fleet(hubs, budget=budget, use_both_methods=True, seed=seed)
    log(
        f"Fleet selected: {fleet_result['fleet']['light']} Light + "
        f"{fleet_result['fleet']['heavy']} Heavy  "
        f"(method={fleet_result['method']}, fitness={fleet_result['fitness']:.4f})"
    )
    _record_step(step_log, 3, "Selected initial fleet using brute-force/GA comparison.")

    # ------------------------------------------------------------------
    # Step 4: Generate deliveries
    # ------------------------------------------------------------------
    deliveries: List[DeliveryDict] = generate_deliveries(grid, count=num_deliveries, seed=seed)
    _record_step(step_log, 4, f"Generated {num_deliveries} delivery requests.")

    # ------------------------------------------------------------------
    # Step 5: Assign deliveries to hubs
    # ------------------------------------------------------------------
    deliveries = assign_drones_to_deliveries(deliveries, hubs)
    _record_step(step_log, 5, "Assigned deliveries to nearest hubs.")

    # ------------------------------------------------------------------
    # Step 6: Compute initial routes
    # ------------------------------------------------------------------
    for d in deliveries:
        _init_delivery(d, grid, ticks_offset=0)
        log(f"Delivery {d['id']} route status: {d['status']}, cost: {d['route_cost']:.2f}")
    _record_step(step_log, 6, "Computed routes for all deliveries.")

    # ------------------------------------------------------------------
    # Simulation tick loop
    # ------------------------------------------------------------------
    disruption_tick = 5
    anomaly_tick = 10

    # ✅ FIX: initialise anomaly_label before the loop so it is always defined,
    #         even when ticks never reaches anomaly_tick (e.g. all drones complete
    #         before tick 10).
    anomaly_label: str = "Normal"

    active = True
    ticks = 0

    while active and ticks < 100:
        ticks += 1
        active = False

        # ---- Disruption ------------------------------------------------
        if ticks == disruption_tick:
            dr, dc = disruption_cell
            grid[dr][dc].no_fly = True
            log(f"Disruption: No-fly zone activated at {disruption_cell}.")
            _record_step(step_log, 11, f"Activated no-fly cell at {disruption_cell}.")

            rerouted_count = 0
            failed_count = 0
            for d in deliveries:
                if d["status"] in ("Completed", "Failed"):
                    continue
                remaining = d.get("route", [])[d.get("route_index", 0):]
                if check_path_collision(remaining, grid) >= 0:
                    new_path, _, status = reroute_drone(
                        d["current_pos"], d["remaining_goals"], grid
                    )
                    if new_path:
                        d["route"] = new_path
                        d["route_index"] = 0
                        d["delayed"] = True
                        d["status"] = "Delayed"
                        rerouted_count += 1
                        log(f"Delivery {d['id']} rerouted successfully.")
                    else:
                        d["status"] = "Failed"
                        d["failed_reason"] = status
                        failed_count += 1
                        log(f"Delivery {d['id']} failed to reroute: {status}")

            _record_step(
                step_log, 12,
                f"Disruption handled: {rerouted_count} rerouted, {failed_count} failed.",
            )

        # ---- Anomaly detection -----------------------------------------
        if ticks == anomaly_tick:
            ml = get_pipeline()
            anomaly_label = ml.detect_anomaly(
                battery_drop=float(anomaly_inputs.get("battery_drop", 0.9)),
                speed=float(anomaly_inputs.get("speed", 0.5)),
                route_deviation=float(anomaly_inputs.get("route_deviation", 0.2)),
            )
            log(f"Anomaly detection at tick {ticks}: {anomaly_label}")
            _record_step(step_log, 18, f"Anomaly detection result: {anomaly_label}")

            if anomaly_label != "Normal":
                for d in deliveries:
                    if d["status"] not in ("Completed", "Failed"):
                        d["delayed"] = True
                        log(f"Anomaly response: Delivery {d['id']} marked delayed.")
                        break

        # ---- Move drones -----------------------------------------------
        for d in deliveries:
            if d["status"] in ("Completed", "Failed"):
                d["full_path"].append(d["current_pos"])
                continue

            active = True
            route = d.get("route", [])

            if d["route_index"] < len(route) - 1:
                d["route_index"] += 1
                d["current_pos"] = route[d["route_index"]]

                if d["remaining_goals"] and d["current_pos"] == d["remaining_goals"][0]:
                    d["remaining_goals"].pop(0)

            if d["route_index"] >= len(route) - 1:
                d["status"] = "Completed"

            d["full_path"].append(d["current_pos"])

    # ------------------------------------------------------------------
    # Step 15–17: Demand forecast and optional extra delivery
    # ------------------------------------------------------------------
    ml = get_pipeline()
    demand_raw = ml.predict_demand(
        hour=int(demand_inputs.get("hour", 12)),
        temp=float(demand_inputs.get("temp", 20.0)),
        humidity=float(demand_inputs.get("humidity", 65.0)),
    )
    normalized_demand = _normalize_demand(demand_raw, demand_scale)
    log(f"Demand forecast: raw={demand_raw}, normalized={normalized_demand:.2f}")
    _record_step(
        step_log, 15,
        f"Demand prediction: raw={demand_raw}, normalized={normalized_demand:.2f}",
    )

    fleet_result = integrate_demand_estimates(fleet_result, {"predicted_demand": normalized_demand})
    _record_step(
        step_log, 16,
        f"Demand integration: {fleet_result.get('demand_note', 'n/a')}",
    )

    if normalized_demand >= 0.7:
        extra_deliveries = generate_deliveries(grid, count=1, seed=seed + 1)
        extra_deliveries = assign_drones_to_deliveries(extra_deliveries, hubs)
        for d in extra_deliveries:
            _init_delivery(d, grid, ticks_offset=ticks)
            deliveries.append(d)
        _record_step(step_log, 17, "High demand — added one extra delivery.")
        log("High demand detected: one extra delivery added.")
    else:
        _record_step(step_log, 17, "Demand within normal range — no extra delivery.")

    # ------------------------------------------------------------------
    # Step 20: Summary
    # ------------------------------------------------------------------
    completed = sum(1 for d in deliveries if d["status"] == "Completed")
    failed = sum(1 for d in deliveries if d["status"] == "Failed")
    delayed = sum(1 for d in deliveries if d["delayed"])
    summary = {
        "completed": completed,
        "failed": failed,
        "delayed": delayed,
        "total": len(deliveries),
    }
    log(
        f"Simulation complete — completed={completed}, delayed={delayed}, failed={failed}, total={len(deliveries)}"
    )
    _record_step(
        step_log, 20,
        f"Summary: completed={completed}, delayed={delayed}, failed={failed}",
    )

    return {
        "grid": grid,
        "hubs": hubs,
        "deliveries": deliveries,
        "fleet_result": fleet_result,
        "demand": {"value": demand_raw, "normalized": normalized_demand},
        "anomaly_label": anomaly_label,   # ✅ always defined
        "step_log": step_log,
        "event_log": event_log,
        "summary": summary,
        "disruption_tick": disruption_tick,
        "disruption_cell": disruption_cell,
    }
