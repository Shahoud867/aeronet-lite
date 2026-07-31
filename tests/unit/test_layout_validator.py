from src.core.layout_validator import manhattan, run_validation, validation_report


def test_manhattan_distance():
    assert manhattan((0, 0), (3, 4)) == 7
    assert manhattan((2, 2), (2, 2)) == 0


def test_sample_grid_passes_csp_validation(grid):
    is_valid, errors = run_validation(grid)
    assert is_valid is True
    assert errors == []


def test_validation_report_shape(grid):
    report = validation_report(grid)
    assert report["is_valid"] is True
    assert report["error_count"] == 0
    assert report["errors"] == []


def test_residential_coverage_violation_detected(grid):
    for row in grid:
        for cell in row:
            if cell.is_hub:
                cell.is_hub = False
    is_valid, errors = run_validation(grid)
    assert is_valid is False
    assert any(rule == "R2" for rule, *_ in errors)
