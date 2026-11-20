# CS3346 Group Project Context

Last updated: November 19, 2026 (Eastern time).
Source: `CS3346 Proposal.pdf`, pages 1-4, and the current local repository.

## Project overview

**Project:** AI-Powered Realistic Truck Parking Simulator  
**Course / group:** CS3346A, Group 38  
**Team:** Bipon Roy and Ryan Bomon Irani; both are developers.  
**Repository:** https://github.com/biponroy47/cs_3346_group_project

We are building a local Python application showing a truck driving and parking in a top-down 2D environment. A person can drive the truck manually, or an AI can plan and execute a parking route. Both modes must use the same vehicle constraints and parking scenarios so we can compare their performance fairly.

The central question is whether an AI can find effective parking maneuvers while respecting realistic truck dimensions, steering limits, turning radius, forward/reverse movement, and obstacles.

## Scope and proposed approach

- **Interface:** Python and Pygame, with a visible map, truck, obstacles, and target parking space.
- **Vehicle:** Start with a rigid truck without a trailer, using simplified low-speed kinematic steering physics. The truck must follow turning arcs rather than rotate in place or move sideways.
- **Physics tooling:** A custom low-speed kinematic bicycle model is implemented in `vehicle.py`. No external physics engine is needed for the current rigid truck.
- **AI:** An initial incremental weighted Hybrid A* planner is implemented in `planner.py`, accounting for continuous pose, speed, steering, truck footprint, obstacles, and forward/reverse movement. Native and browser interfaces show search progress and execute found routes. Further tuning/evaluation remains.
- **Maps:** Nine fixed layouts in `maps.json`, arranged as a 3 x 3 preview panel: basic open lots; buildings/shipping crates; realistic lots with parked cars, sidewalks, dividers, and paint. Parking bays stay fixed even though the basic maps place them in varied positions. No random target regeneration. Maps support optional starting poses and visual object kinds; JSON replaces the proposed Tiled tooling.
- **Evaluation:** Compare manual and AI attempts using parking success, parking time in seconds, distance traveled in metres, and number of maneuvers. Gear changes must add to parking time.
- **Records:** Keep vehicle specifications, scenario settings, planner parameters, results, and limitations, using local JSON files or spreadsheets.
- **Excluded:** Traffic simulation, pedestrians, and detailed 3D graphics. An articulated tractor-trailer is beyond the initial rigid-truck implementation.

The proposal aims to optimize time and distance. Treat optimality as something to evaluate and justify, rather than assuming every returned path is globally optimal.

## Current stage

**Stage: manual demo and initial live AI parking implemented. Iterations 1-3, 6, and the first working planner in 7 are implemented; most of 8's UI/playback is implemented, with driving/planning timing and durable attempt records implemented.**

The local checkout includes `main.py` (interface and mode controls), `vehicle.py` (motion), `environment.py` (scenarios/geometry), `maps.json` (nine layouts), `planner.py` (incremental weighted Hybrid A* and control replay), `browser_view.py` (local browser display/input), `attempts.py` (persistent timing records), tests, and documentation. Human mode keeps manual controls. AI mode waits for Enter, displays explored curves and an orange moving candidate preview while searching, then drives the actual blue truck along a found route. All movement uses the same truck model. Maps now use dark pavement, white bays without arrows, and styled solid obstacles while keeping the centered origin. Human/AI timers and JSONL attempt records are implemented; distance, maneuver counts, and gear-change delay are still pending. Work in other branches or elsewhere has not been verified.

Iterations 1-3 and 6 are implemented, together with an initial planner (7) and most of the AI interface/playback (8). Parts of 4 are also implemented: JSON layouts, fixed targets, and a panel of labeled map previews. Random target generation has been removed at the user's request. A complete AI parking attempt was also observed in the live browser. Native desktop driving has not been checked in this session. The roadmap is derived from the proposal, not a schedule quoted from it.

**Next step:** The remaining iteration 5 metrics (distance, gear changes, maneuvers, gear-change delay) and broader planner evaluation. More scenario configuration remains. Follow the user's next request when prioritizing.

### Run instructions and implementation decisions

Use Python 3.11 or newer. Create a virtual environment with `python3 -m venv .venv`, then install dependencies with `.venv/bin/python -m pip install -r requirements.txt`. Launch with `.venv/bin/python main.py`.

