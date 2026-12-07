# Truck Parking Simulator

CS3346A, Group 38. A Python/Pygame application for manually driving a rigid truck or asking a search planner to find and execute a parking route. The native window and optional local browser view run the same simulation.

This repository contains a deterministic, model-based planner and a local attempt-recording pipeline. It does **not** currently contain a machine-learning model, training loop, learned policy, dataset builder, or automated benchmark runner. “Training” in this guide describes how a future data/training pipeline could be added; it is not a current feature.

## Get started

Requires Python 3.11 or newer. The only declared third-party dependency is Pygame 2.6.1.

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux:       source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

To use the browser view, run `python main.py --browser`, then open `http://127.0.0.1:8765`. Choose another port with `--port 8766`. The local server streams the Pygame-rendered frame and forwards input events; it does not run a separate web simulation or require a second frontend build. Stop it with Ctrl+C.

In AI mode, choose **UCS** or **Greedy A***, then press Enter. The original weighted Hybrid A* planner remains available as Greedy A*. UCS scores motions by travel/reverse/turn costs, rewards progress toward the bay using obstacle-aware `GoalGuide` route distance, rewards parallel heading, and rewards approaching from the open entrance. A forward/reverse switch costs 2.0 times the truck body's obstacle-aware route distance to the bay, so switching becomes cheaper as the truck approaches. Each steering action adds a 1.0 cost-unit maneuver penalty. Complete bay entry receives a very large reward. Distance progress is weighted at 1.2; heading and entrance alignment each at 1.5 per alignment-score unit. Heading alignment is `cos(2x)`, where `x` is truck heading relative to bay heading: +1 for parallel in either direction and -1 when perpendicular. Entrance approach alignment is `cos(x)`, where `x` is the angle from the bay-center-to-truck vector to the open-entrance direction: +1 at the entrance side, 0 beside a long edge, and -1 beyond the closed end. Rewards discount nonnegative edge costs, and UCS keeps a positive edge floor. This is progress-shaped UCS, rather than pure shortest-distance UCS. UCS uses a steering pulse followed by wheel centering and accelerates more on straight actions. These planners search the truck model; they do not learn from attempts.

## Controls

- Human: W forward, S reverse, A/D steer, Space brake.
- Shift or F2 switches Human/AI. In AI mode Space pauses/resumes search or driving.
- Enter starts AI. After a result, Enter or R resets; press Enter again to start AI.
- Arrow keys browse map categories/maps; click a map card to load it.
- H hides/shows the completed result; Escape exits.

The maps sidebar contains Basic with barriers, Industrial, and Parking lot categories with 18 authored scenarios total. Parking success requires the whole truck footprint to fit inside the bay. Collisions and map-edge excursions fail the run.

## Runtime and data flow

```text
maps.json
   │ load and validate
   ▼
environment.py ── scenario geometry, parking goal, collision checks
   │                         ▲
   ▼                         │ shared truck physics
main.py ◄────────────── vehicle.py
   │
   ├─ Human input ── fixed 1/120 s simulation steps ── outcomes
   │
   └─ AI start ── planner.py search ── route controls
                    │                       │
                    └─ candidate preview    └─ ActionPlayer replay through
                       (visual only)           same physics/collision path
   │
   ├─ attempts.py ── append local outcomes to runs/attempts.jsonl
   └─ browser_view.py ── optional local frame/input transport
```

1. `environment.load_map_definitions()` reads authored JSON and converts degree headings to radians. `create_scenario()` validates that the starting truck and parking bay are clear. Parking barriers are generated from the authored bay settings.
2. Human input or the AI controller advances `Truck.update()` at the fixed timestep. `environment.advance_truck()` subdivides movement and checks the rotated truck footprint against obstacles and map bounds.
3. The AI planner expands collision-checked motion templates. The orange search preview is not the actual truck and does not count toward driving time. When a route is found, its controls are replayed through the same simulation and collision checks; the truck pose is not teleported.
4. `main.py` recognizes success/failure, freezes the run, and records timing. `attempts.py` appends JSON Lines locally and rebuilds recent/best successful comparisons when the application starts. AI attempt rows include the selected planner in `algorithm` (`greedy_astar` or `ucs`); Human rows use `null`. Older rows without this field remain readable.
5. With `--browser`, `browser_view.py` transfers rendered frames and user input between the local Pygame application and a browser tab. Search, physics, maps, and attempt records remain in Python.

Each application launch also writes a structured JSON Lines debug log to `runs/logs/run_<timestamp>_<id>.jsonl`. It records startup/map stages, mode and planner selection, periodic planner/render/browser progress, collisions, run outcomes, and full tracebacks for stage errors. The directory is inside the ignored `runs/` data tree. Each file belongs to one launch, so compare its final events to find the last stage reached.

### Current evaluation and future training pipeline

Current saved records include timestamp, map/scenario and truck configuration, mode, outcome, driving seconds, AI planning seconds, and their sum. Human and AI timing have different start definitions: human timing begins at the first throttle input; AI driving timing begins at actual route playback, while active planning is recorded separately. The sum is not an end-to-end wall-clock measurement. Records are append-only JSON Lines under `runs/`, which is Git-ignored. Per-map best successful times are indexed locally. No distance, maneuver, or gear-change metrics are currently recorded.

