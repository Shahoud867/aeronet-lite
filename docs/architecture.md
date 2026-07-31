# Architecture

## Data flow

```
config.json ──► src/core/config.py ──► (every other module)

src/core/grid_model.py ──► Cell grid
        │
        ▼
src/core/layout_validator.py ──► CSP pass/fail + violations
        │
        ▼
src/fleet/fleet_selector.py ──► fleet {light, heavy} + fitness
        │
        ▼
src/planning/astar_planner.py ──► delivery routes (hub→pickup→dropoff→hub)
        │
        ▼
src/simulation/delivery_simulator.py ──► tick loop: move drones,
        │                                  activate disruption, reroute,
        │                                  run ML anomaly/demand inference
        ▼
src/visualization/visualization.py ──► matplotlib figures
        │
        ▼
streamlit_app.py ──► dashboard
```

`src/ml/ml_pipeline.py` is consumed by the simulator at two points: demand
forecasting (feeds back into fleet selection via
`integrate_demand_estimates`) and anomaly detection (marks in-flight
deliveries as delayed).

## Module responsibilities

### `src/core`

- `grid_model.py` — the `Cell` dataclass and `create_sample_grid(seed=...)`.
  This is the single shared data model every other module reads from.
  Hub/charging/hospital/medical-pickup positions are fixed constants
  (`HUB_POSITIONS`, etc.); only cell density/zone assignment uses the RNG,
  seeded for reproducibility.
- `layout_validator.py` — four independent CSP rule checkers (R1–R4, see
  docstrings) plus `get_suggestion()` for a human-readable fix per
  violation. `run_validation()` runs all four and returns
  `(is_valid, errors)`.
- `config.py` — loads `config.json` once per process (`get_config()`),
  falling back to built-in defaults if the file is missing or malformed.

### `src/planning`

- `astar_planner.py` — A* search with a Manhattan heuristic (admissible for
  4-directional grid movement). `get_delivery_route()` chains three A*
  calls into a hub→pickup→dropoff→hub mission. `reroute_drone()` replans
  from a drone's current position when `check_path_collision()` detects a
  newly-activated no-fly cell on its remaining path. No module-level
  mutable state — all logging goes through the standard `logging` module.

### `src/fleet`

- `fleet_selector.py` — two independent optimizers over the same fitness
  function (`0.75 × coverage − 0.25 × budget_used`, tunable via
  `config.json`):
  - `brute_force_fleet_selector()` — exhaustive search over all
    `(light, heavy)` counts within budget.
  - `genetic_algorithm_fleet_selector()` — `FleetGA` class; chromosome is
    `[light_count, heavy_count]`.
  `select_best_fleet()` runs both and keeps the higher-fitness result,
  attaching a `comparison` dict.

### `src/ml`

- `ml_pipeline.py` — `AeroNetML` class with two lazily-trained models
  (`ensure_trained()` — no training happens at import time):
  - **Anomaly classifier**: Random Forest on synthetic
    `[battery_drop, speed, route_deviation]` telemetry, thresholded into
    4 labels. KNN and Naive Bayes are trained as comparison baselines.
  - **Demand forecaster**: Random Forest Regressor on the Bike Sharing
    Demand dataset (`data/raw/train.csv`) when present, else a
    peak-hour heuristic fallback. Linear Regression is trained as a
    comparison baseline.
  `get_pipeline()` returns a process-wide singleton so models train once.

### `src/simulation`

- `delivery_simulator.py` — `run_simulation()` orchestrates one full run:
  build grid → validate → select fleet → generate/assign/route
  deliveries → tick loop (move drones, trigger disruption at a fixed tick,
  run anomaly detection at a fixed tick) → demand forecast → optional
  extra delivery on high demand → summary. Returns one dict consumed
  directly by the Streamlit dashboard and the integration test.

### `src/visualization`

- `visualization.py` — pure functions that build and return
  `matplotlib.figure.Figure` objects (zone map, demand heatmap, route
  map). Callers are responsible for calling `plt.close(fig)`.

## Design invariants worth preserving

- **No import-time side effects.** Importing any `src.*` module must not
  train a model, print anything, or touch the filesystem beyond reading
  `config.json`/CSVs lazily inside function calls.
- **Determinism via explicit seeds.** Grid generation, delivery
  generation, and the GA fleet selector all accept `seed` — tests rely on
  this for reproducibility.
- **No shared mutable module state.** Event logs are built and returned
  per-call, not accumulated in a module-level list.