For the live browser, run `.venv/bin/python main.py --browser` and open http://127.0.0.1:8765. Use `--port` to choose a different loopback port. Ctrl+C stops the server. This uses the existing Pygame renderer with the SDL dummy video driver, a standard-library HTTP server, PNG frame streaming at up to 24 FPS, and queued keyboard/mouse events. No additional dependency is required. It is a local view, not a deployed website.

- Pygame is pinned to version 2.6.1. No physics engine is installed.
- Window: 960 x 720 pixels. Map: 40 x 25 metres. Scale: 20 pixels per metre.
- World origin: center of the map is (0, 0), with x right and y up. Bounds: x = -20 to +20 metres; y = -12.5 to +12.5 metres. `world_to_screen()` converts to Pygame's screen coordinates.
- Appearance: dark charcoal pavement, white parking outlines without arrows, concrete sidewalks, green islands, colored parked cars, gray buildings, and rust-colored containers. This supersedes the earlier white-map style at the user's request. The surrounding interface remains light gray.
- Controls: W/Up = forward; S/Down = reverse; A/Left and D/Right = steer; Space = brake; R = reset; Enter after a result = fresh attempt on the same map/target; M/Select map = open the map preview panel. Escape closes the panel first, otherwise exits; the window close button always exits. Opposing throttle brakes before reversing. Releasing throttle coasts; releasing steering gradually straightens the wheels. Losing focus or opening the panel pauses the simulation. The panel shows all nine labeled 192 x 120 thumbnails in three themed rows with the starting truck, bay, and obstacles. Click a card or use Left/Right and Up/Down (three columns) plus Enter. Close or outside click dismisses it; gaps inside keep it open.
- Mode button or F2 switches Human/AI and resets the truck. AI mode ignores manual driving inputs, waits for Enter to start, and uses Space to pause/resume. R cancels and resets to AI-ready; Enter after an AI result resets and starts a fresh search. Changing maps cancels old search/playback state immediately. An empty map cannot start AI because it has no parking goal.
- Vehicle settings: 8 m long, 2.5 m wide, 4.5 m wheelbase, 1.5 m rear overhang; 35-degree maximum steering, 45 degrees/second steering rate; 6 m/s forward and 3 m/s reverse speed limits (20% faster than the previous defaults); acceleration 1.5 m/s², braking 3 m/s², coasting deceleration 0.35 m/s². These are illustrative settings, not a calibrated truck model.
- Vehicle position `(x, y)` is the rear axle midpoint, heading zero faces right, and positive heading/steering is counterclockwise. Most maps reset the body to (0, 0), rear axle (-2.5, 0). The retail entrance resets the rear axle to (-13, 0), heading 0; `MapDefinition.start` supplies the shared Human/AI starting pose. Angles are stored in radians.
- Motion uses rear-axle bicycle kinematics: heading rate = speed * tan(steering) / wheelbase. The rear-axle minimum turn radius is about 6.43 m. Updates integrate arcs at a fixed 1/120-second timestep, with rendering capped at 60 FPS and stalled frame time capped at 0.25 seconds.
- Keep `vehicle.py` independent of Pygame so future AI planning can use the same motion model. Model reference: https://www.mathworks.com/help/robotics/ug/mobile-robot-kinematics-equations.html.
- Known limitations: collision response stops/rolls back the truck rather than simulating an impact. There is no trailer, tire slip, suspension, calibrated drivetrain, gear-change delay, distance, or maneuver logging. Both front wheel graphics use the same simplified steering angle.

### Maps and collision behavior

| Row | Map | Target center / heading | Contents |
| --- | --- | --- | --- |
| Basic | Free practice | None | Open pavement |
| Basic | East bay | (12, 6) / 0 degrees | Open pavement |
| Basic | North bay | (-10, 5) / 90 degrees | Open pavement |
| Objects | Building courtyard | (-10, -9) / 0 degrees | Building and container |
| Objects | Warehouse aisle | (3, 5) / 0 degrees | Two long buildings |
| Objects | Shipping yard | (-11, 0) / 0 degrees | Three containers |
| Realistic | Retail lot entrance | (11, 0) / 0 degrees | Entrance start, parked cars, sidewalks, island |
| Realistic | Divided parking lot | (12, 6) / 0 degrees | Parked cars, crosswalk paint, sidewalks, islands |
| Realistic | Service loading dock | (-11, 0) / 0 degrees | Loading markings, building, container, cars, sidewalks, island |

