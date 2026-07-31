from src.fleet.fleet_selector import (
    brute_force_fleet_selector,
    calculate_coverage,
    extract_hub_locations,
    genetic_algorithm_fleet_selector,
    integrate_demand_estimates,
    select_best_fleet,
)


def test_extract_hub_locations_matches_grid_hubs(grid, hubs):
    assert set(extract_hub_locations(grid)) == set(hubs)


def test_brute_force_fleet_selector_respects_budget(hubs):
    result = brute_force_fleet_selector(hubs, budget=2000)
    light, heavy = result["fleet"]["light"], result["fleet"]["heavy"]
    assert light * 1_000 + heavy * 1_800 <= 2000
    assert result["method"] == "brute-force"


def test_genetic_algorithm_fleet_selector_is_deterministic_with_seed(hubs):
    a = genetic_algorithm_fleet_selector(hubs, budget=5000, seed=42)
    b = genetic_algorithm_fleet_selector(hubs, budget=5000, seed=42)
    assert a["fleet"] == b["fleet"]
    assert a["fitness"] == b["fitness"]


def test_select_best_fleet_returns_comparison(hubs):
    result = select_best_fleet(hubs, budget=5000, use_both_methods=True, seed=1)
    assert "comparison" in result
    assert result["comparison"]["winner"] == result["method"]


def test_calculate_coverage_is_a_percentage(hubs):
    coverage = calculate_coverage({"light": 1, "heavy": 0}, hubs)
    assert 0.0 <= coverage <= 100.0


def test_calculate_coverage_zero_with_no_drones(hubs):
    assert calculate_coverage({"light": 0, "heavy": 0}, hubs) == 0.0


def test_integrate_demand_estimates_adds_note(hubs):
    base = select_best_fleet(hubs, budget=5000, use_both_methods=False, seed=1)
    updated = integrate_demand_estimates(base, {"predicted_demand": 0.9})
    assert "demand_note" in updated
