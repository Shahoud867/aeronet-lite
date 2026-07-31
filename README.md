# AeroNet AI

*Intelligent drone delivery, grid-scale simulation.*

Autonomous drone delivery simulation on a 10×10 city grid — CSP layout
validation, A* routing, Genetic Algorithm fleet optimization, real-time
disruption rerouting, and ML-powered demand forecasting / anomaly detection.
Built with Python and Streamlit.

[![CI](https://github.com/Shahoud867/aeronet-lite/actions/workflows/ci.yml/badge.svg)](https://github.com/Shahoud867/aeronet-lite/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)

## Screenshots

| Zone Map | Live Simulation | Demand Heatmap |
| --- | --- | --- |
| ![Zone map](screenshots/dashbord_zone_map.jpg) | ![Simulation](screenshots/dashboard_simulation.jpg) | ![Demand heatmap](screenshots/dashboard_demand_map.jpg) |

## Overview

AeroNet models a city as a 10×10 grid of zoned cells (residential,
industrial, commercial, hospital, school). It runs an end-to-end delivery
simulation that:

1. Validates the city layout against operational safety constraints (CSP).
2. Selects a drone fleet under a budget (brute-force search vs. Genetic
   Algorithm, best of both kept).
3. Plans hub → pickup → drop-off → hub routes with A* search.
4. Reacts to real-time disruptions (no-fly zones) by rerouting affected
   drones mid-flight.
5. Forecasts delivery demand and detects flight anomalies with scikit-learn
   models.

| Module | What it does | AI technique |
| --- | --- | --- |
| [`src/core`](src/core) | Grid model + CSP layout validator | Constraint Satisfaction Problem |
| [`src/fleet`](src/fleet) | Selects light/heavy drone counts under budget | Brute-force search + Genetic Algorithm |
| [`src/planning`](src/planning) | Plans and reroutes delivery paths | A* search |
| [`src/ml`](src/ml) | Forecasts demand, classifies flight anomalies | Regression + Classification |
| [`src/simulation`](src/simulation) | Orchestrates the tick-by-tick simulation | — |
| [`src/visualization`](src/visualization) | Renders zone maps, heatmaps, route overlays | — |

## Quick Start

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Or with Docker:

```bash
docker build -t aeronet-lite .
docker run --rm -p 8501:8501 aeronet-lite
```

Then open http://localhost:8501.

## Development

```bash
pip install -r requirements-dev.txt
make check      # ruff + mypy + pytest
```

See the [Makefile](Makefile) for the full list of shortcuts (`run`, `test`,
`lint`, `typecheck`, `format`, `docker-build`, `docker-run`).

## Project Structure

```
aeronet-lite/
├── src/
│   ├── core/           # Grid model, Cell dataclass, CSP layout validator, config
│   ├── planning/       # A* path planner, disruption/reroute handling
│   ├── fleet/          # Brute-force + Genetic Algorithm fleet selector
│   ├── ml/             # Demand forecasting + anomaly detection pipeline
│   ├── simulation/     # End-to-end simulation orchestrator
│   └── visualization/  # Matplotlib figure builders
├── tests/
│   ├── unit/           # Per-module unit tests
│   └── integration/    # Full pipeline integration test
├── notebooks/          # ML experiment notebooks (demand forecasting, anomaly classifier)
├── data/raw/           # Population density + bike-sharing demand datasets
├── report/             # Final project report (PDF)
├── docs/architecture.md
├── streamlit_app.py    # Dashboard entry point
└── config.json         # Grid dimensions, CSP thresholds, routing params, budget
```

## Configuration

Simulation parameters (grid size, CSP thresholds, routing costs, drone
budget) live in [`config.json`](config.json) and are loaded once via
[`src.core.config`](src/core/config.py). Runtime/deployment settings (log
level, Streamlit server host/port) are read from environment variables —
see [`.env.example`](.env.example).

## Data Sources

| Purpose | Source |
| --- | --- |
| Population density | [Kaggle: US City Population Densities](https://www.kaggle.com/datasets/mmcgurr/us-city-population-densities) |
| Demand forecasting | [Kaggle: Bike Sharing Demand](https://www.kaggle.com/c/bike-sharing-demand) |

Anomaly labels are synthetically generated from threshold rules over
battery drop / speed / route deviation (see
[`src/ml/ml_pipeline.py`](src/ml/ml_pipeline.py)) so the decision boundary
stays transparent without requiring real UAV telemetry.

## Documentation

- [docs/architecture.md](docs/architecture.md) — module responsibilities and data flow
- [CONTRIBUTING.md](CONTRIBUTING.md) — how to propose changes
- [CHANGELOG.md](CHANGELOG.md) — release history
- [ROADMAP.md](ROADMAP.md) — planned work

## License

[MIT](LICENSE)
