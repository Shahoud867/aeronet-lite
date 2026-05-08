import json
import os
import csv
import random
from dataclasses import dataclass

@dataclass
class Cell:
    """
    Represents a single cell in the 10x10 city grid.
    Fields match README.md Section 2 requirements.
    """
    row: int
    col: int
    zone: str
    density: int
    density_level: str = "Low"  # Category: Low, Medium, or High
    is_hub: bool = False
    is_charging: bool = False
    is_medical_pickup: bool = False
    no_fly: bool = False
    demand: float = 0.0

def load_config():
    """Loads simulation configuration from config.json."""
    config_path = os.path.join(os.path.dirname(__file__), "..", "config.json")
    try:
        with open(config_path, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"grid_dimensions": [10, 10], "drone_budget": 5000, "num_deliveries": 10}

def load_density_data():
    """
    Loads city population density data from Kaggle dataset (uscitypopdensity.csv).
    Maps to density levels based on the column 'Population Density (Persons/Square Mile)'.
    """
    data_path = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "uscitypopdensity.csv")
    densities = []
    try:
        with open(data_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                val = float(row["Population Density (Persons/Square Mile)"])
                densities.append(val)
    except (FileNotFoundError, KeyError, ValueError):
        # Fallback values if data loading fails
        densities = [1000, 3000, 8000]
    return densities

def create_sample_grid():
    """
    Creates and returns a populated 10x10 grid for testing purposes.
    The grid dimensions are read from config.json.
    """
    config = load_config()
    rows, cols = config.get("grid_dimensions", [10, 10])
    density_values = load_density_data()
    
    grid = [[None for _ in range(cols)] for _ in range(rows)]
    
    for r in range(rows):
        for c in range(cols):
            # Default initialization
            zone = "Open Field"
            # Pick a density value from the dataset randomly
            density = random.choice(density_values) if density_values else 100
            
            is_hub = False
            is_charging = False
            is_medical_pickup = False
            no_fly = False
            demand = 0.0
            
            # Place some Hubs
            if (r, c) in [(0, 0), (9, 9), (5, 5), (3, 3)]:
                is_hub = True
                zone = "Industrial" # Hubs often in industrial zones
            
            # Place some Charging Pads near Hubs (for R3)
            if (r, c) in [(0, 1), (8, 9), (5, 6), (3, 4)]:
                is_charging = True
            
            # Place some Residential areas (for R2)
            if 2 <= r <= 4 and 2 <= c <= 4:
                zone = "Residential"
                density = 5000
                demand = 5.0
            
            # Place a Hospital and Medical Pickup (for R4)
            if (r, c) == (7, 7):
                zone = "Hospital"
                density = 2000
            if (r, c) == (7, 8):
                is_medical_pickup = True
            
            # Place a School (for R1)
            if (r, c) == (1, 1):
                zone = "School"
                
            # Determine Density Level Label (Required by README/Rubric)
            if density > 6000:
                density_level = "High"
            elif density > 2500:
                density_level = "Medium"
            else:
                density_level = "Low"

            grid[r][c] = Cell(
                row=r,
                col=c,
                zone=zone,
                density=int(density),
                density_level=density_level,
                is_hub=is_hub,
                is_charging=is_charging,
                is_medical_pickup=is_medical_pickup,
                no_fly=no_fly,
                demand=demand
            )
            
    return grid

if __name__ == "__main__":
    sample_grid = create_sample_grid()
    print(f"Created {len(sample_grid)}x{len(sample_grid[0])} grid.")
    print(f"Sample cell (0,0): {sample_grid[0][0]}")
