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
- **Maps:** Six selectable layouts are implemented in `maps.json`: empty, two open parking layouts, and three building/object layouts, all with fixed parking bays. A panel shows all six labeled map previews. Tiled was proposed but is not currently needed; layouts use simple JSON. Random target generation was removed at the user's request; keep parking spots fixed.
- **Evaluation:** Compare manual and AI attempts using parking success, parking time in seconds, distance traveled in metres, and number of maneuvers. Gear changes must add to parking time.
- **Records:** Keep vehicle specifications, scenario settings, planner parameters, results, and limitations, using local JSON files or spreadsheets.
- **Excluded:** Traffic simulation, pedestrians, and detailed 3D graphics. An articulated tractor-trailer is beyond the initial rigid-truck implementation.

The proposal aims to optimize time and distance. Treat optimality as something to evaluate and justify, rather than assuming every returned path is globally optimal.

## Current stage

**Stage: manual demo and initial live AI parking implemented. Iterations 1-3, 6, and the first working planner in 7 are implemented; most of 8's UI/playback is implemented, with performance logging still pending.**

The local checkout includes `main.py` (interface and mode controls), `vehicle.py` (motion), `environment.py` (scenarios/geometry), `maps.json` (six layouts), `planner.py` (incremental weighted Hybrid A* and control replay), `browser_view.py` (local browser display/input), tests, and documentation. Human mode keeps manual controls. AI mode waits for Enter, displays explored curves and an orange moving candidate preview while searching, then drives the actual blue truck along a found route. All movement uses the same truck model. The map stays white with its centered origin and existing layouts/outcome screens. There are no exported evaluation records yet. Work in other branches or elsewhere has not been verified.

Iterations 1-3 and 6 are implemented, together with an initial planner (7) and most of the AI interface/playback (8). Parts of 4 are also implemented: JSON layouts, fixed targets, and a panel of labeled map previews. Random target generation has been removed at the user's request. A complete AI parking attempt was also observed in the live browser. Native desktop driving has not been checked in this session. The roadmap is derived from the proposal, not a schedule quoted from it.

**Next step:** Iteration 5 performance recording for human and AI attempts, plus broader planner testing/refinement. More scenario configuration remains. Follow the user's next request when prioritizing.

### Run instructions and implementation decisions

Use Python 3.11 or newer. Create a virtual environment with `python3 -m venv .venv`, then install dependencies with `.venv/bin/python -m pip install -r requirements.txt`. Launch with `.venv/bin/python main.py`.

For the live browser, run `.venv/bin/python main.py --browser` and open http://127.0.0.1:8765. Use `--port` to choose a different loopback port. Ctrl+C stops the server. This uses the existing Pygame renderer with the SDL dummy video driver, a standard-library HTTP server, PNG frame streaming at up to 24 FPS, and queued keyboard/mouse events. No additional dependency is required. It is a local view, not a deployed website.

- Pygame is pinned to version 2.6.1. No physics engine is installed.
- Window: 960 x 720 pixels. Map: 40 x 25 metres. Scale: 20 pixels per metre.
- World origin: center of the map is (0, 0), with x right and y up. Bounds: x = -20 to +20 metres; y = -12.5 to +12.5 metres. `world_to_screen()` converts to Pygame's screen coordinates.
- Appearance: white map, thin gray border, light gray surrounding area. The user requested this simpler appearance and centered coordinates. Status and control hints are outside the map.
- Controls: W/Up = forward; S/Down = reverse; A/Left and D/Right = steer; Space = brake; R = reset; Enter after a result = fresh attempt on the same map/target; M/Select map = open the map preview panel. Escape closes the panel first, otherwise exits; the window close button always exits. Opposing throttle brakes before reversing. Releasing throttle coasts; releasing steering gradually straightens the wheels. Losing focus or opening the panel pauses the simulation. The panel shows all six labeled thumbnails with the starting truck, bay, and obstacles. Click a card or use Left/Right and Up/Down (three columns) plus Enter. Close or outside click dismisses it; gaps inside keep it open.
- Mode button or F2 switches Human/AI and resets the truck. AI mode ignores manual driving inputs, waits for Enter to start, and uses Space to pause/resume. R cancels and resets to AI-ready; Enter after an AI result resets and starts a fresh search. Changing maps cancels old search/playback state immediately. An empty map cannot start AI because it has no parking goal.
- Vehicle settings: 8 m long, 2.5 m wide, 4.5 m wheelbase, 1.5 m rear overhang; 35-degree maximum steering, 45 degrees/second steering rate; 6 m/s forward and 3 m/s reverse speed limits (20% faster than the previous defaults); acceleration 1.5 m/s², braking 3 m/s², coasting deceleration 0.35 m/s². These are illustrative settings, not a calibrated truck model.
- Vehicle position `(x, y)` is the rear axle midpoint, heading zero faces right, and positive heading/steering is counterclockwise. Reset centers the body at world (0, 0), placing the rear axle at (-2.5, 0). Angles are stored in radians.
- Motion uses rear-axle bicycle kinematics: heading rate = speed * tan(steering) / wheelbase. The rear-axle minimum turn radius is about 6.43 m. Updates integrate arcs at a fixed 1/120-second timestep, with rendering capped at 60 FPS and stalled frame time capped at 0.25 seconds.
- Keep `vehicle.py` independent of Pygame so future AI planning can use the same motion model. Model reference: https://www.mathworks.com/help/robotics/ug/mobile-robot-kinematics-equations.html.
- Known limitations: collision response stops/rolls back the truck rather than simulating an impact. There is no trailer, tire slip, suspension, calibrated drivetrain, gear-change delay, or evaluation logging. Both front wheel graphics use the same simplified steering angle.

