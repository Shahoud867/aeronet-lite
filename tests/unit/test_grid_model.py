from src.core.grid_model import HUB_POSITIONS, create_sample_grid


def test_grid_dimensions_match_config():
    grid = create_sample_grid(seed=1)
    assert len(grid) == 10
    assert len(grid[0]) == 10


def test_grid_is_deterministic_with_seed():
    grid_a = create_sample_grid(seed=7)
    grid_b = create_sample_grid(seed=7)
    densities_a = [cell.density for row in grid_a for cell in row]
    densities_b = [cell.density for row in grid_b for cell in row]
    assert densities_a == densities_b


def test_grid_varies_across_seeds():
    grid_a = create_sample_grid(seed=1)
    grid_b = create_sample_grid(seed=2)
    densities_a = [cell.density for row in grid_a for cell in row]
    densities_b = [cell.density for row in grid_b for cell in row]
    assert densities_a != densities_b


def test_hub_cells_flagged_correctly(grid):
    hub_cells = {(r, c) for r, row in enumerate(grid) for c, cell in enumerate(row) if cell.is_hub}
    assert hub_cells == set(HUB_POSITIONS)


def test_hospital_and_medical_pickup_present(grid):
    zones = {cell.zone for row in grid for cell in row}
    assert "Hospital" in zones
    assert any(cell.is_medical_pickup for row in grid for cell in row)
