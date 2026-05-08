import random
from typing import Dict, List, Tuple, Any, Optional

from src.grid_model import create_sample_grid, load_config
from src.layout_validator import run_validation
from src.fleet_selector import select_best_fleet, integrate_demand_estimates
from src.astar_planner import (
    generate_deliveries,
    assign_drones_to_deliveries,
    get_delivery_route,
    check_path_collision,
    reroute_drone,
    log_event,
    event_log,
)
from src.ml_pipeline import pipeline as ml_pipeline


def _extract_hubs(grid: List[List[Any]]) -> List[Tuple[int, int]]:
    return [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c].is_hub]


def _record_step(step_log: List[Dict[str, Any]], step: int, message: str) -> None:
    step_log.append({"step": step, "message": message})


def _normalize_demand(demand: float, scale: float) -> float:
    if scale <= 0:
        return 0.0
    return min(1.0, max(0.0, demand / scale))


def run_simulation(
    max_steps: int = 20,
    num_deliveries: Optional[int] = None,
    budget: Optional[int] = None,
    demand_inputs: Optional[Dict[str, float]] = None,
    demand_scale: float = 400.0,
    disruption_cell: Optional[Tuple[int, int]] = None,
    anomaly_inputs: Optional[Dict[str, float]] = None,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Runs a 20-step simulation and returns a structured result for UI or CLI.
    """
    random.seed(seed)
    event_log.clear()
    step_log: List[Dict[str, Any]] = []

    config = load_config()
    if num_deliveries is None:
        num_deliveries = config.get("simulation_defaults", {}).get("initial_deliveries", 5)
    if budget is None:
        budget = config.get("drone_budget", 5000)

    # Step 1: Initialize grid
    grid = create_sample_grid()
    _record_step(step_log, 1, "Initialized 10x10 grid and cell metadata")

    # Step 2: Validate layout
    is_valid, validation_errors = run_validation(grid)
    _record_step(step_log, 2, f"Layout validation complete (valid={is_valid}, issues={len(validation_errors)})")

    # Step 3: Fleet selection
    hubs = _extract_hubs(grid)
    fleet_result = select_best_fleet(hubs, budget=budget, use_both_methods=True)
    _record_step(step_log, 3, "Selected initial fleet using brute-force/GA comparison")

    # Step 4: Generate deliveries
    deliveries = generate_deliveries(grid, count=num_deliveries)
    _record_step(step_log, 4, f"Generated {num_deliveries} delivery requests")

    # Step 5: Assign deliveries to hubs
    deliveries = assign_drones_to_deliveries(deliveries, hubs)
    _record_step(step_log, 5, "Assigned deliveries to nearest hubs")

    # Step 6: Compute routes
    for d in deliveries:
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
        d["full_path"] = [hub]
        if status != "Success":
            d["failed_reason"] = status
        log_event(f"Delivery {d['id']} route status: {status}, cost: {cost:.2f}")
    _record_step(step_log, 6, "Computed routes for all deliveries")

    # Disruption Setup
    if disruption_cell is None:
        disruption_cell = (5, 5)
    disruption_tick = 5
    
    # Anomaly Setup
    if not anomaly_inputs:
        anomaly_inputs = {"battery_drop": 0.9, "speed": 0.5, "route_deviation": 0.2}
    anomaly_tick = 10

    # Physics Loop to capture full drone movements for UI
    active = True
    ticks = 0
    while active and ticks < 100:
        ticks += 1
        active = False
        
        # Step 11: Disruption
        if ticks == disruption_tick:
            grid[disruption_cell[0]][disruption_cell[1]].no_fly = True
            log_event(f"Disruption: Set cell {disruption_cell} as no-fly zone")
            _record_step(step_log, 11, f"Activated no-fly cell at {disruption_cell}")
            
            rerouted = 0
            failed = 0
            for d in deliveries:
                if d["status"] not in ["Completed", "Failed"]:
                    remaining_path = d.get("route", [])[d.get("route_index", 0):]
                    if check_path_collision(remaining_path, grid) >= 0:
                        new_path, new_cost, status = reroute_drone(d["current_pos"], d["remaining_goals"], grid)
                        if new_path:
                            d["route"] = new_path
                            d["route_index"] = 0
                            d["delayed"] = True
                            d["status"] = "Delayed"
                            rerouted += 1
                            log_event(f"Delivery {d['id']} rerouted successfully")
                        else:
                            d["status"] = "Failed"
                            d["failed_reason"] = status
                            failed += 1
                            log_event(f"Delivery {d['id']} failed to reroute")
            _record_step(step_log, 12, f"Reroutes applied: {rerouted}, failures: {failed}")

        # Step 18: Anomaly
        if ticks == anomaly_tick:
            anomaly_label = ml_pipeline.detect_anomaly(
                battery_drop=float(anomaly_inputs.get("battery_drop", 0.9)),
                speed=float(anomaly_inputs.get("speed", 0.5)),
                route_deviation=float(anomaly_inputs.get("route_deviation", 0.2)),
            )
            _record_step(step_log, 18, f"Anomaly detection result: {anomaly_label}")
            if anomaly_label != "Normal":
                for d in deliveries:
                    if d["status"] not in ["Completed", "Failed"]:
                        d["delayed"] = True
                        log_event(f"Anomaly response: Delivery {d['id']} marked delayed")
                        break
        
        # Move Drones
        moved = 0
        completed = 0
        for d in deliveries:
            if d["status"] in ["Completed", "Failed"]:
                d["full_path"].append(d["current_pos"])
                continue
                
            active = True # At least one is still moving
            route = d.get("route", [])
            
            if d["route_index"] < len(route) - 1:
                d["route_index"] += 1
                d["current_pos"] = route[d["route_index"]]
                moved += 1
                
                # Check goal completion
                if d["remaining_goals"] and d["current_pos"] == d["remaining_goals"][0]:
                    d["remaining_goals"].pop(0)
                    
            if d["route_index"] >= len(route) - 1:
                d["status"] = "Completed"
                completed += 1
                
            d["full_path"].append(d["current_pos"])

    # Step 15: Demand forecast
    if not demand_inputs:
        demand_inputs = {"hour": 12, "temp": 20.0, "humidity": 65.0}
    demand = ml_pipeline.predict_demand(
        hour=int(demand_inputs.get("hour", 12)),
        temp=float(demand_inputs.get("temp", 20.0)),
        humidity=float(demand_inputs.get("humidity", 65.0)),
    )
    normalized_demand = _normalize_demand(demand, demand_scale)
    _record_step(step_log, 15, f"Predicted demand={demand} (normalized={normalized_demand:.2f})")

    # Step 16: Integrate demand into fleet
    fleet_result = integrate_demand_estimates(fleet_result, {"predicted_demand": normalized_demand})
    _record_step(step_log, 16, f"Demand integration note: {fleet_result.get('demand_note', 'n/a')}")

    # Step 17: Add extra delivery if demand is high
    if normalized_demand >= 0.7:
        extra = generate_deliveries(grid, count=1)
        extra = assign_drones_to_deliveries(extra, hubs)
        for d in extra:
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
            
            # Pad the past ticks with their hub location so animation starts at t=ticks
            d["full_path"] = [hub] * max(1, ticks)
            
            deliveries.append(d)
        _record_step(step_log, 17, "High demand detected, added one extra delivery")
    else:
        _record_step(step_log, 17, "Demand within normal range, no extra delivery")

    # Step 20: Summary
    completed = sum(1 for d in deliveries if d["status"] == "Completed")
    failed = sum(1 for d in deliveries if d["status"] == "Failed")
    delayed = sum(1 for d in deliveries if d["delayed"])
    summary = {
        "completed": completed,
        "failed": failed,
        "delayed": delayed,
        "total": len(deliveries),
    }
    _record_step(step_log, 20, f"Summary: completed={completed}, delayed={delayed}, failed={failed}")

    return {
        "grid": grid,
        "hubs": hubs,
        "deliveries": deliveries,
        "fleet_result": fleet_result,
        "demand": {"value": demand, "normalized": normalized_demand},
        "anomaly_label": anomaly_label,
        "step_log": step_log,
        "event_log": list(event_log),
        "summary": summary,
        "disruption_tick": disruption_tick,
        "disruption_cell": disruption_cell
    }
