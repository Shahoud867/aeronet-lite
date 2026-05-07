import json
import os

def load_config():
    """Loads simulation configuration from config.json."""
    config_path = os.path.join(os.path.dirname(__file__), "..", "config.json")
    try:
        with open(config_path, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {
            "grid_dimensions": [10, 10], 
            "csp_thresholds": {
                "residential_hub_dist": 3,
                "hub_charging_dist": 2,
                "hospital_medical_pickup_dist": 1
            }
        }

def get_neighbors(row, col, grid):
    """
    Returns valid adjacent cells (up, down, left, right) that stay within grid bounds.
    """
    rows = len(grid)
    cols = len(grid[0])
    neighbors = []
    
    # Adjacent directions: (row_offset, col_offset)
    directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    
    for dr, dc in directions:
        nr, nc = row + dr, col + dc
        if 0 <= nr < rows and 0 <= nc < cols:
            neighbors.append((nr, nc))
            
    return neighbors

def manhattan(a, b):
    """
    Returns the Manhattan distance between two points a and b.
    a and b should be tuples or lists of (row, col).
    """
    return abs(a[0] - b[0]) + abs(a[1] - b[1])

def check_industrial_safety(grid):
    """
    Rule R1: Industrial cells cannot be directly adjacent to Schools or Hospitals.
    """
    errors = []
    rows = len(grid)
    cols = len(grid[0])
    for r in range(rows):
        for c in range(cols):
            if grid[r][c].zone == "Industrial":
                neighbors = get_neighbors(r, c, grid)
                for nr, nc in neighbors:
                    if grid[nr][nc].zone in ["School", "Hospital"]:
                        errors.append(f"Rule R1 Violation: Industrial cell ({r}, {c}) is adjacent to {grid[nr][nc].zone} ({nr}, {nc})")
    return errors

def check_residential_coverage(grid):
    """
    Rule R2: Every Residential cell must be within 3 Manhattan cells of a Drone Hub.
    """
    errors = []
    config = load_config()
    threshold = config.get("csp_thresholds", {}).get("residential_hub_dist", 3)
    
    hubs = [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c].is_hub]
    
    for r in range(len(grid)):
        for c in range(len(grid[0])):
            if grid[r][c].zone == "Residential":
                if not hubs:
                    errors.append(f"Rule R2 Violation: Residential cell ({r}, {c}) has no hubs in the grid")
                    continue
                min_dist = min(manhattan((r, c), hub) for hub in hubs)
                if min_dist > threshold:
                    errors.append(f"Rule R2 Violation: Residential cell ({r}, {c}) is more than {threshold} cells away from every hub (closest: {min_dist})")
    return errors

def check_hub_charging(grid):
    """
    Rule R3: Every Drone Hub must have a Charging Pad within 2 cells.
    """
    errors = []
    config = load_config()
    threshold = config.get("csp_thresholds", {}).get("hub_charging_dist", 2)
    
    charging_pads = [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c].is_charging]
    
    for r in range(len(grid)):
        for c in range(len(grid[0])):
            if grid[r][c].is_hub:
                if not charging_pads:
                    errors.append(f"Rule R3 Violation: Drone Hub ({r}, {c}) has no charging pads in the grid")
                    continue
                min_dist = min(manhattan((r, c), pad) for pad in charging_pads)
                if min_dist > threshold:
                    errors.append(f"Rule R3 Violation: Drone Hub ({r}, {c}) does not have a Charging Pad within {threshold} cells (closest: {min_dist})")
    return errors

def check_medical_access(grid):
    """
    Rule R4: At least one Hospital must have a Medical Pickup point within 1 cell.
    """
    errors = []
    config = load_config()
    threshold = config.get("csp_thresholds", {}).get("hospital_medical_pickup_dist", 1)
    
    hospitals = [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c].zone == "Hospital"]
    pickups = [(r, c) for r in range(len(grid)) for c in range(len(grid[0])) if grid[r][c].is_medical_pickup]
    
    if not hospitals:
        return [] # No hospitals to check
    
    satisfied = False
    for hr, hc in hospitals:
        for pr, pc in pickups:
            if manhattan((hr, hc), (pr, pc)) <= threshold:
                satisfied = True
                break
        if satisfied:
            break
            
    if not satisfied:
        errors.append(f"Rule R4 Violation: No Hospital has a Medical Pickup point within {threshold} cell(s)")
        
    return errors

def run_validation(grid):
    """
    Runs all 4 CSP rule checkers and prints a structured report.
    Output matches format in README.md Section 3.
    """
    results = [
        ("R1", check_industrial_safety(grid)),
        ("R2", check_residential_coverage(grid)),
        ("R3", check_hub_charging(grid)),
        ("R4", check_medical_access(grid))
    ]
    
    all_errors = []
    for rule_id, errors in results:
        all_errors.extend(errors)
        
    validity = len(all_errors) == 0
    print(f"\n--- Layout Validation Report ---")
    print(f"Layout validity = {validity}")
    
    if not validity:
        for rule_id, errors in results:
            if errors:
                for error in errors:
                    print(f"Failed rule {rule_id}: {error}")
                    # Suggestions will be enhanced in Step 5
                    print(f"Suggested fix: [Placeholder] Check constraints near offending cell.")
    else:
        print("All rules passed!")
    print(f"--------------------------------\n")
    
    return validity, all_errors

if __name__ == "__main__":
    from grid_model import create_sample_grid
    grid = create_sample_grid()
    run_validation(grid)
