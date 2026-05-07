# Project Work Division Plan
## AeroNet Lite — Autonomous Drone Delivery Simulation

## Team Members

| # | Name | Role Focus |
|---|------|------------|
| Member 1 | Shahoud | CSP Layout Validation + Integration Lead |
| Member 2 | Saif | Fleet Selection + Genetic Algorithm |
| Member 3 | Noor | A* Path Planning + Disruption Handling |
| Member 4 | M. Kumail | ML Pipeline (Regression + Classification) |
| Member 5 | Abdullah | UI/Visualization + Simulation Loop + Documentation |

## Deadline
**Sunday, 11:59 PM**

---

## Part 1: Core Requirements Division

### Module 1 — Grid & Layout Validation (CSP)

| Requirement | Assigned To | Estimated Effort | Notes |
|---|---|---|---|
| Define 10x10 shared grid model with all fields (row, col, zone, density, is_hub, is_charging, is_medical_pickup, no_fly, demand) | Shahoud | 2 hrs | Central data model — must be done first so all members can build on it |
| Implement `get_neighbors(row, col)` utility function | Shahoud | 0.5 hrs | Used across multiple modules |
| Implement `manhattan(a, b)` distance function | Shahoud | 0.5 hrs | Reusable utility |
| Implement Rule R1: Industrial cells not adjacent to Schools/Hospitals | Shahoud | 1 hr | Check 4 neighbors per industrial cell |
| Implement Rule R2: Every Residential cell within 3 Manhattan cells of a Hub | Shahoud | 1 hr | Loop over all residential cells |
| Implement Rule R3: Every Drone Hub has a Charging Pad within 2 cells | Shahoud | 1 hr | Loop over all hub cells |
| Implement Rule R4: At least one Hospital has Medical Pickup within 1 cell | Shahoud | 1 hr | Check hospital–pickup proximity |
| Collect all violations in a list (no early exit) | Shahoud | 0.5 hrs | Professional error accumulation |
| Print formatted validation report (passed/failed rules + cell coordinates + fix suggestions) | Shahoud | 1 hr | Output must match spec example format |
| Load Kaggle US City Population Densities dataset and map values into Low / Medium / High density levels for grid cells | Shahoud | 1 hr | Feeds the `density` field in the shared grid model — use for demand estimation and visualization only, not complex geographic mapping |

**Shahoud Subtotal (Core):** ~9.5 hrs

---

### Module 2 — Fleet Selection

| Requirement | Assigned To | Estimated Effort | Notes |
|---|---|---|---|
| Define Light Drone (cost 1000, payload 2 kg, range 12) and Heavy Drone (cost 1800, payload 5 kg, range 20) | Saif | 0.5 hrs | Simple data structures |
| Read hub locations from shared grid model to determine coverage zones for fleet scoring | Saif | 0.5 hrs | Fleet Selector reads hub locations per the shared model component table |
| Implement fitness function: `score = (0.75 × coverage%) − (0.25 × budget_used%)` | Saif | 1 hr | Core scoring logic |
| Implement brute-force fleet selector (try all combos, return best score) | Saif | 2 hrs | Baseline mandatory option |
| Implement Genetic Algorithm fleet selector (chromosome = [light, heavy], mutation, crossover, selection) | Saif | 3 hrs | Stronger AI coverage; run alongside brute force |
| Output selected fleet (drone count, total cost, coverage score) | Saif | 0.5 hrs | Print clearly formatted result |
| Integrate demand estimates from ML module into fleet selection | Saif | 1 hr | Coordinate with M. Kumail |

**Saif Subtotal (Core):** ~8.5 hrs

---

### Module 3 — A* Path Planning + Module 4 — Disruption Handling