### Maps and collision behavior

| Map | Parking target | Obstacles |
| --- | --- | --- |
| Empty map | None | None |
| Open lot - east parking | Fixed, center (12, 6), heading 0 degrees | None |
| Open lot - north parking | Fixed, center (-10, 5), heading 90 degrees | None |
| Courtyard | Fixed, center (-10, -9), heading 0 degrees | Two buildings |
| Warehouses | Fixed, center (3, 5), heading 0 degrees | Two long buildings |
| Loading yard | Fixed, center (-11, 0), heading 0 degrees | Three rectangles |

All layouts share the same dimensions and centered starting truck. Parking bays are 10 x 4 metres with fixed coordinates in `maps.json`; arrows indicate heading. Selecting a map resets the truck. Resetting, reselecting, or restarting preserves each map's target. The user explicitly removed target regeneration, so do not reintroduce it without a new request. Thumbnails share the active map's geometry renderer and show the same starting truck. Geometric validation rejects obstructed starts/bays or out-of-bounds bays; it does not establish route feasibility.

`environment.py` is independent of Pygame. Collision checks use the full rotated truck rectangle, convex polygon overlap checks, and map containment. Motion is sampled with adaptive subdivisions limiting estimated farthest-corner movement to about 4 cm. Blocked movement rolls back to the preceding valid pose and sets speed to zero; the application then ends the run in failure. This is sampled collision checking, not a general continuous swept-volume guarantee. Parking outlines are drivable target markings, not solid obstacles.

### Run outcomes

The user explicitly requested success when the truck is completely inside the parking zone. `Scenario.is_parked()` checks all four body corners in the bay's local coordinates, allowing only 1e-9 m roundoff tolerance. There is no separate heading or speed requirement; facing backwards is allowed if the full body fits. Bay arrows remain visual guidance. This replaces the earlier roadmap suggestion to require alignment and a stopped vehicle.

`main.py` tracks `run_result` as None, "success", or "failure". Success shows a centered green SUCCESS panel; hitting an object or map boundary shows a red FAILED panel. Either outcome sets speed to zero, clears accumulated time, and prevents further motion or steering updates. Enter or R clears the result and resets the starting pose, preserving the current fixed scenario. Map selection remains available and also clear the result. The empty map cannot trigger success because it has no parking bay.

### Live AI search and driving

`HybridAStar` retains continuous truck states within bins for x/y (0.5 m), heading (10 degrees), speed, steering, and direction. Each node tries one-second forward/reverse actions with straight/left/right steering. AI speed targets are capped at 1.5 m/s; the vehicle's allowed speed and steering limits are unchanged. Templates are generated by `Truck.update()` at 1/120-second intervals. Search samples collision geometry every four ticks with an 8 cm conservative footprint margin. Actual playback rechecks movement using `advance_truck()` each physics tick.

Search cost includes traveled distance, a 1.1 reverse multiplier, a 2-unit direction-change penalty, and a small steering cost. Priority uses cost + 2.5 times a body-center distance/heading heuristic. This weighted, discretized search is not guaranteed globally optimal or complete. Default limits are 20,000 expanded states or 40 seconds of active computation. Limit/exhaustion messages are distinct from collision failure and do not establish that a continuous solution is impossible. Motion templates are cached; static obstacle polygons are cached by the scenario.

The main loop calls `planner.step()` in small batches targeting roughly 8 ms, then returns to input/rendering. Light blue curves show explored motions; a darker blue curve shows the best candidate. The orange preview truck replays a current candidate during search, restarting from the initial pose when switching to another candidate. This preview is explicitly separate from the actual blue truck and must not count as executed driving in future evaluation records. When a complete route is found, `ActionPlayer` feeds its controls to the actual simulation at normal time speed, without teleporting poses. Pausing, focus loss, or the map menu suspends the relevant work.

Reference: https://ai.stanford.edu/~ddolgov/papers/dolgov_gpp_stair08.pdf. This project implements the hybrid-state search idea with the existing dynamic control model; it does not implement the paper's complete smoothing/optimization pipeline.

### Verification

The local `.venv` uses Python 3.11.1 and Pygame 2.6.1. Run `.venv/bin/python -m unittest discover -s tests -v`: 47 tests pass. Coverage includes motion/geometry/outcomes, real AI control replay into a fixed bay and around buildings, reverse parking, bounded search failure, Enter gating, manual-input isolation, moving search preview, pause/reset/mode/map cancellation, browser serving/input, fixed bays across reloads/reselection, and map card selection/navigation/closing. Planner smoke runs found and replayed collision-free parking routes on all five fixed parking maps. The new six-card panel was also verified in the live browser. A complete AI parking attempt was observed in the browser before this panel update. Native desktop driving is not verified.

