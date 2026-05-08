"""
Path Planning & Disruption Module
=================================

This module implements the core navigation intelligence for the AeroNet Lite project.
It handles point-to-point routing, multi-segment delivery orchestration, and 
real-time rerouting when environmental disruptions (No-Fly zones) occur.

INTEGRATED MODULES:
✓ Grid Model (from Shahoud): Provides Cell data and zone types
✓ Layout Validator (from Shahoud): Provides manhattan() and get_neighbors()
✓ Simulation (from Abdullah): Consumes the shared event_log

DEPENDENCIES:
- Grid Model (from Shahoud): Provides operational constraints
- Fleet Selector (from Saif): Provides hub starting points for assignment

CORE NOOR IMPLEMENTATIONS:
✓ A* Search Algorithm (with Manhattan heuristic)
✓ Operational Cost Model (1.0 default, 0.8 for Commercial)
✓ Mission Orchestration (Hub -> Pickup -> Drop-off -> Hub)
✓ Real-time Disruption Detection (Collision checking)
✓ Dynamic Rerouting (Replanning mid-flight)
✓ Shared Event Logging for system coordination
✓ A* Path Comparison Mode (Part 2 Enhancement)

USAGE EXAMPLE:
    from astar_planner import astar, get_delivery_route, generate_deliveries
    from grid_model import create_sample_grid
    
    # Create grid and mission
    grid = create_sample_grid()
    deliveries = generate_deliveries(grid)
    
    # Calculate full route for a delivery
    path, cost, segments, status = get_delivery_route(hub, pickup, dropoff, grid)
    print(f"Mission Status: {status}, Total Path Cost: {cost}")

OUTPUT USED BY:
- Abdullah's simulation orchestration (main.py)
- All team modules via shared event_log
"""

import random

import heapq
import os
import sys

# Add the project root to sys.path to allow running this script directly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.grid_model import Cell
from src.layout_validator import manhattan, get_neighbors

#Shared event log to coordinate with Module 5 (Abdullah)
#Every significant routing event or disruption is logged here.
event_log=[]

def log_event(message):
    """
    Adds a message to the shared event log and prints to console.
    This ensures all team members can see pathfinding decisions during simulation.
    """
    event_log.append(message)
    print(f"[EVENT]: {message}")

def get_step_cost(cell: Cell):
    """
    Returns the traversal cost for a specific cell.
    - Standard zones (Open Field, Residential, etc.) cost 1.0.
    - Commercial Corridors provide a 20% discount (0.8) to encourage efficient routing.
    """
    if cell.zone =="Commercial":
        return 0.8
    return 1.0

def astar(start_pos,goal_pos,grid):
    """
    Standard A* algorithm to find the lowest-cost path from start_pos to goal_pos.
    
    Args:
        start_pos (tuple): (row, col) coordinates of starting point.
        goal_pos (tuple): (row, col) coordinates of destination point.
        grid (list): 2D list of Cell objects.
        
    Returns:
        tuple: (path, total_cost, status_message)
               - path: List of (r, c) tuples representing the route.
               - total_cost: Sum of traversal costs along the path.
               - status_message: Descriptive string for logging.
    """
    rows=len(grid)
    cols=len(grid[0])
    
    start=tuple(start_pos)
    goal=tuple(goal_pos)
    
    #Requirement: Blocking cells where no_fly =True
    if grid[start[0]][start[1]].no_fly:
        return None, float('inf'), "Start position is in a no-fly zone."
    if grid[goal[0]][goal[1]].no_fly:
        return None, float('inf'), "Goal position is in a no-fly zone."

    #Priority Queue stores: (f_score,current_g_score,current_node)
    #f_score =g_score +heuristic (Manhattan)
    pq=[(0,0,start)]
    came_from={} #For path reconstruction
    cost_so_far ={start: 0}
    
    while pq:
        _, current_cost,current =heapq.heappop(pq)
        
        #Goal checking
        if current ==goal:
            break
            
        for next_pos in get_neighbors(current[0], current[1], grid):
            nr,nc =next_pos
            
            #Skipping obstacles
            if grid[nr][nc].no_fly:
                continue
                
            #Calculating cost to move to this neighbor
            new_cost =current_cost +get_step_cost(grid[nr][nc])
            
            #If this is the best path found so far to this neighbor
            if next_pos not in cost_so_far or new_cost <cost_so_far[next_pos]:
                cost_so_far[next_pos] =new_cost
                #Manhattan distance is admissible and consistent for 4-directional grids
                priority =new_cost +manhattan(next_pos, goal)
                heapq.heappush(pq,(priority, new_cost, next_pos))
                came_from[next_pos] =current
                
    #Checking if a path was actually found
    if goal not in came_from and start !=goal:
        return None,float('inf'),"No valid path found."
        
    #Reconstructing path using parent pointers
    path =[]
    curr =goal
    while curr !=start:
        path.append(curr)
        curr =came_from[curr]
    path.append(start)
    path.reverse()
    
    return path,cost_so_far[goal],"Success"