| Requirement | Assigned To | Estimated Effort | Notes |
|---|---|---|---|
| Implement `astar(start, goal, grid)` using priority queue | Noor | 2.5 hrs | Return path, cost, failure message |
| Set path cost: 1.0 normal, 0.8 for commercial corridor | Noor | 0.5 hrs | Matches operational model |
| Block cells where `no_fly = True` | Noor | 0.5 hrs | Safety rule enforcement |
| Use Manhattan distance as heuristic | Noor | 0.3 hrs | Admissible for 4-direction grid |
| Store parent pointers for path reconstruction | Noor | 0.5 hrs | Required for full route output |
| Implement full delivery route: hub → pickup → drop-off → hub (3 A* segments) | Noor | 1.5 hrs | Chain 3 calls per delivery |
| Generate 5–10 deliveries and assign drones | Noor | 1 hr | Nearest-drone assignment logic |
| Implement no-fly cell activation mid-simulation (`grid[row][col].no_fly = True`) | Noor | 0.5 hrs | Runtime event trigger |
| Detect when active route crosses a newly activated no-fly cell | Noor | 1 hr | Route re-validation check |
| Rerun A* from drone's current position when reroute needed | Noor | 1 hr | Real-time replanning |
| Mark delivery as delayed or failed if no safe route exists | Noor | 0.5 hrs | Edge case handling |
| Log all disruption events to event log | Noor | 0.5 hrs | Coordinate with Abdullah |

**Noor Subtotal (Core):** ~10.3 hrs

---

### Module 5 — ML Pipeline (Demand Forecasting + Anomaly Detection)

| Requirement | Assigned To | Estimated Effort | Notes |
|---|---|---|---|
| Load Bike Sharing Demand or Amazon Delivery dataset | M. Kumail | 0.5 hrs | Kaggle download |
| Select and engineer features (hour, day, temperature, weather, zone demand) | M. Kumail | 1 hr | Simple feature selection |
| Split data into train/test sets | M. Kumail | 0.3 hrs | Standard split |
| Train Linear Regression or Random Forest Regressor | M. Kumail | 1 hr | Both encouraged |
| Report MAE or RMSE | M. Kumail | 0.5 hrs | Evaluation metric |
| Feed predicted demand values into fleet selection and delivery generation | M. Kumail | 1 hr | Integration with Saif and Noor |
| Create or synthesize anomaly dataset (normal, battery anomaly, route anomaly, sensor spike) with clear logic | M. Kumail | 1.5 hrs | Synthetic is acceptable if explained |
| Document the synthetic anomaly generation logic clearly in code comments and report — explain what rule triggers each class | M. Kumail | 0.5 hrs | Explicitly required by README: "acceptable if the logic is clearly explained" |
| Train Decision Tree or Random Forest classifier on anomaly labels | M. Kumail | 1 hr | Core classifier requirement |
| Report accuracy and confusion matrix | M. Kumail | 0.5 hrs | Print clearly |
| (Optional) Compare with KNN or Naive Bayes | M. Kumail | 1 hr | Strengthens evaluation |
| Trigger anomaly alert in simulation loop (Step 18) | M. Kumail | 0.5 hrs | Coordinate with Abdullah |

**M. Kumail Subtotal (Core):** ~9.3 hrs

---

### Simulation Loop, Interface & Documentation

| Requirement | Assigned To | Estimated Effort | Notes |
|---|---|---|---|
| Build 20-step simulation loop integrating all 5 modules | Abdullah | 3 hrs | Orchestration — must coordinate with all members |
| Steps 1–3: Initialize grid, validate layout, select fleet | Abdullah | 0.5 hrs | Call Shahoud's and Saif's modules |
| Steps 4–6: Generate deliveries and compute routes | Abdullah | 0.5 hrs | Call Noor's module |
| Steps 7–10: Move drones along planned paths | Abdullah | 1 hr | Drone state management |
| Step 11: Activate no-fly cell | Abdullah | 0.3 hrs | Event injection |
| Steps 12–14: Reroute affected drones | Abdullah | 0.3 hrs | Trigger Noor's reroute function |
| Steps 15–17: Run demand forecast, optionally add delivery | Abdullah | 0.3 hrs | Call M. Kumail's forecast |
| Step 18: Inject or detect anomaly | Abdullah | 0.3 hrs | Call M. Kumail's classifier |
| Step 19: Reroute or return to hub if anomaly detected | Abdullah | 0.3 hrs | Conditional logic |
| Step 20: Print final summary (completed / delayed / failed) | Abdullah | 0.5 hrs | Clean summary output |
| Print step-by-step event log matching spec examples | Abdullah | 1 hr | Match exact format in document |
| Build zone map visualization (colored 10x10 grid by zone type) | Abdullah | 1.5 hrs | matplotlib |
| Build route map visualization (paths + no-fly cells overlay) | Abdullah | 1.5 hrs | matplotlib |
| Build demand heatmap | Abdullah | 1 hr | matplotlib heatmap |
| Build anomaly view (drone events + anomaly labels as table or log) | Abdullah | 1 hr | Table or printed log |
| Write project README.md | Abdullah | 1 hr | Already drafted; finalize with run instructions |
| Organize final folder structure (aeronet_lite/ with data/, src/, notebooks/, report/) | Abdullah | 0.5 hrs | Match spec exactly |
| Create `notebooks/demand_forecasting.ipynb` and `notebooks/anomaly_classifier.ipynb` | Abdullah | 0.5 hrs | Required by folder structure in README Section 11; coordinate with M. Kumail to port ML work into notebooks |
| Write short final report documenting all assumptions made (datasets, synthetic data logic, grid design choices) | Abdullah | 1.5 hrs | Mandatory per Section 13 checklist AND Section 8 practical approach — must clearly state all assumptions |