There is no training data or training/execution model pipeline today. The pieces that would be needed for a reproducible ML workflow are not implemented: dataset/schema versioning, collection/export for observations and actions, train/validation/test splits, a training command, model artifacts, inference integration, and model evaluation. The current planner is algorithmic search, not a policy trained on the attempt log. The attempt log is useful evaluation history but is not a ready-to-train labeled dataset.

If adding ML later, keep collection, training, evaluation, and runtime inference as explicit separate stages. Version the scenario/vehicle/planner settings and data schema; preserve held-out scenarios; save model configuration and evaluation metrics beside artifacts; and compare inference against the existing planners using the same physics and collision checks. Do not silently reinterpret existing attempt records as training examples.

## File guide

| File | Responsibility |
| --- | --- |
| `main.py` | Application coordinator: initializes Pygame, loads/selects maps, handles input, draws the UI, advances fixed-step Human/AI runs, manages planner lifecycle, previews, replay, timers, outcomes, and command-line startup. |
| `vehicle.py` | Pygame-independent truck configuration and kinematic bicycle motion. Position is the rear axle midpoint; speed, steering, acceleration, braking, and turning limits are defined here. |
| `environment.py` | Map/scenario dataclasses, rectangle and polygon geometry, map JSON parsing, generated parking walls, spawn validation, whole-body parking test, collision checks, and shared safe motion advancement. |
| `planner.py` | Search node/action representations, state snapshots, obstacle-aware guidance grid, incremental Hybrid A*/UCS planners, collision-checked motion templates, route reconstruction, and tick-by-tick action playback. |
| `attempts.py` | Local JSONL attempt persistence, validation/recovery of readable records, comparison hashes, and latest/best successful timing lookups. |
| `debuglog.py` | Per-process structured JSONL event logger with unique filenames, periodic hot-loop summaries, and traceback capture. |
| `browser_view.py` | Standard-library HTTP server, browser page, rendered-frame streaming and queued input transport for the existing simulation. |
| `maps.json` | Authored map dimensions, starts, obstacles, parking bays, barrier settings, categories, and display metadata. This is scenario configuration, not training data. |
| `tests/` | Automated checks for vehicle motion, geometry/maps, AI planning and playback, UI/event behavior, browser transport, timing and persistence, and route-history rendering. |
| `requirements.txt` | Python package requirements (Pygame is pinned). |
| `.gitignore` | Excludes virtual environment, Python cache files, local attempt records, and OS metadata. |
| `context.md` | Longer project context, decisions, current limitations, implementation notes, and proposed roadmap. |
| `CS3346 Proposal.pdf` | Original project proposal document. |
| `README.md` | Setup, runtime behavior, architecture/data flow, current pipeline limits, and file index. |
| `AGENTS.md` | Contributor/agent guidance for making changes and keeping project documentation and verification accurate. |

## Search and simulation notes

`TruckConfig` uses illustrative rigid-truck dimensions and limits in metres and seconds. The model uses rear-axle bicycle kinematics and does not simulate tire slip, suspension, a trailer, or a calibrated drivetrain. `advance_truck()` uses adaptive collision subdivisions; planner rollouts also check the full truck footprint. This is a low-speed educational model, not a vehicle-grade physics simulator.

Hybrid A* uses a weighted distance/heading heuristic over discretized keys while retaining continuous pose states. It is bounded and is not guaranteed globally optimal or complete. UCS stops when the lowest accumulated-cost goal is removed from its priority queue. UCS uses `GoalGuide` route-distance change with distance-progress weight 1.2, `cos(2x)` heading alignment, and `cos(x)` entrance-side alignment with weights 1.5. A forward/reverse switch costs 2.0 times the current body-center `GoalGuide` distance to the bay; each steering action adds 1.0 cost unit. Entrance direction comes from each map's authored open bay end. Rewards discount nonnegative edge costs, with a small positive floor to prevent negative edges. UCS prunes a steering child only when a same-gear straight child is no worse in guide distance, heading alignment, entrance-side alignment, and edge cost. When all remaining valid choices regress on the combined progress score, it retains the least-regressive child. Every rollout is checked along the full truck footprint. This pruning reduces work but means UCS is optimal only over the retained action graph; it does not prove the original unpruned motion graph has no cheaper route. The live search log reports the cumulative number of pruned actions. The UI runs search incrementally so it can continue rendering and accepting input. The default search bound is 20,000 expanded states, with no default active-time cutoff; callers may provide an explicit `max_seconds` bound. Scoring weights are defined in `planner.py`.

Attempt records and timing comparisons are local to this checkout/user environment. They are not uploaded, synchronized, or aggregated into a team leaderboard. A saved time is only comparable when the map geometry/start and truck configuration match; the comparison key is derived from those settings.

## Checks

Run the automated suite from the repository root:

```bash
python -m unittest discover -s tests -v
```

The test suite checks important software behavior; it does not establish real-world vehicle accuracy, global planner optimality, or a completed Human/AI study. Keep claims about passed checks and scenario coverage tied to checks actually run against the current revision.
