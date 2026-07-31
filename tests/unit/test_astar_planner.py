from src.planning.astar_planner import (
    assign_drones_to_deliveries,
    astar,
    check_path_collision,
    generate_deliveries,
    get_delivery_route,
    reroute_drone,
)


def test_astar_finds_direct_path_on_open_grid(grid):
    path, cost, status = astar((0, 0), (0, 3), grid)
    assert status == "Success"
    assert path[0] == (0, 0)
    assert path[-1] == (0, 3)
    assert cost > 0


def test_astar_trivial_path_when_start_equals_goal(grid):
    path, cost, status = astar((2, 2), (2, 2), grid)
    assert path == [(2, 2)]
    assert cost == 0.0
    assert status == "Success"


def test_astar_fails_when_goal_is_no_fly(grid):
    grid[0][3].no_fly = True
    path, cost, status = astar((0, 0), (0, 3), grid)
    assert path is None
    assert cost == float("inf")
    assert "no-fly" in status.lower()


def test_check_path_collision_detects_blocked_cell(grid):
    path = [(0, 0), (0, 1), (0, 2)]
    grid[0][1].no_fly = True
    assert check_path_collision(path, grid) == 1


def test_check_path_collision_returns_minus_one_when_clear(grid):
    path = [(0, 0), (0, 1), (0, 2)]
    assert check_path_collision(path, grid) == -1


def test_generate_deliveries_is_deterministic_with_seed(grid):
    a = generate_deliveries(grid, count=5, seed=3)
    b = generate_deliveries(grid, count=5, seed=3)
    assert [d["pickup"] for d in a] == [d["pickup"] for d in b]
    assert [d["dropoff"] for d in a] == [d["dropoff"] for d in b]


def test_assign_drones_to_deliveries_picks_nearest_hub(grid, hubs):
    deliveries = generate_deliveries(grid, count=3, seed=1)
    assign_drones_to_deliveries(deliveries, hubs)
    for d in deliveries:
        assert d["hub"] in hubs
        assert d["status"] == "Assigned"


def test_get_delivery_route_round_trip(grid, hubs):
    hub = hubs[0]
    path, cost, segments, status = get_delivery_route(hub, (0, 1), (0, 2), grid)
    assert status == "Success"
    assert path[0] == hub
    assert path[-1] == hub
    assert len(segments) == 3


def test_reroute_drone_avoids_new_no_fly_zone(grid):
    grid[5][5].no_fly = True
    path, cost, status = reroute_drone((5, 4), [(5, 6)], grid)
    assert status == "Success"
    assert (5, 5) not in path
