"""
Fleet Selection Module
============================

This module implements drone fleet selection using two approaches:
1. Brute-force fleet selector (try all combinations, return best score)
2. Genetic Algorithm fleet selector (chromosome = [light, heavy], mutation, crossover, selection)

The fitness function balances coverage percentage and budget utilization:
    score = (0.75 x coverage%) - (0.25 x budget_used%)

INTEGRATED MODULES:
✓ Grid Model (from Shahoud): Provides Cell objects, create_sample_grid(), load_config()
✓ Layout Validator (from Shahoud): Provides manhattan(), get_neighbors(), run_validation()

DEPENDENCIES:
- Grid Model (from Shahoud): Provides hub locations for coverage calculation
- ML Pipeline (from M. Kumail): Provides demand forecasts for fleet adjustment

CORE SAIF IMPLEMENTATIONS:
✓ DroneType definitions (Light: $1000, Heavy: $1800)
✓ Coverage calculation from hub locations (uses Shahoud's manhattan distance)
✓ Fitness function (0.75 x coverage - 0.25 x budget%)
✓ Brute-force fleet selector
✓ Genetic Algorithm with mutation, crossover, selection
✓ Fleet output formatting
✓ Demand estimate integration

USAGE EXAMPLE:
    from fleet_selector import select_best_fleet, extract_hub_locations
    from grid_model import create_sample_grid
    
    # Create grid using Shahoud's module
    grid = create_sample_grid()
    
    # Extract hubs from grid
    hubs = extract_hub_locations(grid)
    
    # Select fleet using Saif's algorithms
    best_fleet = select_best_fleet(hubs)
    print(best_fleet)

OUTPUT USED BY:
- Abdullah's simulation orchestration (main.py)
- Noor's delivery route generation
"""

import numpy as np
from dataclasses import dataclass
from typing import List, Tuple, Dict, Optional
import random

# Import Shahoud's grid model and layout validator (same folder)
try:
    from grid_model import Cell, create_sample_grid, load_config
    from layout_validator import get_neighbors, manhattan, run_validation
except ImportError:
    # Fallback for when module is imported from parent directory
    from .grid_model import Cell, create_sample_grid, load_config
    from .layout_validator import get_neighbors, manhattan, run_validation


# ============================================================================
# PART 1: DRONE TYPE DEFINITIONS
# ============================================================================

@dataclass
class DroneType:
    """Base drone type with specifications."""
    name: str
    cost: int
    payload: int  # kg
    range: int    # Manhattan distance
    
    def __repr__(self):
        return f"{self.name}(cost={self.cost}, payload={self.payload}kg, range={self.range})"


# Define standard drone types
LIGHT_DRONE = DroneType(name="Light", cost=1000, payload=2, range=12)
HEAVY_DRONE = DroneType(name="Heavy", cost=1800, payload=5, range=20)


# ============================================================================
# PART 2: HUB LOCATION READING & COVERAGE CALCULATION
# ============================================================================

def extract_hub_locations(grid: List[List[Cell]]) -> List[Tuple[int, int]]:
    """
    Read hub locations from Shahoud's shared grid model.
    
    NOTE: This function reads from Shahoud's grid_model.py module,
          which contains the 10x10 grid with Cell objects including 'is_hub' field.
    
    Args:
        grid: 10x10 grid where each cell is a Cell object from grid_model.py
        
    Returns:
        List of (row, col) tuples for all hub locations
    """
    hubs = []
    for row in range(len(grid)):
        for col in range(len(grid[row])):
            if grid[row][col].is_hub:
                hubs.append((row, col))
    return hubs


def calculate_coverage(fleet: Dict[str, int], hubs: List[Tuple[int, int]], grid_size: int = 10) -> float:
    """
    Calculate coverage percentage for a fleet.
    
    Coverage = percentage of grid cells reachable from at least one hub by any drone.
    A cell is reachable if its Manhattan distance to a hub is ≤ drone's range.
    Uses Shahoud's manhattan distance function for consistency.
    
    Args:
        fleet: Dict with 'light' and 'heavy' drone counts
        hubs: List of (row, col) hub locations
        grid_size: Size of the grid (default 10x10)
        
    Returns:
        Coverage percentage (0-100)
    """
    if not hubs:
        return 0.0
    
    # Collect all drones with their ranges
    drones = []
    for _ in range(fleet.get('light', 0)):
        drones.append(LIGHT_DRONE.range)
    for _ in range(fleet.get('heavy', 0)):
        drones.append(HEAVY_DRONE.range)
    
    if not drones:
        return 0.0
    
    max_range = max(drones)
    
    # Count cells reachable from at least one hub
    covered_cells = 0
    for row in range(grid_size):
        for col in range(grid_size):
            # Check if this cell is within range of any hub
            for hub_row, hub_col in hubs:
                # Use Shahoud's manhattan function for consistency
                manhattan_dist = manhattan((row, col), (hub_row, hub_col))
                if manhattan_dist <= max_range:
                    covered_cells += 1
                    break
    
    total_cells = grid_size * grid_size
    coverage_percent = (covered_cells / total_cells) * 100
    return coverage_percent


