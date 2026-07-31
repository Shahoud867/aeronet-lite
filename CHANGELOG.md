# Changelog

All notable changes to this project are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- `pyproject.toml`, pinned `requirements.txt`, and `requirements-dev.txt`.
- `tests/` pytest suite (unit + integration) replacing the ad-hoc top-level
  `test_integration.py` script.
- GitHub Actions CI (`ruff`, `mypy`, `pytest` on Python 3.11/3.12).
- `Dockerfile`, `.dockerignore`, `Makefile`, `.env.example`.
- Comprehensive `.gitignore`, `LICENSE` (MIT), `CONTRIBUTING.md`,
  `CODE_OF_CONDUCT.md`, `docs/architecture.md`.
- Portfolio-style `README.md` (previously the assignment spec).

### Changed
- Restructured `src/` into `core`, `planning`, `fleet`, `ml`, `simulation`,
  and `visualization` sub-packages.

### Fixed
- `anomaly_label` could be referenced before assignment in the simulation
  loop when no drone survived to the anomaly-detection tick; it is now
  initialized to `"Normal"` before the tick loop runs.
- Removed the module-level mutable `event_log` global from the A* planner;
  each simulation run now returns its own `event_log` list.
- Grid and delivery generation are deterministic when a `seed` is supplied.

### Removed
- `WorkDivisionPlan.md` (internal team scaffolding, not relevant externally).

## [2.0.0] — Original submission

- Shared 10×10 grid model with zone types, hubs, charging pads, and no-fly
  flags.
- CSP layout validator (industrial-adjacency, residential-hub coverage,
  hub-charging distance, hospital medical-pickup access).
- Brute-force and Genetic Algorithm fleet selection under a budget.
- A* path planning with Manhattan heuristic and commercial-corridor cost
  discount.
- Real-time disruption handling: no-fly zone activation and drone
  rerouting.
- ML pipeline: Random Forest demand regressor (Bike Sharing Demand
  dataset) and Random Forest anomaly classifier, with KNN / Naive Bayes /
  Linear Regression comparison baselines.
- Streamlit dashboard with zone map, demand heatmap, route map, live
  animated simulation, and event/step logs.