All maps use the same dimensions and 10 x 4 m truck bays. Targets, obstacles, starts, and decorative paint are fixed in `maps.json`. `Rectangle.kind` controls appearance; solid geometry stays in `obstacles`, while drivable paint stays in `decorations`. Thumbnails use the same renderer and starting pose as the active map. Reset/reselect/restart preserves each target. Do not restore random target regeneration without a new user request.

`environment.py` is independent of Pygame. Collision checks use the full rotated truck rectangle, convex polygon overlap checks, and map containment. Motion is sampled with adaptive subdivisions limiting estimated farthest-corner movement to about 4 cm. Blocked movement rolls back to the preceding valid pose and sets speed to zero; the application then ends the run in failure. This is sampled collision checking, not a general continuous swept-volume guarantee. Parking outlines are drivable target markings, not solid obstacles.

### Run outcomes

The user explicitly requested success when the truck is completely inside the parking zone. `Scenario.is_parked()` checks all four body corners in the bay's local coordinates, allowing only 1e-9 m roundoff tolerance. There is no separate heading or speed requirement; facing backwards is allowed if the full body fits. This replaces the earlier roadmap suggestion to require alignment and a stopped vehicle.

`main.py` tracks `run_result` as None, "success", or "failure". Success shows a centered green SUCCESS panel; hitting an object or map boundary shows a red FAILED panel. Either outcome sets speed to zero, clears accumulated time, and prevents further motion or steering updates. Enter or R clears the result and resets the starting pose, preserving the current fixed scenario. Map selection remains available and also clear the result. The empty map cannot trigger success because it has no parking bay.

### Live AI search and driving

`HybridAStar` retains continuous truck states within bins for x/y (0.5 m), heading (10 degrees), speed, steering, and direction. Each node tries one-second forward/reverse actions with straight/left/right steering. AI speed targets are capped at 1.5 m/s; the vehicle's allowed speed and steering limits are unchanged. Templates are generated by `Truck.update()` at 1/120-second intervals. Search samples collision geometry every four ticks with an 8 cm conservative footprint margin. Actual playback rechecks movement using `advance_truck()` each physics tick.

Search cost includes traveled distance, a 1.1 reverse multiplier, a 2-unit direction-change penalty, and a small steering cost. Priority uses cost + 2.5 times a body-center distance/heading heuristic. This weighted, discretized search is not guaranteed globally optimal or complete. Default limits are 20,000 expanded states or 40 seconds of active computation. Limit/exhaustion messages are distinct from collision failure and do not establish that a continuous solution is impossible. Motion templates are cached; static obstacle polygons are cached by the scenario.

The main loop calls `planner.step()` in small batches targeting roughly 8 ms, then returns to input/rendering. Light blue curves show explored motions; a darker blue curve shows the best candidate. The orange preview truck replays a current candidate during search, restarting from the initial pose when switching to another candidate. This preview is explicitly separate from the actual blue truck and does not count as executed driving in timing records. When a complete route is found, `ActionPlayer` feeds its controls to the actual simulation at normal time speed, without teleporting poses. Pausing, focus loss, or the map menu suspends the relevant work.

Reference: https://ai.stanford.edu/~ddolgov/papers/dolgov_gpp_stair08.pdf. This project implements the hybrid-state search idea with the existing dynamic control model; it does not implement the paper's complete smoothing/optimization pipeline.

### Timing and saved attempts

`attempts.py` appends outcomes to `runs/attempts.jsonl` (Git-ignored) and reloads them on startup. Records contain UTC timestamp, full scenario and truck settings, outcome (success/failure/aborted), driving time, active planning time, and their sum. A SHA-256 key over scenario + vehicle settings keeps comparisons specific to the same layout, starting pose, and truck. The UI compares the most recent successful Human and AI driving times; failures/aborts never replace a successful baseline.