**Abdullah Subtotal (Core):** ~16 hrs

---

## Part 2: Additional Work (Production-Grade Enhancements)

| Enhancement | Assigned To | Estimated Effort | Impact |
|---|---|---|---|
| **Interactive Streamlit Dashboard** — Replace static matplotlib plots with a live Streamlit app that updates each simulation step with a play/pause control | Abdullah | 3 hrs | Dramatically improves demo quality; evaluators can interact with it live |
| **CSP Constraint Suggestion Engine** — When a rule fails, automatically suggest the nearest valid cell fix (e.g., "Add hub at (6,5)") using a greedy search | Shahoud | 2 hrs | Elevates CSP module from a validator to an intelligent advisor |
| **GA Convergence Plot** — Plot fitness score across generations in the GA fleet selector to visually demonstrate the optimization process | Saif | 1.5 hrs | Makes the AI visible; strong for viva defense |
| **Multi-Model Regression Comparison** — Train and compare Linear Regression, Random Forest, and Gradient Boosting; display side-by-side MAE/RMSE results | M. Kumail | 2 hrs | Shows deeper ML understanding beyond baseline |
| **Confusion Matrix Heatmap** — Visualize classifier confusion matrix as a styled seaborn heatmap instead of raw text | M. Kumail | 0.5 hrs | Professional ML reporting; visually impressive |
| **Drone Animation** — Animate drone movement across the grid frame-by-frame using matplotlib's `FuncAnimation` or Streamlit st.empty() loop | Abdullah | 2 hrs | Most visually impressive deliverable in the demo |
| **A* Path Comparison Mode** — Run A* with and without no-fly zones and show cost difference; visualize both paths on the same grid | Noor | 1.5 hrs | Clearly demonstrates the impact of disruption handling |
| **Simulation Config File (JSON/YAML)** — Allow grid layout, drone budget, and delivery count to be set via a config file instead of hardcoded values | Shahoud | 1 hr | Makes the project production-grade and reusable |
| **Unit Tests for Core Modules** — Write basic `pytest` tests for CSP rules, A* correctness, and fleet scoring | Saif | 1.5 hrs | Demonstrates software engineering maturity |
| **Final Report (PDF-ready)** — Upgrade the core report into a polished 2–3 page PDF with figures, covering problem statement, module design, AI technique justification, results, and limitations | Abdullah | 1 hr | Polish upgrade of the mandatory core report already assigned in Part 1 |

---

## Per-Member Summary

### Member 1 — Shahoud
- **Core Tasks:** Grid model definition, all 4 CSP validation rules (R1–R4), utility functions (`get_neighbors`, `manhattan`), validation report output, population density mapping into grid cells
- **Additional Tasks:** CSP Suggestion Engine, Simulation Config File (JSON/YAML)
- **Total Estimated Hours:** ~13.5 hrs

---

### Member 2 — Saif
- **Core Tasks:** Drone type definitions, hub location reading from shared model, fitness function, brute-force fleet selector, Genetic Algorithm fleet selector, integration with ML demand output
- **Additional Tasks:** GA Convergence Plot, Unit Tests for Core Modules
- **Total Estimated Hours:** ~11.5 hrs