def get_delivery_route(hub_pos, pickup_pos, dropoff_pos, grid):
    """
    Chains three A* segments to form a complete delivery mission.
    Mission: Hub -> Pickup (Load) -> Drop-off (Deliver) -> Hub (Return)
    
    Returns:
        tuple: (full_path, total_cost, detailed_segments, status)
    """
    segments=[
        (hub_pos, pickup_pos, "Hub to Pickup"),
        (pickup_pos, dropoff_pos, "Pickup to Drop-off"),
        (dropoff_pos, hub_pos, "Drop-off to Hub")
    ]
    
    full_path =[]
    total_cost=0
    detailed_segments=[]
    
    for start,goal,label in segments:
        path,cost,status =astar(start,goal,grid)
        if not path:
            return None, float('inf'),[],f"Failed at segment: {label} - {status}"
        
        #Avoiding duplicating the junction node (end of current == start of next)
        if full_path:
            full_path.extend(path[1:])
        else:
            full_path.extend(path)
            
        total_cost +=cost
        detailed_segments.append({"label":label,"path":path,"cost":cost})
        
    return full_path,total_cost,detailed_segments,"Success"

def check_path_collision(path, grid):
    """
    Validates if an active route is still safe.
    Called when a no-fly cell is activated mid-simulation.
    
    Returns:
        int: Index of the first blocked cell in path, or -1 if safe.
    """
    for i,(r, c) in enumerate(path):
        if grid[r][c].no_fly:
            return i
    return -1

def reroute_drone(current_pos, destination_list, grid):
    """
    Performs real-time replanning for an active drone mission.
    Recalculates segments from the current position to remaining goals.
    """
    full_path=[]
    total_cost =0
    
    curr=current_pos
    for dest in destination_list:
        path,cost,status =astar(curr,dest,grid)
        if not path:
            return None,float('inf'),f"Reroute failed: {status}"
        
        if full_path:
            full_path.extend(path[1:])
        else:
            full_path.extend(path)
        total_cost +=cost
        curr = dest
        
    return full_path,total_cost,"Success"

def generate_deliveries(grid, count=5):
    """
    Requirement Module 3: Generate 5-10 random delivery requests.
    A request defines where a drone must pick up and drop off a package.
    """
    rows, cols =len(grid),len(grid[0])
    deliveries=[]
    
    #Filtering valid cells for pickup/dropoff (not no-fly zones)
    valid_cells=[(r, c)for r in range(rows)for c in range(cols)if not grid[r][c].no_fly]
    
    for i in range(count):
        pickup=random.choice(valid_cells)
        dropoff=random.choice(valid_cells)
        #Ensuring pickup and dropoff aren't the same cell
        while dropoff ==pickup:
            dropoff =random.choice(valid_cells)
        deliveries.append({
            "id":i+1,
            "pickup":pickup,
            "dropoff":dropoff,
            "status":"Pending"
        })
        
    log_event(f"Generated {count} delivery requests.")
    return deliveries

def assign_drones_to_deliveries(deliveries, hubs):
    """
    Requirement Module 3: Nearest-drone assignment logic.
    Each delivery is assigned to the closest Hub where a fleet is stationed.
    """
    for d in deliveries:
        pickup = d["pickup"]
        #Selecting the hub with the minimum Manhattan distance to the pickup point
        nearest_hub =min(hubs, key=lambda h: manhattan(h, pickup))
        d["hub"] =nearest_hub
        d["status"]="Assigned"
        log_event(f"Delivery {d['id']} assigned to Hub at {nearest_hub}")
    return deliveries