Human timing starts on the first non-braked throttle input. Once started it includes stopped/thinking time, stops at the result, and counts fixed 1/120 s simulation ticks. AI starts after Enter but driving time counts only blue-truck playback; `planner.compute_seconds` tracks active search separately. Waiting before start, map-panel time, focus loss, and AI pause are excluded. The recorded sum is driving + active planning, not an end-to-end wall-clock duration. The live timers freeze on outcome. Reset clears only current timing; switching modes preserves the previous successful baseline. Reset/map/mode changes or app exit record an unfinished started attempt as aborted before changing its scenario/mode. Save failures retain session records and show an on-screen message.

### Verification

The local `.venv` uses Python 3.11.1 and Pygame 2.6.1. Run `.venv/bin/python -m unittest discover -s tests -v`: 56 tests pass. Tests cover motion, geometry, outcomes, actual AI replay, input controls, fixed maps/previews, timer start/pause/freeze, render-rate independence, mode comparison, persistence, failed/aborted attempts, interrupted records, and save errors. Smoke searches found and replayed collision-free parking routes on all eight parking maps, including the three realistic layouts and their map-defined starts. Rendered screenshots and the live browser verified the nine-card panel, realistic colors, entrance start, and timing HUD. Native desktop driving is not verified.

If running through VS Code, select `.venv/bin/python` and use **Run Python File in Terminal**; Code Runner's generic `python` command may select system Python without Pygame.

## Numbered implementation plan

Each iteration should leave a working application and a visible or measurable result before moving on.

1. **Initial Python GUI and empty 2D map - complete (headless verification).** Set up the Python dependencies and a simple entry point. Open a Pygame window with an empty bounded map, a consistent metres-to-pixels scale, and a working update/render loop. **Done when:** the application launches and closes cleanly and displays the map.

2. **Truck drawing, motion, and manual controls - complete (automated/headless verification).** Draw a truck with a clear front direction. Add configurable length, width, wheelbase, maximum steering angle, and speed limits. Implement forward driving, reversing, steering, stopping, and reset using a low-speed kinematic model and a fixed simulation timestep. **Done when:** a user can drive the truck smoothly, and its turning behavior respects the vehicle settings in both gears.

3. **Collisions and parking detection - complete under the user's requested rule.** Obstacles, map boundaries, full rotated footprint checks, sampled movement checks, and parking targets are implemented. Full body containment triggers green success; object/edge collisions trigger red failure. Both outcomes freeze the run until retry/reset. Per the user's instruction, there is no additional speed/heading requirement. **Done when:** collisions and valid parking are recognized consistently and stop the current run.

4. **More 2D maps and scenario configurations - partially complete.** Nine reusable JSON layouts, a three-row panel, smaller previews, map-specific starts, fixed bays, and styled buildings/crates/cars/sidewalks/dividers are implemented. Remaining: vehicle variations and further difficulty progression as needed. Simple JSON is the current map format; Tiled is not integrated. **Done when:** a user can select, load, and reset the intended test scenarios reliably.

5. **Manual baseline and performance recording - timing and persistent attempts implemented; other metrics pending.** Human/AI driving clocks, separate active planning time, durable success/failure/abort records, map/config-specific baselines, and side-by-side comparisons are implemented. Remaining: distance traveled, gear changes, maneuver definitions/counts, and a documented gear-change delay that contributes to parking time. **Done when:** attempts include all agreed evaluation metrics with matching Human/AI definitions.

6. **AI planning foundation - implemented.** Planner inputs include the current scenario, truck configuration, and starting state. It generates and rejects forward/reverse motion primitives using the shared model/geometry, retains continuous states inside discrete bins, and exposes candidate curves/actions for display. Goal checks use the same full-containment rule as human mode.

7. **First working Hybrid A* planner - implemented, further tuning pending.** Weighted search includes a priority queue, costs, heuristic, state merging, path reconstruction, and bounded failure handling. Valid forward/reverse routes have been found and replayed on fixed open and building scenarios. Remaining refinement includes matching costs to the eventual measured time/gear-change model and testing wider scenario/configuration coverage.

8. **AI path display and execution - controls, live search, playback, and timing export implemented.** Both views show Human/AI modes, Enter start, pause/reset/cancellation, explored curves, orange candidate previews, blue-truck control replay, outcomes, and saved timing comparisons. Remaining evaluation metrics are tracked under iteration 5. Keep search/preview work separate from actual driving records.

9. **Random parking scenarios - deferred by user; fixed maps only.** Random target placement and regeneration were removed at the user's request. Every target is now part of its map definition. Use predefined layouts for reproducible human/AI comparisons; do not restore random targets unless explicitly requested. Record this as a scope reduction from the proposal.

