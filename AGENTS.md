# Contributor Guide

This guide is for people and coding agents making changes in this repository. Start by reading the relevant source and tests; use current code as the authority when it differs from older notes in `context.md` or `README.md`.

## Project boundaries

- This is a Python/Pygame rigid-truck parking simulator with model-based Hybrid A* and UCS route search. It is not currently a machine-learning project: there is no training loop, learned model, dataset pipeline, or model inference stage.
- Preserve the shared behavior between Human and AI: the truck model is in `vehicle.py`, scenario/collision rules are in `environment.py`, and the planner’s found controls are replayed through the same simulation checks.
- The browser view is a transport/display option for the native simulation. Do not fork physics, planner behavior, or scenario state into a second browser implementation.
- Maps and attempt records have different roles. `maps.json` is authored scenario input; `runs/attempts.jsonl` is local outcome history and is ignored by Git.
- Treat project results as educational simulator measurements, not real-vehicle calibration or proof of global optimality.

## Source map

- `main.py`: application orchestration, Pygame UI and events, map/mode lifecycle, incremental search, route previews/replay, outcome windows, clocks, and CLI flags.
- `vehicle.py`: independent truck configuration and bicycle-model kinematics.
- `environment.py`: scenario/map parsing, geometry, spawn and goal rules, obstacle/boundary checks, and safe motion advancement.
- `planner.py`: search state/actions, Hybrid A* and UCS, rollout caching, guidance, route reconstruction, and action playback.
- `attempts.py`: comparison keys and append-only local attempt persistence.
- `browser_view.py`: local HTTP/browser frame and input bridge.
- `maps.json`: authored maps, not generated or learned data.
- `tests/`: behavioral checks grouped by vehicle, environment, planner, simulator, browser, timing, AI mode, category, and planning visuals.
- `context.md`: historical/project background and proposed next steps. Verify implementation claims in code before relying on it.

For the high-level runtime and data flow, see the architecture section in `README.md`.

## Change workflow

1. Inspect the call chain and related tests before editing. Avoid assuming that a UI-only change is isolated: AI search, route preview, route playback, timers, and result recording share lifecycle code in `main.py`.
2. Keep physics and geometry in their existing Pygame-independent modules unless the change genuinely requires UI behavior. Prefer small functions with explicit inputs so planner rollouts and live simulation can use the same rules.
3. When changing a planner, check both its search cost/priority semantics and the exact controls replayed by `ActionPlayer`. A successful search result is useful only if replay reaches the goal using actual collision-checked physics.
   UCS uses nonnegative edges. Its distance-progress term should compare obstacle-aware `GoalGuide` distance at old/new body-center poses. A forward/reverse switch costs 2.0 times the current body-center route distance to the bay. Keep heading alignment as bay-relative `cos(2x)` and entrance-side position alignment as `cos(x)` measured from the actual open-end direction; complete-goal-entry reward discounts positive edge cost. Preserve the positive edge floor, large goal-entry reward, and forward/reverse parallel equivalence. Document scoring changes in `README.md` and `context.md`.
   UCS sibling pruning may remove a steering action only when a same-gear straight rollout dominates it on route distance, heading alignment, entrance alignment, and edge cost. If all retained valid actions regress on the combined progress score, keep the least-regressive move. This is heuristic pruning: describe optimality as applying to the retained action graph, not the full motion graph.
4. Keep map coordinates in metres and headings in radians internally. `maps.json` stores headings in degrees; `environment.py` performs conversion. Preserve explicit map starts, targets, and collision geometry.
5. Preserve existing attempt records when changing schemas. If schema changes are needed, make old JSONL rows readable or add explicit version handling; do not silently reinterpret historical times or treat them as ML labels.
6. Update `README.md` when user-facing behavior, setup, data flow, or limitations change. Update this file when contributor workflow or architecture boundaries change. Keep statements about tests, map coverage, and evaluation current and evidence-based.
7. Inspect the final diff for unrelated edits and generated files. `runs/` and Python caches should remain ignored; do not remove or overwrite user data as cleanup.

## Verification

Use the repository’s unittest suite after code changes that affect runtime behavior:

```bash
python -m unittest discover -s tests -v
```

Relevant focused checks can be run with `python -m unittest discover -s tests -p 'test_planner.py' -v` (replace the pattern for another test module). For UI/browser changes, use the existing browser and event tests as relevant. Do not claim a check passed unless it was run against the current working tree. Tests do not establish global route optimality, physical calibration, or completion of the Human/AI evaluation study.

## Data, evaluation, and future ML work

Current runtime pipeline:

```text
maps.json → environment scenario → vehicle motion/collision checks
          → Human input OR search planner → collision-checked playback
          → outcome/timers → local runs/attempts.jsonl
```

Current records capture outcomes and timing, not a sequence of observations/actions suitable for supervised training. There is no implemented dataset split, training command, model artifact, inference adapter, or benchmark runner. If a future task adds these, define versioned boundaries for: collection and label provenance; train/validation/held-out scenario splits; reproducible training/configuration; saved model and dependency metadata; evaluation against existing planners; and runtime loading/fallback behavior. Keep evaluation and inference on the shared vehicle/environment checks. Preserve the existing search planners as baselines unless the task explicitly asks to replace them.

## Safety and scope of edits

- Do not send attempt records, map data, or project files to external services unless a user explicitly requests that action.
- Do not commit or publish changes unless explicitly requested.
- Avoid changing `maps.json` geometry or attempt-record files as collateral to code/documentation work.
- Do not claim that UCS, Hybrid A*, or any future learned policy is optimal without a proof and matching assumptions. The current continuous-motion problem is discretized and bounded.