# ============================================================================
# PART 3: FITNESS FUNCTION
# ============================================================================

def fitness_function(fleet: Dict[str, int], hubs: List[Tuple[int, int]], 
                     budget: int = 10000) -> float:
    """
    Compute fitness score for a fleet configuration.
    
    Fitness = (0.75 × coverage%) − (0.25 × budget_used%)
    
    Args:
        fleet: Dict with 'light' and 'heavy' drone counts
        hubs: List of hub locations from grid
        budget: Maximum budget available (default 10000)
        
    Returns:
        Fitness score (higher is better)
    """
    # Calculate total cost
    total_cost = (fleet.get('light', 0) * LIGHT_DRONE.cost + 
                  fleet.get('heavy', 0) * HEAVY_DRONE.cost)
    
    # Calculate coverage percentage
    coverage_percent = calculate_coverage(fleet, hubs)
    
    # Calculate budget utilization percentage
    budget_used_percent = (total_cost / budget) * 100 if budget > 0 else 0
    
    # Fitness formula
    fitness = (0.75 * coverage_percent) - (0.25 * budget_used_percent)
    
    return fitness


# ============================================================================
# PART 4: BRUTE-FORCE FLEET SELECTOR
# ============================================================================

def brute_force_fleet_selector(hubs: List[Tuple[int, int]], 
                               budget: int = 10000,
                               max_drones: int = 20) -> Dict:
    """
    Brute-force fleet selector: try all valid combinations, return best.
    
    Tries all combinations of light and heavy drones within budget constraints.
    
    Args:
        hubs: List of hub locations
        budget: Maximum budget available
        max_drones: Maximum number of total drones to consider
        
    Returns:
        Dict with keys:
            - 'fleet': {'light': count, 'heavy': count}
            - 'total_cost': int
            - 'coverage': float (percentage)
            - 'fitness': float
            - 'method': 'brute-force'
    """
    best_fitness = -float('inf')
    best_fleet = {'light': 0, 'heavy': 0}
    best_result = None
    
    # Try all combinations
    max_light = budget // LIGHT_DRONE.cost + 1
    max_heavy = budget // HEAVY_DRONE.cost + 1
    
    for num_light in range(max_light):
        for num_heavy in range(max_heavy):
            # Check budget constraint
            total_cost = num_light * LIGHT_DRONE.cost + num_heavy * HEAVY_DRONE.cost
            if total_cost > budget:
                continue
            
            # Check drone count constraint
            if num_light + num_heavy > max_drones:
                continue
            
            # Skip if no drones
            if num_light + num_heavy == 0:
                continue
            
            fleet = {'light': num_light, 'heavy': num_heavy}
            fitness = fitness_function(fleet, hubs, budget)
            
            if fitness > best_fitness:
                best_fitness = fitness
                best_fleet = fleet
                coverage = calculate_coverage(fleet, hubs)
                best_result = {
                    'fleet': best_fleet,
                    'total_cost': total_cost,
                    'coverage': coverage,
                    'fitness': fitness,
                    'method': 'brute-force'
                }
    
    return best_result if best_result else {
        'fleet': {'light': 1, 'heavy': 0},
        'total_cost': LIGHT_DRONE.cost,
        'coverage': 0,
        'fitness': 0,
        'method': 'brute-force'
    }


# ============================================================================
# PART 5: GENETIC ALGORITHM FLEET SELECTOR
# ============================================================================