10. **Vehicle variation and planner refinement.** Test different rigid-truck dimensions, steering limits, turning radii, road widths, and parking-space sizes. Refine search resolution, motion lengths, costs, and heuristics based on recorded failures and runtime. Keep difficult predefined maps for repeatable checks. **Done when:** the planner has documented results across several configurations and reports failures or timeouts cleanly.

11. **Human-versus-AI evaluation.** Run manual and AI attempts from identical starts with identical vehicle settings. Include both development maps and new scenarios not used for tuning. Compare success rate, parking time including gear-change delays, distance, and maneuvers; report planning runtime separately. Retain collisions, timeouts, and failures in the results. **Done when:** saved results support comparison tables or plots and an honest discussion of limitations.

12. **Final demonstration, report, and source package.** Prepare reproducible parking demonstrations, finalize the results analysis, document setup and run instructions, and include scenario files, configurations, and source code. Explain the vehicle model, Hybrid A* design, human baseline, and any scope reductions. **Done when:** another person can run the simulator from the instructions and reproduce the reported demonstrations and evaluation setup.

## Suggested implementation structure

The GUI, vehicle model, and environment are separated into `main.py`, `vehicle.py`, and `environment.py`; layouts live in `maps.json`. `planner.py` contains search/control playback and `browser_view.py` provides the local browser view. `attempts.py` stores timing records; distance and maneuver evaluation remain future work.

| Part | Responsibility |
| --- | --- |
| Application / GUI | Window, input, controls, drawing, and simulation loop |
| Vehicle model | Dimensions, pose, steering, speed, and motion updates |
| Environment | Map loading, obstacles, collisions, and parking checks |
| Planner | Motion generation, Hybrid A* search, and route reconstruction |
| Evaluation | Attempt timing, distance, gear changes, and result export |
| Data files | Reusable scenarios, vehicle configurations, and recorded results |

Manual driving, planning, and AI playback should share the same movement and collision rules. Keep simulation coordinates in metres and angles in a consistent unit; convert to pixels only for drawing. Keep planning runtime separate from the simulated time used to compare driving performance.

## Proposal milestones

These are the original targets, not a record of completed work. The dates below are in 2026.

| Target | Planned evidence |
| --- | --- |
| Week 8, November 2-6 | Basic physics, controls, parking maps, and the beginning of the AI implementation |
| Week 10, November 16-20 | Completed truck physics, collisions, test maps, and an AI that can park and record its performance |
| December 7, 11:55 p.m. Eastern | Final simulator, demonstrations, human/AI comparisons, results analysis, limitations, and source code |

As of this local inspection, the project is within the proposal's midpoint window. Both manual and initial AI parking demos include maps, obstacles, recognition, and outcome screens. Completing evaluation metrics beyond timing and broader AI trials remain priorities.

## Risks and scope reductions allowed by the proposal

- Start with a rigid truck and simplified low-speed steering to control physics complexity.
- If scenario generation takes too long, use fewer predefined environments while preserving vehicle movement constraints. Record this as a reduction from the proposed random-scenario deliverable.
- If Hybrid A* is infeasible, the proposal permits UCS as a fallback. It must still use valid truck movements and collision checks; document the algorithm change and measured limitations.
- Trailer articulation, advanced graphics, and extra interface polish should not delay the simulator, planner, or evaluation.

## Decisions still to make

- Any further vehicle tuning based on driving feedback. Parking success currently follows the user's full-containment-only rule.
- Whether richer scenario requirements justify Tiled beyond the current JSON layouts.
- Refinements to the implemented Hybrid A* resolutions, motion choices, heuristic, costs, and limits based on wider evaluation.
- Gear-change delay, maneuver definition, failure rules, and evaluation trial counts.
- How Bipon and Ryan will divide implementation tasks.

## Guidance for future sessions

Read this file and inspect the current repository before continuing. Use the proposal as the original scope reference. Treat the roadmap and suggested structure as recommendations that can be adjusted, and distinguish implemented behavior from planned work.

After each completed iteration, update the date, current stage, iteration statuses, decisions made, run instructions, known issues, and next task in this file. Record actual results and limitations as they become available. Do not assume a milestone was completed just because its date has passed.