def compare_paths(start,goal,grid):
    """
    Additional Task: A* Path Comparison Mode.
    Compares routing with and without considering No-Fly zones.
    Visualizes the efficiency cost of safety restrictions.
    """
    #1.Path ignoring no-fly (temporary override)
    original_no_fly =[]
    for r in range(len(grid)):
        for c in range(len(grid[0])):
            if grid[r][c].no_fly:
                original_no_fly.append((r, c))
                grid[r][c].no_fly =False
    
    path_no_disruption,cost_no_disruption, _ = astar(start, goal, grid)
    
    #Restoring environmental constraints
    for r, c in original_no_fly:
        grid[r][c].no_fly =True
        
    # 2.Path considering current no-fly constraints
    path_with_disruption,cost_with_disruption, status =astar(start, goal, grid)
    
    return {
        "without_disruption": {"path": path_no_disruption,"cost": cost_no_disruption},
        "with_disruption": {"path": path_with_disruption,"cost": cost_with_disruption},
        "status": status
    }

if __name__ =="__main__":
    from src.grid_model import create_sample_grid
    
    #Setup test environment
    grid =create_sample_grid()

    #1. Identifying Hub Locations
    hubs =[(r,c)for r in range(len(grid))for c in range(len(grid[0]))if grid[r][c].is_hub]
    
    #2. Generating deliveries
    deliveries=generate_deliveries(grid, count=5)
    
    #3. Assignment
    deliveries=assign_drones_to_deliveries(deliveries, hubs)
    
    #4. Routing
    active_routes=[]
    for d in deliveries:
        path,cost,segments,status =get_delivery_route(d["hub"],d["pickup"],d["dropoff"],grid)
        if path:
            d["path"] =path
            d["cost"] =cost
            d["status"]="In Progress"
            active_routes.append(d)
            log_event(f"Delivery {d['id']} route planned. Cost: {cost:.2f}")
        else:
            d["status"] ="Failed"
            log_event(f"Delivery {d['id']} failed: {status}")

    #5. Simulating Real-time Disruption (No-Fly cell activation)
    if active_routes:
        target_delivery =active_routes[0]
        #Picking a node in the middle of the path to block
        block_node =target_delivery["path"][len(target_delivery["path"])//2]
        log_event(f"DISRUPTION: Activating No-Fly zone at {block_node}")
        grid[block_node[0]][block_node[1]].no_fly=True
        
        #6. Detection & Re-planning
        for d in active_routes:
            collision_idx =check_path_collision(d["path"], grid)
            if collision_idx !=-1:
                log_event(f"Delivery {d['id']} path BLOCKED at {d['path'][collision_idx]}")
                #Rerouting from one cell before the block
                current_pos =d["path"][collision_idx-1]
                new_path,new_cost,status =reroute_drone(current_pos, [d["dropoff"], d["hub"]], grid)
                
                if new_path:
                    #Updating active path
                    d["path"]=d["path"][:collision_idx-1] +new_path
                    d["status"]="Rerouted"
                    log_event(f"Delivery {d['id']} successfully REROUTED to avoid obstacle.")
                else:
                    d["status"]="Failed"
                    log_event(f"Delivery {d['id']} REROUTE FAILED: {status}")

    print("\n--- Running Unit Tests ---")
    try:
        import pytest
        pytest.main([__file__])
    except ImportError:
        print("Pytest not found. Skipping automated tests.")

# --- UNIT TESTS (Module 3 & 4 Validation) ---

import pytest

@pytest.fixture
def grid_fixture():
    from src.grid_model import create_sample_grid
    return create_sample_grid()

def test_astar_direct_path(grid_fixture):
    start=(0,0); goal=(0,2)
    path,cost,status=astar(start,goal,grid_fixture)
    assert status=="Success" and len(path)==3

def test_astar_no_fly(grid_fixture):
    start=(0,0); goal=(0,2)
    grid_fixture[0][1].no_fly=True
    path, cost, status =astar(start,goal,grid_fixture)
    assert status =="Success" and (0,1) not in path

def test_commercial_cost(grid_fixture):
    grid_fixture[5][5].zone ="Commercial"
    grid_fixture[5][5].no_fly=False
    assert get_step_cost(grid_fixture[5][5]) ==0.8

def test_delivery_route(grid_fixture):
    path, cost, segments, status=get_delivery_route((0,0), (7,8), (3,3), grid_fixture)
    assert status=="Success" and len(segments)==3
