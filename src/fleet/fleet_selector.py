"""
Fleet Selector
==============

Selects the optimal drone fleet composition under a fixed budget using two
complementary approaches:

1. **Brute-force search** — exhaustively evaluates all valid (light, heavy)
   drone count combinations and returns the highest-scoring configuration.

2. **Genetic Algorithm (GA)** — evolves a population of fleet configurations
   over multiple generations using selection, crossover, and mutation.  Often
   converges faster than brute-force on larger search spaces.

Both methods score fleets with the same fitness function::

    fitness = (0.75 × coverage%) − (0.25 × budget_used%)

The :func:`select_best_fleet` function runs both methods, compares their
fitness scores, and returns the winner with a comparison summary.

Drone types
-----------
========================  ========  ==========  ========
Type                      Cost      Payload     Range
========================  ========  ==========  ========
Light Drone               $1,000    2 kg        12 cells
Heavy Drone               $1,800    5 kg        20 cells
========================  ========  ==========  ========
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np

from src.core.layout_validator import manhattan

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Type aliases
# ---------------------------------------------------------------------------

Pos = Tuple[int, int]
FleetDict = Dict[str, int]
ResultDict = Dict


# ---------------------------------------------------------------------------
# Drone type definitions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DroneType:
    """Immutable specification for a drone model."""

    name: str
    cost: int
    payload: int   # kg
    range: int     # Manhattan cells

    def __repr__(self) -> str:
        return f"DroneType(name={self.name!r}, cost=${self.cost}, payload={self.payload}kg, range={self.range})"


LIGHT_DRONE = DroneType(name="Light", cost=1_000, payload=2, range=12)
HEAVY_DRONE = DroneType(name="Heavy", cost=1_800, payload=5, range=20)

_DRONE_TYPES: Tuple[DroneType, ...] = (LIGHT_DRONE, HEAVY_DRONE)


# ---------------------------------------------------------------------------
# Coverage calculation
# ---------------------------------------------------------------------------


def extract_hub_locations(grid: List[List]) -> List[Pos]:
    """
    Extract the ``(row, col)`` positions of all hub cells from the grid.

    Args:
        grid: 2-D list of :class:`~src.core.grid_model.Cell` objects.

    Returns:
        List of hub positions.
    """
    return [
        (r, c)
        for r, row in enumerate(grid)
        for c, cell in enumerate(row)
        if cell.is_hub
    ]


def calculate_coverage(
    fleet: FleetDict,
    hubs: List[Pos],
    grid_size: int = 10,
) -> float:
    """
    Compute the grid coverage percentage for a fleet configuration.

    A cell is considered *covered* when it is within Manhattan range of at
    least one hub, where range is the maximum drone range in the fleet.

    Args:
        fleet:     ``{"light": n, "heavy": m}`` drone counts.
        hubs:      List of hub positions.
        grid_size: Side length of the square grid (default 10).

    Returns:
        Coverage percentage in the range ``[0.0, 100.0]``.
    """
    if not hubs:
        return 0.0

    drone_ranges = (
        [LIGHT_DRONE.range] * fleet.get("light", 0)
        + [HEAVY_DRONE.range] * fleet.get("heavy", 0)
    )
    if not drone_ranges:
        return 0.0

    max_range = max(drone_ranges)
    covered = sum(
        1
        for r in range(grid_size)
        for c in range(grid_size)
        if any(manhattan((r, c), hub) <= max_range for hub in hubs)
    )
    return (covered / (grid_size * grid_size)) * 100.0


# ---------------------------------------------------------------------------
# Fitness function
# ---------------------------------------------------------------------------


def fitness_function(
    fleet: FleetDict,
    hubs: List[Pos],
    budget: int = 10_000,
    grid_size: int = 10,
) -> float:
    """
    Compute the fitness score for a fleet configuration.

    ``fitness = (0.75 × coverage%) − (0.25 × budget_used%)``

    Higher scores indicate a better balance of coverage and cost efficiency.

    Args:
        fleet:     ``{"light": n, "heavy": m}`` drone counts.
        hubs:      Hub positions for coverage calculation.
        budget:    Maximum available budget.
        grid_size: Grid side length.

    Returns:
        Scalar fitness score (higher is better).
    """
    total_cost = (
        fleet.get("light", 0) * LIGHT_DRONE.cost
        + fleet.get("heavy", 0) * HEAVY_DRONE.cost
    )
    coverage_pct = calculate_coverage(fleet, hubs, grid_size)
    budget_used_pct = (total_cost / budget * 100.0) if budget > 0 else 0.0
    return 0.75 * coverage_pct - 0.25 * budget_used_pct


# ---------------------------------------------------------------------------
# Brute-force fleet selector
# ---------------------------------------------------------------------------


def brute_force_fleet_selector(
    hubs: List[Pos],
    budget: int = 10_000,
    max_drones: int = 20,
    grid_size: int = 10,
) -> ResultDict:
    """
    Select the best fleet by exhaustively evaluating all valid combinations.

    Args:
        hubs:       Hub positions from the grid.
        budget:     Maximum budget.
        max_drones: Maximum total drone count.
        grid_size:  Grid side length.

    Returns:
        Result dictionary with keys ``fleet``, ``total_cost``, ``coverage``,
        ``fitness``, and ``method``.
    """
    best_fitness = -float("inf")
    best_result: Optional[ResultDict] = None

    max_light = budget // LIGHT_DRONE.cost + 1
    max_heavy = budget // HEAVY_DRONE.cost + 1

    for num_light in range(max_light):
        for num_heavy in range(max_heavy):
            total_cost = num_light * LIGHT_DRONE.cost + num_heavy * HEAVY_DRONE.cost
            if total_cost > budget:
                continue
            if num_light + num_heavy > max_drones:
                continue
            if num_light + num_heavy == 0:
                continue

            fleet: FleetDict = {"light": num_light, "heavy": num_heavy}
            score = fitness_function(fleet, hubs, budget, grid_size)

            if score > best_fitness:
                best_fitness = score
                best_result = {
                    "fleet": fleet,
                    "total_cost": total_cost,
                    "coverage": calculate_coverage(fleet, hubs, grid_size),
                    "fitness": score,
                    "method": "brute-force",
                }

    logger.info(
        "Brute-force fleet selector complete. Best fitness=%.4f", best_fitness
    )

    return best_result or {
        "fleet": {"light": 1, "heavy": 0},
        "total_cost": LIGHT_DRONE.cost,
        "coverage": calculate_coverage({"light": 1, "heavy": 0}, hubs, grid_size),
        "fitness": 0.0,
        "method": "brute-force",
    }


# ---------------------------------------------------------------------------
# Genetic Algorithm fleet selector
# ---------------------------------------------------------------------------


class FleetGA:
    """
    Genetic Algorithm optimizer for fleet selection.

    Chromosome representation: ``np.array([num_light, num_heavy], dtype=int)``

    The GA uses:
    - **Selection**: top-50% elitism (truncation selection).
    - **Crossover**: single-point gene swap (50% probability).
    - **Mutation**: ±2 perturbation on each gene (``mutation_rate`` probability
      per gene), followed by a bounded repair loop to satisfy constraints.
    """

    def __init__(
        self,
        hubs: List[Pos],
        budget: int = 10_000,
        population_size: int = 50,
        generations: int = 100,
        mutation_rate: float = 0.2,
        max_drones: int = 20,
        grid_size: int = 10,
        seed: Optional[int] = None,
    ) -> None:
        self.hubs = hubs
        self.budget = budget
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.max_drones = max_drones
        self.grid_size = grid_size
        self.fitness_history: List[float] = []
        self.best_individual: Optional[np.ndarray] = None
        self.best_fitness: float = -float("inf")

        if seed is not None:
            random.seed(seed)
            np.random.seed(seed)

    def _is_valid(self, light: int, heavy: int) -> bool:
        """Return True when the (light, heavy) counts satisfy all constraints."""
        total_cost = light * LIGHT_DRONE.cost + heavy * HEAVY_DRONE.cost
        return (
            total_cost <= self.budget
            and 1 <= light + heavy <= self.max_drones
        )

    def create_individual(self) -> np.ndarray:
        """Create a random valid chromosome ``[num_light, num_heavy]``."""
        for _ in range(1_000):  # guard against infinite loops
            light = random.randint(0, 20)
            heavy = random.randint(0, 20)
            if self._is_valid(light, heavy):
                return np.array([light, heavy], dtype=int)
        # Fallback: minimal valid individual
        return np.array([1, 0], dtype=int)

    def evaluate_fitness(self, individual: np.ndarray) -> float:
        """Score an individual chromosome."""
        fleet: FleetDict = {
            "light": int(individual[0]),
            "heavy": int(individual[1]),
        }
        return fitness_function(fleet, self.hubs, self.budget, self.grid_size)

    def selection(
        self,
        population: List[np.ndarray],
        fitness_scores: List[float],
    ) -> List[np.ndarray]:
        """Truncation selection: keep the top 50% as parents."""
        sorted_indices = np.argsort(fitness_scores)[::-1]
        num_parents = max(2, len(population) // 2)
        return [population[i] for i in sorted_indices[:num_parents]]

    def crossover(
        self,
        parent1: np.ndarray,
        parent2: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Single-point crossover on 2-element chromosomes."""
        if random.random() < 0.5:
            return (
                np.array([parent1[0], parent2[1]], dtype=int),
                np.array([parent2[0], parent1[1]], dtype=int),
            )
        return parent1.copy(), parent2.copy()

    def mutate(self, individual: np.ndarray) -> np.ndarray:
        """Apply ±2 perturbation mutations and repair constraint violations."""
        mutated = individual.copy()

        if random.random() < self.mutation_rate:
            mutated[0] = max(0, mutated[0] + random.randint(-2, 2))
        if random.random() < self.mutation_rate:
            mutated[1] = max(0, mutated[1] + random.randint(-2, 2))

        # Bounded repair loop (max 50 iterations)
        for _ in range(50):
            light, heavy = int(mutated[0]), int(mutated[1])
            total_cost = light * LIGHT_DRONE.cost + heavy * HEAVY_DRONE.cost
            total_count = light + heavy

            if total_count == 0:
                mutated[0] = 1
                continue
            if total_cost <= self.budget and total_count <= self.max_drones:
                break
            if total_cost > self.budget and heavy > 0:
                mutated[1] -= 1
            elif total_cost > self.budget and light > 0:
                mutated[0] -= 1
            elif total_count > self.max_drones:
                if light >= heavy and light > 0:
                    mutated[0] -= 1
                elif heavy > 0:
                    mutated[1] -= 1
        else:
            # Repair failed — fall back to a fresh valid individual
            return self.create_individual()

        if not self._is_valid(int(mutated[0]), int(mutated[1])):
            return self.create_individual()

        return mutated

    def evolve(self) -> ResultDict:
        """
        Run the Genetic Algorithm and return the best fleet found.

        Returns:
            Result dictionary with keys ``fleet``, ``total_cost``,
            ``coverage``, ``fitness``, ``method``, and ``fitness_history``.
        """
        population = [self.create_individual() for _ in range(self.population_size)]

        for _generation in range(self.generations):
            fitness_scores = [self.evaluate_fitness(ind) for ind in population]

            best_idx = int(np.argmax(fitness_scores))
            gen_best = float(fitness_scores[best_idx])
            self.fitness_history.append(gen_best)

            if gen_best > self.best_fitness:
                self.best_fitness = gen_best
                self.best_individual = population[best_idx].copy()

            parents = self.selection(population, fitness_scores)
            new_population: List[np.ndarray] = list(parents)  # elitism

            while len(new_population) < self.population_size:
                p1 = random.choice(parents)
                p2 = random.choice(parents)
                c1, c2 = self.crossover(p1, p2)
                new_population.extend([self.mutate(c1), self.mutate(c2)])

            population = new_population[: self.population_size]

        assert self.best_individual is not None
        best_fleet: FleetDict = {
            "light": int(self.best_individual[0]),
            "heavy": int(self.best_individual[1]),
        }
        total_cost = (
            best_fleet["light"] * LIGHT_DRONE.cost
            + best_fleet["heavy"] * HEAVY_DRONE.cost
        )

        logger.info(
            "GA complete after %d generations. Best fitness=%.4f fleet=%s",
            self.generations, self.best_fitness, best_fleet,
        )

        return {
            "fleet": best_fleet,
            "total_cost": total_cost,
            "coverage": calculate_coverage(best_fleet, self.hubs, self.grid_size),
            "fitness": self.best_fitness,
            "method": "genetic-algorithm",
            "fitness_history": self.fitness_history,
        }


