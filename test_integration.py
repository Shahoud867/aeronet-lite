"""
Integration Test: Shahoud's Grid Model with Saif's Fleet Selector
==================================================================
"""

from src.grid_model import create_sample_grid
from src.layout_validator import run_validation
from src.fleet_selector import extract_hub_locations, select_best_fleet, print_fleet_result

# Create grid using Shahoud's module
print('Creating grid using Shahoud\'s grid_model...')
grid = create_sample_grid()
print(f'Grid created: {len(grid)}x{len(grid[0])}')

# Validate layout using Shahoud's validator
print('\nRunning CSP validation...')
validity, results = run_validation(grid)

# Extract hubs using Saif's function
print('Extracting hub locations...')
hubs = extract_hub_locations(grid)
print(f'Found {len(hubs)} hubs at: {hubs}')

# Select fleet using Saif's algorithms
print('\nSelecting fleet using Saif\'s algorithms...')
best_fleet = select_best_fleet(hubs)
print_fleet_result(best_fleet, 'Integrated Fleet Selection')

print('\nIntegration successful!')