class FleetGA:
    """Genetic Algorithm for fleet selection optimization."""
    
    def __init__(self, hubs: List[Tuple[int, int]], budget: int = 10000,
                 population_size: int = 50, generations: int = 100,
                 mutation_rate: float = 0.2, max_drones: int = 20):
        """
        Initialize the Genetic Algorithm.
        
        Args:
            hubs: List of hub locations
            budget: Maximum budget
            population_size: Size of population (default 50)
            generations: Number of generations (default 100)
            mutation_rate: Probability of mutation (default 0.2)
            max_drones: Maximum total drones allowed
        """
        self.hubs = hubs
        self.budget = budget
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.max_drones = max_drones
        self.fitness_history = []
        self.best_individual = None
        self.best_fitness = -float('inf')
    
    def create_individual(self) -> np.ndarray:
        """
        Create a random individual (chromosome = [light, heavy]).
        
        Returns:
            Chromosome: [num_light_drones, num_heavy_drones]
        """
        while True:
            light = random.randint(0, 20)
            heavy = random.randint(0, 20)
            
            # Check constraints
            total_cost = light * LIGHT_DRONE.cost + heavy * HEAVY_DRONE.cost
            if total_cost <= self.budget and light + heavy <= self.max_drones and light + heavy > 0:
                return np.array([light, heavy], dtype=int)
    
    def evaluate_fitness(self, individual: np.ndarray) -> float:
        """Evaluate fitness of an individual."""
        fleet = {'light': int(individual[0]), 'heavy': int(individual[1])}
        return fitness_function(fleet, self.hubs, self.budget)
    
    def selection(self, population: List[np.ndarray], fitness_scores: List[float]) -> List[np.ndarray]:
        """
        Tournament selection: select top individuals for reproduction.
        
        Returns:
            Selected parents for crossover
        """
        sorted_indices = np.argsort(fitness_scores)[::-1]  # Sort descending
        
        # Select top 50% as parents
        num_parents = len(population) // 2
        parents = [population[i] for i in sorted_indices[:num_parents]]
        
        return parents
    
    def crossover(self, parent1: np.ndarray, parent2: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        One-point crossover between two parents.
        
        Args:
            parent1, parent2: Parent chromosomes
            
        Returns:
            Tuple of two offspring
        """
        # For 2-element chromosome, crossover simply swaps genes
        if random.random() < 0.5:
            child1 = np.array([parent1[0], parent2[1]], dtype=int)
            child2 = np.array([parent2[0], parent1[1]], dtype=int)
        else:
            child1 = parent1.copy()
            child2 = parent2.copy()
        
        return child1, child2
    
    def mutate(self, individual: np.ndarray) -> np.ndarray:
        """
        Mutation: randomly adjust drone counts.
        
        Args:
            individual: Chromosome to mutate
            
        Returns:
            Mutated chromosome
        """
        mutated = individual.copy()
        
        if random.random() < self.mutation_rate:
            # Mutate light drones
            change = random.randint(-2, 2)
            mutated[0] = max(0, mutated[0] + change)
        
        if random.random() < self.mutation_rate:
            # Mutate heavy drones
            change = random.randint(-2, 2)
            mutated[1] = max(0, mutated[1] + change)
        
        # Ensure constraints with a bounded repair loop
        for _ in range(50):
            total_cost = mutated[0] * LIGHT_DRONE.cost + mutated[1] * HEAVY_DRONE.cost
            total_count = mutated[0] + mutated[1]

            if total_count == 0:
                mutated[0] = 1
                continue

            if total_cost <= self.budget and total_count <= self.max_drones:
                break

            # Reduce the more expensive drone first when over budget
            if total_cost > self.budget and mutated[1] > 0:
                mutated[1] -= 1
                continue
            if total_cost > self.budget and mutated[0] > 0:
                mutated[0] -= 1
                continue

            # Reduce count if exceeding max drones
            if total_count > self.max_drones:
                if mutated[0] >= mutated[1] and mutated[0] > 0:
                    mutated[0] -= 1
                elif mutated[1] > 0:
                    mutated[1] -= 1

        # Fallback if repair did not converge
        total_cost = mutated[0] * LIGHT_DRONE.cost + mutated[1] * HEAVY_DRONE.cost
        total_count = mutated[0] + mutated[1]
        if total_count == 0 or total_cost > self.budget or total_count > self.max_drones:
            return self.create_individual()
        
        return mutated
    
    def evolve(self) -> Dict:
        """
        Run the genetic algorithm.
        
        Returns:
            Dict with best fleet configuration and fitness
        """
        # Initialize population
        population = [self.create_individual() for _ in range(self.population_size)]
        
        # Evolution loop
        for generation in range(self.generations):
            # Evaluate fitness
            fitness_scores = [self.evaluate_fitness(ind) for ind in population]
            
            # Track best individual
            best_idx = np.argmax(fitness_scores)
            best_fitness = fitness_scores[best_idx]
            self.fitness_history.append(best_fitness)
            
            if best_fitness > self.best_fitness:
                self.best_fitness = best_fitness
                self.best_individual = population[best_idx].copy()
            
            # Selection
            parents = self.selection(population, fitness_scores)
            
            # Create new population through crossover and mutation
            new_population = parents.copy()  # Elitism: keep best individuals
            
            while len(new_population) < self.population_size:
                parent1 = random.choice(parents)
                parent2 = random.choice(parents)
                child1, child2 = self.crossover(parent1, parent2)
                child1 = self.mutate(child1)
                child2 = self.mutate(child2)
                
                new_population.extend([child1, child2])
            
            # Trim to population size
            population = new_population[:self.population_size]
        
        # Return best solution found
        best_fleet = {'light': int(self.best_individual[0]), 'heavy': int(self.best_individual[1])}
        total_cost = best_fleet['light'] * LIGHT_DRONE.cost + best_fleet['heavy'] * HEAVY_DRONE.cost
        coverage = calculate_coverage(best_fleet, self.hubs)
        
        return {
            'fleet': best_fleet,
            'total_cost': total_cost,
            'coverage': coverage,
            'fitness': self.best_fitness,
            'method': 'genetic-algorithm',
            'fitness_history': self.fitness_history
        }


def genetic_algorithm_fleet_selector(hubs: List[Tuple[int, int]],
                                     budget: int = 10000,
                                     population_size: int = 50,
                                     generations: int = 100,
                                     mutation_rate: float = 0.2,
                                     max_drones: int = 20) -> Dict:
    """
    Genetic Algorithm fleet selector wrapper.
    
    Args:
        hubs: List of hub locations
        budget: Maximum budget
        population_size: GA population size
        generations: GA generations
        mutation_rate: GA mutation rate
        max_drones: Maximum drones allowed
        
    Returns:
        Dict with best fleet configuration, cost, coverage, and fitness
    """
    ga = FleetGA(hubs, budget, population_size, generations, mutation_rate, max_drones)
    return ga.evolve()


# ============================================================================
# PART 6: OUTPUT & INTEGRATION FUNCTIONS
# ============================================================================

def print_fleet_result(result: Dict, method_name: str = "Fleet Selection") -> None:
    """
    Print formatted fleet selection results.
    
    Args:
        result: Result dict from selector (brute-force or GA)
        method_name: Name to display for the method
    """
    print("\n" + "="*70)
    print(f"{method_name.upper()} RESULT")
    print("="*70)
    print(f"Method: {result.get('method', 'unknown').upper()}")
    print(f"\nSelected Fleet:")
    print(f"  Light Drones:  {result['fleet']['light']} × {LIGHT_DRONE.cost} = ${result['fleet']['light'] * LIGHT_DRONE.cost}")
    print(f"  Heavy Drones:  {result['fleet']['heavy']} × {HEAVY_DRONE.cost} = ${result['fleet']['heavy'] * HEAVY_DRONE.cost}")
    print(f"  Total Cost:    ${result['total_cost']}")
    print(f"\nPerformance Metrics:")
    print(f"  Coverage:      {result['coverage']:.2f}%")
    print(f"  Fitness Score: {result['fitness']:.4f}")
    print("="*70)


def select_best_fleet(hubs: List[Tuple[int, int]], 
                     budget: int = 10000,
                     use_both_methods: bool = True) -> Dict:
    """
    Select the best fleet using one or both methods.
    
    Args:
        hubs: List of hub locations from grid
        budget: Maximum budget available
        use_both_methods: If True, compare both brute-force and GA; if False, use GA only
        
    Returns:
        Best fleet selection result with comparison info
    """
    result = {}
    
    if use_both_methods:
        # Run both methods
        bf_result = brute_force_fleet_selector(hubs, budget)
        ga_result = genetic_algorithm_fleet_selector(hubs, budget)
        
        # Select the better one
        if ga_result['fitness'] > bf_result['fitness']:
            result = ga_result
            result['comparison'] = {
                'brute_force_fitness': bf_result['fitness'],
                'genetic_algorithm_fitness': ga_result['fitness'],
                'winner': 'genetic_algorithm'
            }
        else:
            result = bf_result
            result['comparison'] = {
                'brute_force_fitness': bf_result['fitness'],
                'genetic_algorithm_fitness': ga_result['fitness'],
                'winner': 'brute_force'
            }
    else:
        # Use GA only
        result = genetic_algorithm_fleet_selector(hubs, budget)
    
    return result


def integrate_demand_estimates(fleet_result: Dict, demand_forecast: Optional[Dict] = None) -> Dict:
    """
    Integrate demand estimates from ML module into fleet selection.
    
    This function adjusts fleet selection based on predicted demand from
    the ML regression model. Higher demand may suggest need for more/heavier drones.
    
    Args:
        fleet_result: Result from fleet selector
        demand_forecast: Dict with 'predicted_demand' key from ML module
        
    Returns:
        Adjusted fleet result with demand integration notes
    """
    if not demand_forecast or 'predicted_demand' not in demand_forecast:
        fleet_result['demand_integrated'] = False
        fleet_result['demand_note'] = "No demand forecast available"
        return fleet_result
    
    predicted_demand = demand_forecast.get('predicted_demand', 0)
    fleet_result['demand_integrated'] = True
    fleet_result['predicted_demand'] = predicted_demand
    
    # Simple heuristic: if predicted demand is high, note that more drones might be needed
    if predicted_demand > 0.7:  # Assuming normalized demand
        fleet_result['demand_note'] = "High predicted demand - consider adding more drones for better service"
    elif predicted_demand > 0.4:
        fleet_result['demand_note'] = "Medium predicted demand - current fleet may be adequate"
    else:
        fleet_result['demand_note'] = "Low predicted demand - current fleet has good capacity buffer"
    
    return fleet_result


# ============================================================================
# MAIN EXECUTION (for testing)
# ============================================================================
# NOTE: This section depends on external modules and will be integrated
#       into Abdullah's main simulation orchestration.
#
# Expected inputs:
#   - Hub locations: From Shahoud's grid_model.py (shared grid with is_hub marked)
#   - Demand forecast: From M. Kumail's ML pipeline (demand_forecasting module)
#
# This module will be called by:
#   - Abdullah's simulation loop in main.py (for fleet orchestration)

# if __name__ == "__main__":
#     # Example usage with mock hub locations
#     # NOTE: In actual execution, hubs will come from Shahoud's grid model
#     mock_hubs = [(2, 2), (7, 7), (2, 8), (8, 2)]
#     
#     print("Testing Fleet Selection Module\n")
#     print(f"Hub Locations: {mock_hubs}")
#     print(f"Budget: $10,000")
#     
#     # Test 1: Brute-force selector
#     print("\n" + "-"*70)
#     print("TEST 1: Brute-Force Fleet Selector")
#     print("-"*70)
#     bf_result = brute_force_fleet_selector(mock_hubs)
#     print_fleet_result(bf_result, "Brute-Force Selection")
#     
#     # Test 2: Genetic Algorithm selector
#     print("\n" + "-"*70)
#     print("TEST 2: Genetic Algorithm Fleet Selector")
#     print("-"*70)
#     ga_result = genetic_algorithm_fleet_selector(mock_hubs, generations=50)
#     print_fleet_result(ga_result, "Genetic Algorithm Selection")
#     
#     # Test 3: Combined selection
#     print("\n" + "-"*70)
#     print("TEST 3: Best Fleet Selection (Comparing Both Methods)")
#     print("-"*70)
#     best_result = select_best_fleet(mock_hubs)
#     print_fleet_result(best_result, "Best Fleet Selection")
#     if 'comparison' in best_result:
#         print(f"\nComparison:")
#         print(f"  Brute-Force Fitness:     {best_result['comparison']['brute_force_fitness']:.4f}")
#         print(f"  Genetic Algorithm Fitness: {best_result['comparison']['genetic_algorithm_fitness']:.4f}")
#         print(f"  Winner: {best_result['comparison']['winner'].upper()}")
#     
#     # Test 4: Demand integration
#     print("\n" + "-"*70)
#     print("TEST 4: Demand Integration")
#     print("-"*70)
#     # NOTE: In actual execution, demand forecast will come from M. Kumail's ML module
#     mock_demand = {'predicted_demand': 0.75}
#     integrated_result = integrate_demand_estimates(best_result, mock_demand)
#     print(f"Demand Integration Note: {integrated_result['demand_note']}")
#     print(f"Predicted Demand Level: {integrated_result.get('predicted_demand', 'N/A')}")
