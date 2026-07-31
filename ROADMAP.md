# Roadmap

## Near-term

- [ ] Replace the synthetic anomaly-detection labels with a real UAV fault
  dataset (e.g. the CMU ALFA dataset) when available.
- [ ] Add a `main.py` CLI entry point for running a simulation without
  Streamlit (useful for CI smoke tests and scripted batch runs).
- [ ] Expand test coverage to the visualization module (figure generation
  smoke tests).

## Later

- [ ] Multi-hub load balancing in fleet assignment (currently
  nearest-hub-only).
- [ ] Configurable grid size beyond the fixed 10×10 default.
- [ ] Persist simulation runs (event log, summary) to disk for
  run-over-run comparison.

## Explicitly out of scope

- Real-world drone hardware integration or live telemetry ingestion.
- Multi-city / geographic-coordinate simulation (the grid is an abstract
  10×10 model, not a real map).