If running through VS Code, select `.venv/bin/python` and use **Run Python File in Terminal**; Code Runner's generic `python` command may select system Python without Pygame.

## Numbered implementation plan

Each iteration should leave a working application and a visible or measurable result before moving on.

1. **Initial Python GUI and empty 2D map - complete (headless verification).** Set up the Python dependencies and a simple entry point. Open a Pygame window with an empty bounded map, a consistent metres-to-pixels scale, and a working update/render loop. **Done when:** the application launches and closes cleanly and displays the map.

2. **Truck drawing, motion, and manual controls - complete (automated/headless verification).** Draw a truck with a clear front direction. Add configurable length, width, wheelbase, maximum steering angle, and speed limits. Implement forward driving, reversing, steering, stopping, and reset using a low-speed kinematic model and a fixed simulation timestep. **Done when:** a user can drive the truck smoothly, and its turning behavior respects the vehicle settings in both gears.

3. **Collisions and parking detection - complete under the user's requested rule.** Obstacles, map boundaries, full rotated footprint checks, sampled movement checks, and parking targets are implemented. Full body containment triggers green success; object/edge collisions trigger red failure. Both outcomes freeze the run until retry/reset. Per the user's instruction, there is no additional speed/heading requirement. **Done when:** collisions and valid parking are recognized consistently and stop the current run.

4. **More 2D maps and scenario configurations - partially complete.** Six reusable JSON layouts, labeled map previews, selectable/resettable maps, fixed parking poses, and varied rectangular obstacles are implemented. Remaining: scenario-specific starting poses and dimensions if needed, more deliberate reverse-parking/loading-dock difficulty progression, and more predefined scenarios. Simple JSON is the current map format; Tiled is not integrated. **Done when:** a user can select, load, and reset the intended test scenarios reliably.

5. **Manual baseline and performance recording.** Show elapsed simulation time, distance traveled, gear changes, maneuvers, and success/failure. Define how maneuvers are counted and choose a documented gear-change delay that contributes to parking time. Export attempts with their scenario and vehicle settings. **Done when:** a manual parking attempt produces a reproducible result record that the AI can use in the same format.

6. **AI planning foundation - implemented.** Planner inputs include the current scenario, truck configuration, and starting state. It generates and rejects forward/reverse motion primitives using the shared model/geometry, retains continuous states inside discrete bins, and exposes candidate curves/actions for display. Goal checks use the same full-containment rule as human mode.

7. **First working Hybrid A* planner - implemented, further tuning pending.** Weighted search includes a priority queue, costs, heuristic, state merging, path reconstruction, and bounded failure handling. Valid forward/reverse routes have been found and replayed on fixed open and building scenarios. Remaining refinement includes matching costs to the eventual measured time/gear-change model and testing wider scenario/configuration coverage.

8. **AI path display and execution - mode controls, live search, and playback implemented; metrics/export pending.** Human/AI toggle, Enter start, pause/reset/cancellation, live explored curves, an orange candidate preview, blue-truck control replay, and outcome checks are implemented in both native and browser views. Remaining: record/export attempts using the same metrics as human mode, keeping active planning runtime separate from actual driving time and preview animation.

9. **Random parking scenarios - deferred by user; fixed maps only.** Random target placement and regeneration were removed at the user's request. Every target is now part of its map definition. Use predefined layouts for reproducible human/AI comparisons; do not restore random targets unless explicitly requested. Record this as a scope reduction from the proposal.

10. **Vehicle variation and planner refinement.** Test different rigid-truck dimensions, steering limits, turning radii, road widths, and parking-space sizes. Refine search resolution, motion lengths, costs, and heuristics based on recorded failures and runtime. Keep difficult predefined maps for repeatable checks. **Done when:** the planner has documented results across several configurations and reports failures or timeouts cleanly.

11. **Human-versus-AI evaluation.** Run manual and AI attempts from identical starts with identical vehicle settings. Include both development maps and new scenarios not used for tuning. Compare success rate, parking time including gear-change delays, distance, and maneuvers; report planning runtime separately. Retain collisions, timeouts, and failures in the results. **Done when:** saved results support comparison tables or plots and an honest discussion of limitations.

12. **Final demonstration, report, and source package.** Prepare reproducible parking demonstrations, finalize the results analysis, document setup and run instructions, and include scenario files, configurations, and source code. Explain the vehicle model, Hybrid A* design, human baseline, and any scope reductions. **Done when:** another person can run the simulator from the instructions and reproduce the reported demonstrations and evaluation setup.

## Suggested implementation structure

The GUI, vehicle model, and environment are separated into `main.py`, `vehicle.py`, and `environment.py`; layouts live in `maps.json`. `planner.py` contains search/control playback and `browser_view.py` provides the local browser view. Evaluation recording is still future work.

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

As of this local inspection, the project is within the proposal's midpoint window. Both manual and initial AI parking demos include maps, obstacles, recognition, and outcome screens. Baseline performance recording and broader AI evaluation remain priorities.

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