def genetic_algorithm_fleet_selector(
    hubs: List[Pos],
    budget: int = 10_000,
    population_size: int = 50,
    generations: int = 100,
    mutation_rate: float = 0.2,
    max_drones: int = 20,
    grid_size: int = 10,
    seed: Optional[int] = None,
) -> ResultDict:
    """
    Convenience wrapper around :class:`FleetGA`.

    Args:
        hubs:            Hub positions from the grid.
        budget:          Maximum budget.
        population_size: GA population size.
        generations:     Number of GA generations.
        mutation_rate:   Per-gene mutation probability.
        max_drones:      Maximum total drones.
        grid_size:       Grid side length.
        seed:            Optional RNG seed for reproducibility.

    Returns:
        Best fleet result dictionary.
    """
    ga = FleetGA(
        hubs=hubs,
        budget=budget,
        population_size=population_size,
        generations=generations,
        mutation_rate=mutation_rate,
        max_drones=max_drones,
        grid_size=grid_size,
        seed=seed,
    )
    return ga.evolve()


# ---------------------------------------------------------------------------
# Combined selector
# ---------------------------------------------------------------------------


def select_best_fleet(
    hubs: List[Pos],
    budget: int = 10_000,
    use_both_methods: bool = True,
    seed: Optional[int] = None,
) -> ResultDict:
    """
    Select the best fleet using one or both optimization methods.

    When *use_both_methods* is ``True``, both brute-force and GA run and the
    higher-scoring result is returned alongside a comparison summary.

    Args:
        hubs:             Hub positions.
        budget:           Maximum budget.
        use_both_methods: Compare both methods when ``True``; GA-only otherwise.
        seed:             Optional RNG seed for the GA.

    Returns:
        Result dictionary including a ``"comparison"`` key when both methods
        were used.
    """
    if use_both_methods:
        bf_result = brute_force_fleet_selector(hubs, budget)
        ga_result = genetic_algorithm_fleet_selector(hubs, budget, seed=seed)

        winner = ga_result if ga_result["fitness"] >= bf_result["fitness"] else bf_result
        winner["comparison"] = {
            "brute_force_fitness": bf_result["fitness"],
            "genetic_algorithm_fitness": ga_result["fitness"],
            "winner": winner["method"],
        }
        logger.info(
            "Fleet selection winner: %s (fitness=%.4f)",
            winner["method"], winner["fitness"],
        )
        return winner

    return genetic_algorithm_fleet_selector(hubs, budget, seed=seed)


