"""
Integration Test: Shahoud's Grid Model with Saif's Fleet Selector, Saif's Fleet Selector with Noor's Path Planner
==================================================================
"""

from src.grid_model import create_sample_grid
from src.layout_validator import run_validation
from src.fleet_selector import extract_hub_locations, select_best_fleet, print_fleet_result
from src.astar_planner import generate_deliveries, assign_drones_to_deliveries, get_delivery_route, log_event, event_log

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

#Generating deliveries using Noor's function
print('\nGenerating deliveries using Noor\'s function...')
#Note: argument is 'count'
deliveries =generate_deliveries(grid, count=5)
print(f'Generated {len(deliveries)} deliveries')

#Assigning drones to deliveries using Noor's function
print('\nAssigning drones to deliveries using Noor\'s function...')
#Note: Noor's function expects the list of 'hubs' coordinates
assign_drones_to_deliveries(deliveries, hubs)
print(f'Assigned {len(deliveries)} hubs to deliveries')

#Getting delivery routes using Noor's function
print('\nGetting delivery routes using Noor\'s function...')
for d in deliveries:
    #Function returns (full_path, total_cost, detailed_segments, status)
    d['route'], d['cost'], d['segments'], d['status'] = get_delivery_route(d['hub'], d['pickup'], d['dropoff'], grid)
print(f'Got {len(deliveries)} delivery routes')

#--- Testing Disruption Handling ---
print('\n--- Testing Disruption Handling (Module 4) ---')
if len(deliveries) >0:
    target=deliveries[0]
    if target['route']:
        #Picking a cell in the middle of the route to block
        mid_cell =target['route'][len(target['route'])//2]
        print(f"ACTivating No-Fly zone at {mid_cell} to test rerouting...")
        grid[mid_cell[0]][mid_cell[1]].no_fly = True
        
        #Checking for collision and reroute
        from src.astar_planner import check_path_collision, reroute_drone
        collision_idx = check_path_collision(target['route'], grid)
        if collision_idx !=-1:
            print(f"Collision detected for Delivery {target['id']}!")

            #Rerouting from the cell before the collision
            current_pos = target['route'][collision_idx-1]
            new_path, new_cost, status = reroute_drone(current_pos, [target['dropoff'], target['hub']], grid)
            if new_path:
                print(f"SUCCESS: Delivery {target['id']} rerouted successfully around {mid_cell}")
            else:
                print(f"INFO: Delivery {target['id']} could not be rerouted ({status})")

#Printing log events
print('\nLog events from event_log:')
for event in event_log:
    print(f" > {event}")

print('\n Integration Successful!')
