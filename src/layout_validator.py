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
    Returns: List of tuples (rule_id, r, c, message)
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
                        errors.append(("R1", r, c, f"Industrial cell ({r}, {c}) is adjacent to {grid[nr][nc].zone} ({nr}, {nc})"))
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
                    errors.append(("R2", r, c, f"Residential cell ({r}, {c}) has no hubs in the grid"))
                    continue
                min_dist = min(manhattan((r, c), hub) for hub in hubs)
                if min_dist > threshold:
                    errors.append(("R2", r, c, f"Residential cell ({r}, {c}) is {min_dist} cells away from nearest hub (limit: {threshold})"))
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
                    errors.append(("R3", r, c, f"Drone Hub ({r}, {c}) has no charging pads in the grid"))
                    continue
                min_dist = min(manhattan((r, c), pad) for pad in charging_pads)
                if min_dist > threshold:
                    errors.append(("R3", r, c, f"Drone Hub ({r}, {c}) is {min_dist} cells away from nearest charging pad (limit: {threshold})"))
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
        return []
    
    satisfied = False
    for hr, hc in hospitals:
        for pr, pc in pickups:
            if manhattan((hr, hc), (pr, pc)) <= threshold:
                satisfied = True
                break
        if satisfied:
            break
            
    if not satisfied:
        # Suggestion for R4 usually refers to the first hospital found
        errors.append(("R4", hospitals[0][0], hospitals[0][1], "No Hospital has a Medical Pickup point within range"))
        
    return errors

def get_suggestion(rule_id, r, c, grid):
    """
    Greedy suggestion engine to fix CSP violations.
    """
    if rule_id == "R1":
        return f"Convert cell ({r}, {c}) to 'Open Field' or relocate the {grid[r][c].zone}."
    
    elif rule_id == "R2":
        # Suggest placing a hub exactly at (r, c) or nearest free cell
        return f"Add a Drone Hub at ({r}, {c}) to cover this residential area."
        
    elif rule_id == "R3":
        # Suggest placing a charging pad at an adjacent cell
        neighbors = get_neighbors(r, c, grid)
        if neighbors:
            nr, nc = neighbors[0]
            return f"Add a Charging Pad at ({nr}, {nc}) to support Hub at ({r}, {c})."
        return f"Add a Charging Pad near Hub ({r}, {c})."
        
    elif rule_id == "R4":
        neighbors = get_neighbors(r, c, grid)
        if neighbors:
            nr, nc = neighbors[0]
            return f"Add a Medical Pickup point at ({nr}, {nc}) near Hospital at ({r}, {c})."
        return f"Add a Medical Pickup point near Hospital ({r}, {c})."
        
    return "Relocate facilities to satisfy constraints."

def run_validation(grid):
    """
    Runs all 4 CSP rule checkers and prints a structured report with suggestions.
    """
    results = []
    results.extend(check_industrial_safety(grid))
    results.extend(check_residential_coverage(grid))
    results.extend(check_hub_charging(grid))
    results.extend(check_medical_access(grid))
    
    validity = len(results) == 0
    print(f"\n--- AeroNet Lite: Layout Validation Report ---")
    print(f"Layout validity = {validity}")
    
    if not validity:
        for rule_id, r, c, message in results:
            print(f"\nFailed rule {rule_id}: {message}")
            suggestion = get_suggestion(rule_id, r, c, grid)
            print(f"Suggested fix: {suggestion}")
    else:
        print("\nAll CSP rules passed successfully! The layout is optimized for operations.")
    print(f"----------------------------------------------\n")
    
    return validity, results

if __name__ == "__main__":
    from grid_model import create_sample_grid
    grid = create_sample_grid()
    run_validation(grid)