# ---------------------------------------------------------------------------
# Demand integration
# ---------------------------------------------------------------------------


def integrate_demand_estimates(
    fleet_result: ResultDict,
    demand_forecast: Optional[Dict] = None,
) -> ResultDict:
    """
    Annotate *fleet_result* with a demand-based recommendation note.

    Args:
        fleet_result:    Result from a fleet selector.
        demand_forecast: Dictionary with a ``"predicted_demand"`` key
                         (normalized 0–1 float from the ML pipeline).

    Returns:
        The same *fleet_result* dict with added ``demand_integrated``,
        ``predicted_demand``, and ``demand_note`` keys.
    """
    if not demand_forecast or "predicted_demand" not in demand_forecast:
        fleet_result["demand_integrated"] = False
        fleet_result["demand_note"] = "No demand forecast available."
        return fleet_result

    predicted: float = float(demand_forecast["predicted_demand"])
    fleet_result["demand_integrated"] = True
    fleet_result["predicted_demand"] = predicted

    if predicted > 0.7:
        note = "⚠️  High demand — consider scaling up the fleet."
    elif predicted > 0.4:
        note = "ℹ️  Moderate demand — current fleet is likely sufficient."
    else:
        note = "✅  Low demand — fleet has ample capacity buffer."

    fleet_result["demand_note"] = note
    logger.info("Demand integration: normalized_demand=%.2f → %s", predicted, note)
    return fleet_result