---

### Member 3 — Noor
- **Core Tasks:** A* path planner, full delivery routing (hub → pickup → drop-off → hub), drone assignment, no-fly disruption detection, real-time rerouting, delay/fail marking, event logging
- **Additional Tasks:** A* Path Comparison Mode (with/without no-fly zones)
- **Total Estimated Hours:** ~11.8 hrs

---

### Member 4 — M. Kumail
- **Core Tasks:** Dataset loading and feature engineering, regression model (Linear + Random Forest), MAE/RMSE evaluation, anomaly dataset creation with clearly documented logic per class, classifier training, accuracy and confusion matrix, demand integration with fleet module, anomaly trigger in simulation
- **Additional Tasks:** Multi-Model Regression Comparison, Confusion Matrix Heatmap
- **Total Estimated Hours:** ~12.3 hrs

---

### Member 5 — Abdullah
- **Core Tasks:** 20-step simulation orchestration loop (all steps), all 5 visualizations (zone map, route map, heatmap, anomaly view, event log), Jupyter notebooks setup, short final report with all assumptions documented, README, final folder structure
- **Additional Tasks:** Streamlit Interactive Dashboard, Drone Animation, Final Report PDF polish
- **Total Estimated Hours:** ~17 hrs *(heaviest integration role by design — orchestration, UI, and documentation require coordination with all 4 members)*

---

## Final Notes & Recommendations

### Integration Order (Critical Path)
Follow this build sequence to avoid blockers:

```
Day 1 (ASAP):
  Shahoud  → Finalize shared grid model (grid.py) — everyone depends on this
  
Day 1–2:
  All members → Build their modules independently using the shared grid model
  
Day 2 (Evening):
  M. Kumail → Share demand forecast output with Saif
  Noor      → Share route/delivery functions with Abdullah
  Saif      → Share fleet selector output with Abdullah
  Shahoud   → Share CSP validator with Abdullah
  
Day 3:
  Abdullah  → Integrate all modules into main.py and simulation loop
  All       → Run full 20-step simulation together and fix bugs
  
Final Day (Sunday):
  All       → Polish, add enhancements, rehearse viva demo
```

### Coordination Tips
- **Use a shared `grid.py` file from Day 1** — all modules import from it. Shahoud must commit this first.
- **Use a shared `event_log.py` list** — each module appends events; Abdullah prints them in the simulation loop.
- **Keep function signatures clean** — agree on inputs/outputs for each module before coding (e.g., `astar(start, goal, grid) → path, cost`).
- **Test each module independently** before integration — use a sample hardcoded grid.
- **Abdullah should begin the simulation loop skeleton on Day 1** with placeholder calls so integration is smooth.

### Viva Defense Tips
- Every member must be able to explain their own algorithm from first principles.
- Shahoud: be ready to explain what CSP is and why it fits layout validation.
- Saif: be ready to explain how GA encodes a solution and what the fitness function penalizes.
- Noor: be ready to trace A* step-by-step on the grid and explain why Manhattan is admissible.
- M. Kumail: be ready to explain overfitting, MAE vs RMSE, and why you chose your classifier.
- Abdullah: be ready to walk through the simulation loop and explain what each step does.

### Quality Checklist (Sunday Before Submission)
- [ ] 20-step simulation runs end-to-end without crashes
- [ ] All 4 CSP rules produce output (pass or fail with coordinates)
- [ ] Fleet selection prints result under budget with score
- [ ] Fleet selector reads hub locations from shared grid model
- [ ] At least one A* reroute event is triggered and logged
- [ ] Regression model prints MAE or RMSE
- [ ] Classifier prints accuracy and confusion matrix
- [ ] Synthetic anomaly logic is clearly documented per class in code and report
- [ ] Population density values are mapped into grid cells (Low/Medium/High)
- [ ] Jupyter notebooks exist for demand forecasting and anomaly classification
- [ ] Final report explicitly states all assumptions made
- [ ] Grid visualization renders correctly
- [ ] Folder structure matches spec exactly
- [ ] README is complete and accurate
- [ ] All team members have reviewed their own section of the code

> **"Ship it clean, demo it confidently, and explain it simply. That's what wins evaluators."**
