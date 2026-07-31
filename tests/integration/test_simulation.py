"""
Integration test: full pipeline — grid -> CSP validation -> fleet selection
-> path planning -> disruption/rerouting -> ML forecasting, wired together
through :func:`run_simulation`.
"""

from src.core.grid_model import create_sample_grid
from src.core.layout_validator import run_validation
from src.fleet.fleet_selector import extract_hub_locations, select_best_fleet
from src.planning.astar_planner import (
    assign_drones_to_deliveries,
    check_path_collision,
    generate_deliveries,
    get_delivery_route,
    reroute_drone,
)
from src.simulation.delivery_simulator import run_simulation


def test_grid_fleet_planner_pipeline_integration():
    grid = create_sample_grid(seed=42)
    assert len(grid) == 10 and len(grid[0]) == 10

    is_valid, _ = run_validation(grid)
    assert is_valid is True

    hubs = extract_hub_locations(grid)
    assert len(hubs) > 0

    fleet_result = select_best_fleet(hubs, seed=1)
    assert fleet_result["fleet"]["light"] + fleet_result["fleet"]["heavy"] > 0

    deliveries = generate_deliveries(grid, count=5, seed=1)
    assign_drones_to_deliveries(deliveries, hubs)
    for d in deliveries:
        path, cost, segments, status = get_delivery_route(
            d["hub"], d["pickup"], d["dropoff"], grid
        )
        d["route"], d["status"] = path, status
        assert status == "Success"
        assert path[0] == d["hub"]


def test_disruption_triggers_reroute_around_blocked_cell():
    grid = create_sample_grid(seed=42)
    hubs = extract_hub_locations(grid)
    deliveries = generate_deliveries(grid, count=5, seed=1)
    assign_drones_to_deliveries(deliveries, hubs)

    target = deliveries[0]
    path, cost, segments, status = get_delivery_route(
        target["hub"], target["pickup"], target["dropoff"], grid
    )
    assert status == "Success"
    assert len(path) > 2

    mid_cell = path[len(path) // 2]
    grid[mid_cell[0]][mid_cell[1]].no_fly = True

    collision_idx = check_path_collision(path, grid)
    assert collision_idx != -1

    current_pos = path[collision_idx - 1]
    new_path, new_cost, reroute_status = reroute_drone(
        current_pos, [target["dropoff"], target["hub"]], grid
    )
    assert reroute_status in ("Success",) or "Reroute failed" in reroute_status
    if reroute_status == "Success":
        assert mid_cell not in new_path


def test_run_simulation_end_to_end_result_shape():
    result = run_simulation(num_deliveries=5, seed=42)

    assert result["anomaly_label"] in (
        "Normal",
        "Battery Anomaly",
        "Route Anomaly",
        "Sensor Spike",
    )
    summary = result["summary"]
    assert summary["total"] == len(result["deliveries"])
    assert summary["completed"] + summary["failed"] <= summary["total"]
    assert isinstance(result["event_log"], list)
    assert isinstance(result["step_log"], list)


def test_run_simulation_is_deterministic_with_seed():
    result_a = run_simulation(num_deliveries=5, seed=7)
    result_b = run_simulation(num_deliveries=5, seed=7)
    assert result_a["summary"] == result_b["summary"]
    assert result_a["anomaly_label"] == result_b["anomaly_label"]