# ---------------------------------------------------------------------------
# Pretty-print helper (CLI)
# ---------------------------------------------------------------------------


def print_fleet_result(result: ResultDict, label: str = "Fleet Selection") -> None:
    """Pretty-print a fleet result to stdout (for CLI / notebook use)."""
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  {label.upper()}")
    print(sep)
    print(f"  Method  : {result.get('method', 'unknown').upper()}")
    fleet = result.get("fleet", {})
    light_cost = fleet.get("light", 0) * LIGHT_DRONE.cost
    heavy_cost = fleet.get("heavy", 0) * HEAVY_DRONE.cost
    print(f"  Light   : {fleet.get('light', 0)} × ${LIGHT_DRONE.cost:,} = ${light_cost:,}")
    print(f"  Heavy   : {fleet.get('heavy', 0)} × ${HEAVY_DRONE.cost:,} = ${heavy_cost:,}")
    print(f"  Total   : ${result.get('total_cost', 0):,}")
    print(f"  Coverage: {result.get('coverage', 0.0):.1f}%")
    print(f"  Fitness : {result.get('fitness', 0.0):.4f}")
    if "comparison" in result:
        comp = result["comparison"]
        print("\n  Comparison:")
        print(f"    Brute-force fitness : {comp['brute_force_fitness']:.4f}")
        print(f"    GA fitness          : {comp['genetic_algorithm_fitness']:.4f}")
        print(f"    Winner              : {comp['winner'].upper()}")
    print(sep)
