# CS3346 Group Project Context

Last updated: November 20, 2026 (Eastern time).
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
- **Maps:** The open Basic category and all unwalled maps were removed. Three sidebar categories remain: Basic with barriers, Industrial, Parking lot. Each has six levels (18 total), with progressively increasing world area, obstacles, roads, walls, and realistic map-specific starts. All supplied bays have three solid walls and one entrance. Maps remain fixed for repeatable Human/AI comparisons.
- **Evaluation:** Compare manual and AI attempts using parking success, parking time in seconds, distance traveled in metres, and number of maneuvers. Gear changes must add to parking time.
- **Records:** Keep vehicle specifications, scenario settings, planner parameters, results, and limitations, using local JSON files or spreadsheets.
- **Excluded:** Traffic simulation, pedestrians, and detailed 3D graphics. An articulated tractor-trailer is beyond the initial rigid-truck implementation.

The proposal aims to optimize time and distance. Treat optimality as something to evaluate and justify, rather than assuming every returned path is globally optimal.

## Current stage

**Stage: working manual/AI simulator with an expanded map catalog and refreshed UI. The next phase is completing evaluation metrics and running reproducible comparisons.**

Implemented locally:

- Manual truck driving and live weighted Hybrid A* planning/control replay, using the same vehicle model and collision/parking rules.
- Eighteen fixed, walled parking scenarios across Basic with barriers, Industrial, and Parking lot. Each category has six increasingly large/complex maps and realistic map-specific starting poses.
- A polished shared native/browser interface: rounded panels, system fonts, category tabs and page controls, preview cards, a draggable vertical scrollbar, segmented Human/AI toggle, and a keyboard diagram.
- Persistent orange planning silhouettes: older routes fade while the latest/final route stays brightest. Result windows can be hidden to inspect the finished scene.
- Frozen success/failure outcomes; Enter after a result resets the truck and timer, then waits for another Enter before starting AI.
- Human/AI driving timers, separate active AI planning time, saved success/failure/aborted attempts, latest successful comparisons, and per-map all-time best driving times across local sessions.

The code is split into `main.py`, `vehicle.py`, `environment.py`, `planner.py`, `attempts.py`, and `browser_view.py`, with layouts in `maps.json`. The current automated suite has 82 tests. All 18 supplied parking scenarios have also passed AI search and collision-checked replay smoke trials. This demonstrates working examples, not a completed Human/AI evaluation or an optimality guarantee. Native desktop driving has not been manually verified.

**Next implementation:** finish iteration 5: distance, gear-change/maneuver counts, a shared gear-change delay, and versioned evaluation records. Then add export/batch evaluation and collect comparable Human/AI trials. The prioritized next steps and optional suggestions below are recommendations; follow the user's next request when choosing work.

### Run instructions and implementation decisions

Use Python 3.11 or newer. Create a virtual environment with `python3 -m venv .venv`, then install dependencies with `.venv/bin/python -m pip install -r requirements.txt`. Launch with `.venv/bin/python main.py`.

For the live browser, run `.venv/bin/python main.py --browser` and open http://127.0.0.1:8765. Use `--port` to choose a different loopback port. Ctrl+C stops the server. This uses the existing Pygame renderer with the SDL dummy video driver, a standard-library HTTP server, PNG frame streaming at up to 24 FPS, and queued keyboard/mouse events. No additional dependency is required. It is a local view, not a deployed website.

- Pygame is pinned to version 2.6.1. No physics engine is installed.
- Window: 1220 x 740 pixels. Map dimensions vary by layout, from 40 x 28 to 100 x 70 m. The world is uniformly fitted into an 800 x 500 viewport at (24, 112); previews use the same dimensions.
- World origin: center of the map is (0, 0), with x right and y up. Bounds are x = +/- width/2 and y = +/- height/2 for each selected layout. `world_to_screen()` converts to Pygame's screen coordinates.
- Appearance: dark charcoal pavement, white parking outlines without arrows, concrete sidewalks, green islands, colored parked cars, gray buildings, and rust-colored containers. This supersedes the earlier white-map style at the user's request. The surrounding interface uses a pale slate background, rounded white panels, green active controls, and a system sans-serif typeface (SF Pro Text when available, with cross-platform fallbacks). The bottom keyboard diagram shows WASD, spatial arrow keys, Shift, Space, Enter, R, H, and Escape; Space's action changes with the mode.
- Category navigation: three clickable tabs keep every category visible, with the browsed category green and its full name/page number underneath. The first tab is abbreviated "Barrier bays" for Basic with barriers. Previous/next buttons and Left/Right still browse categories without resetting an active run. The four-card map list has a visible, draggable vertical scrollbar and range count; clicking the track or using the wheel also scrolls. Native mouse and browser pointer events support dragging, including release outside the track and cancellation on focus loss. Category scrolling is remembered separately. Selecting a card or using Up/Down still loads a map and resets the run.
- Controls: W/S = forward/reverse; A/D = steer; Space = brake (Human) or pause/resume (AI); R = reset; Enter after a result = reset to the same start with zero timer; a second Enter starts AI. Shift cycles Human/AI once per press; both options are shown as a segmented toggle and can be clicked directly. Clicking the current mode does not reset it. F2 remains a toggle alias. Left/Right and < / > browse the three category pages with wrapping, preserving any current attempt. Up/Down selects the previous/next of six maps in the category with wrapping and automatic scrolling; the mouse wheel browses the sidebar, four cards at a time; changing maps resets/cancels the run. The active map card stays green when its category is visible. H shows/hides a finished result window; Escape exits. Focus loss pauses simulation and clears held Shift state. Shift is released through native KEYUP and browser keyup events to avoid repeated toggling while held.
- AI ignores manual driving, waits for Enter, and never auto-starts after an Enter reset. Every supplied map has a walled parking goal; custom targetless scenarios cannot start AI. Mode/map changes cancel search/playback; browsing a different category does not. The UI keeps the existing timing comparisons and persistent best records.
- Vehicle settings: 8 m long, 2.5 m wide, 4.5 m wheelbase, 1.5 m rear overhang; 35-degree maximum steering, 45 degrees/second steering rate; 6 m/s forward and 3 m/s reverse speed limits (20% faster than the previous defaults); acceleration 1.5 m/s², braking 3 m/s², coasting deceleration 0.35 m/s². These are illustrative settings, not a calibrated truck model.
- Vehicle position `(x, y)` is the rear axle midpoint; heading zero faces right, and positive heading/steering is counterclockwise. Every supplied map specifies a noncentral starting pose and heading in JSON, representing a gate, road entrance, staging lane, or warehouse zone. Both Human and AI reset to that pose; the world origin remains at the map center. Angles are stored in radians.
- Motion uses rear-axle bicycle kinematics: heading rate = speed * tan(steering) / wheelbase. The rear-axle minimum turn radius is about 6.43 m. Updates integrate arcs at a fixed 1/120-second timestep, with rendering capped at 60 FPS and stalled frame time capped at 0.25 seconds.
- Keep `vehicle.py` independent of Pygame so future AI planning can use the same motion model. Model reference: https://www.mathworks.com/help/robotics/ug/mobile-robot-kinematics-equations.html.
- Known limitations: collision response stops/rolls back the truck rather than simulating an impact. There is no trailer, tire slip, suspension, calibrated drivetrain, gear-change delay, distance, or maneuver logging. Both front wheel graphics use the same simplified steering angle.

### Maps and collision behavior

| Category / level | Map | World (m) | Rear-axle start / heading | Bay center / heading |
| --- | --- | --- | --- | --- |
| Basic with barriers / 1 | 01 / Straight approach | 40 x 28 | (-12, 0), 0 deg | (11, 0), 0 deg |
| Basic with barriers / 2 | 02 / Reverse into bay | 44 x 30 | (11, 0), 0 deg | (-12, 0), 0 deg |
| Basic with barriers / 3 | 03 / Northbound entry | 48 x 34 | (0, -12), 90 deg | (0, 8), 90 deg |
| Basic with barriers / 4 | 04 / Offset bay approach | 56 x 38 | (-21, -7), 0 deg | (18, 8), 0 deg |
| Basic with barriers / 5 | 05 / Corner staging yard | 64 x 44 | (-26, -12), 0 deg | (21, 13), 90 deg |
| Basic with barriers / 6 | 06 / Alternating gates | 76 x 50 | (-30, -15), 0 deg | (28, 15), 0 deg |
| Industrial / 1 | 01 / Receiving entrance | 44 x 30 | (-16, 0), 0 deg | (12, 0), 0 deg |
| Industrial / 2 | 02 / Dispatch reverse dock | 52 x 34 | (17, 0), 0 deg | (-16, 0), 0 deg |
| Industrial / 3 | 03 / Warehouse transfer | 64 x 44 | (-26, -10), 0 deg | (21, 13), 90 deg |
| Industrial / 4 | 04 / Distribution yard | 76 x 52 | (-31, -13), 0 deg | (28, 13), 0 deg |
| Industrial / 5 | 05 / Cross-dock campus | 88 x 60 | (-37, 17), 0 deg | (32, -16), 0 deg |
| Industrial / 6 | 06 / Freight terminal | 100 x 70 | (-42, -25), 0 deg | (40, 24), 90 deg |
| Parking lot / 1 | 01 / Small retail entrance | 44 x 30 | (-17, 0), 0 deg | (13, 0), 0 deg |
| Parking lot / 2 | 02 / Side-lot delivery | 56 x 36 | (-23, -5), 0 deg | (19, 8), 0 deg |
| Parking lot / 3 | 03 / Island turnaround | 64 x 44 | (-27, -12), 0 deg | (23, 13), 90 deg |
| Parking lot / 4 | 04 / Shopping centre | 76 x 52 | (-32, -15), 0 deg | (28, 15), 0 deg |
| Parking lot / 5 | 05 / Divided multi-lot | 88 x 60 | (-37, 16), 0 deg | (33, -17), 0 deg |
| Parking lot / 6 | 06 / Terminal access roads | 100 x 66 | (-43, -22), 0 deg | (40, 22), 90 deg |

All layouts have 10 x 4 m bays with three collision walls generated from `bay_barriers`. Each level increases world area; obstacle counts are nondecreasing within each category. `width`/`height` drive `Scenario.is_clear()`, map projection, and previews. Map starts and descriptions are explicit. `difficulty`/`briefing`/`category` are presentation metadata excluded from comparison hashes; world dimensions, starts, and geometry are included. Old attempts are preserved but changed layouts have different timing keys. `scroll_maps()` and keyboard selection reveal six maps while drawing four cards, and category browsing preserves the active run.


`environment.py` is independent of Pygame. Collision checks use the full rotated truck rectangle, convex polygon overlap checks, and map containment. Motion is sampled with adaptive subdivisions limiting estimated farthest-corner movement to about 4 cm. Blocked movement rolls back to the preceding valid pose and sets speed to zero; the application then ends the run in failure. This is sampled collision checking, not a general continuous swept-volume guarantee. Parking outlines are drivable target markings, not solid obstacles.

### Run outcomes

The user explicitly requested success when the truck is completely inside the parking zone. `Scenario.is_parked()` checks all four body corners in the bay's local coordinates, allowing only 1e-9 m roundoff tolerance. There is no separate heading or speed requirement; facing backwards is allowed if the full body fits. This replaces the earlier roadmap suggestion to require alignment and a stopped vehicle.

`main.py` tracks `run_result` as None, "success", or "failure". Both Human and AI modes show the centered green SUCCESS or red FAILED window, including driving time and separate AI planning time. Close or H hides the window without clearing the finished run/history; H reopens it. This restores the AI result window at the user's request, replacing the earlier banner. Either outcome sets speed to zero, clears accumulated time, and prevents further motion or steering updates. Enter or R clears the result and resets the starting pose, preserving the current fixed scenario. Map selection remains available and also clears the result. There is no empty practice layout in the supplied map list.

### Live AI search and driving

`HybridAStar` retains continuous truck states within bins for x/y (0.5 m), heading (10 degrees), speed, steering, and direction. Its nodes try one-second forward/reverse actions with straight/left/right steering and target up to 1.5 m/s. UCS uses one-second straight actions and 1.6-second steering actions so the wheels can return to center. Both planners keep the truck's vehicle limits. Templates are generated by `Truck.update()` at 1/120-second intervals. Search samples collision geometry every four ticks with an 8 cm conservative footprint margin. Actual playback rechecks movement using `advance_truck()` each physics tick.

`HybridAStar` cost includes traveled distance, a 1.1 reverse multiplier, a 2-unit direction-change penalty, and a small steering cost. Priority uses cost + 2.5 times a body-center distance/heading heuristic. This weighted, discretized search is not guaranteed globally optimal or complete. The default search bound is 20,000 expanded states; there is no default active-time cutoff. A caller may still pass an explicit `max_seconds` bound. Limit/exhaustion messages are distinct from collision failure and do not establish that a continuous solution is impossible. Motion templates are cached; static obstacle polygons are cached by the scenario.

AI mode also offers `UniformCostSearch` (UCS) alongside the original weighted Hybrid A*. UCS prioritizes accumulated edge cost and completes only when a goal node is removed from the priority queue. Its base edge cost includes traveled distance, reverse multiplier, a gear-switch cost of 2.0 times current obstacle-aware body-center route distance to the bay, and a 1.0 cost-unit penalty for each steering action. Distance progress uses the change in obstacle-aware `GoalGuide` route distance between old/new truck-body-center poses, weighted at 1.2. Heading alignment uses `cos(2x)`, where `x` is truck heading relative to bay heading; this gives +1 for either forward or reverse parallel poses and -1 for perpendicular poses, weighted at 1.5 per score unit. A separate position-approach score uses `cos(x)`, where `x` is the angle between the bay-center-to-truck vector and the open-entrance direction: +1 at the entrance side, 0 beside a long edge, and -1 beyond the closed end; it is weighted at 1.5 per score unit. The entrance direction is derived from each map's `bay_barriers.closed_end` setting. Progress/alignment improvements discount edge cost; regressions add cost. Complete bay entry receives a very large positive reward represented by discounting the final edge to a positive floor (`1e-6`) so no edge is negative. UCS removes a steering child only when the same-gear straight child is no worse on route distance, heading alignment, entrance alignment, and edge cost. If every retained valid child regresses on the combined progress score, the least-regressive child is preserved. This reduces redundant choices, but least-cost guarantees apply only to the retained action graph. Physical rollouts and playback retain full footprint checks.

`GoalGuide` builds an obstacle-aware 1 m Dijkstra field within the map-specific bounds on the first planning step, counting setup in `compute_seconds`. Occupancy uses an inflated width-based point clearance; interpolation supplies distance estimates to nearby continuous poses. This guides search around long partitions and closed bay ends, with stronger heading alignment near the goal. It is heuristic guidance, not a swept-truck feasibility guarantee; actual motion expansion/playback still checks the full footprint. Initial setup can exceed one nominal 8 ms batch. The default limit is 20,000 expansions (with no default time cutoff), and global optimality/completeness are not guaranteed.

The main loop calls `planner.step()` in small batches targeting roughly 8 ms, then returns to input/rendering. Light blue curves show explored motions; a darker blue curve shows the best candidate. The orange preview truck replays a current candidate during search, restarting from the initial pose when switching to another candidate. This preview is explicitly separate from the actual blue truck and does not count as executed driving in timing records. When a complete route is found, `ActionPlayer` feeds its controls to the actual simulation at normal time speed, without teleporting poses. Pausing or focus loss suspends the relevant work. Changing maps cancels and resets the run.

Orange visualization retains every accepted search-node pose and rejected collision pose, plus completed/interrupted preview endpoints. `planner.rejected_poses` exposes rejected rollouts, and `collect_planning_ghosts()` consumes new nodes/collision poses after each search batch. `retain_ghost()` deduplicates position/heading/steering, stamps a permanent floor layer at alpha 20 (~8%), and stamps a recent layer initially at alpha 128 (~50%). When a new batch adds poses, the recent layer's pixel alpha is multiplied by 225/255; the floor layer keeps old positions visible. `highlight_latest_route()` reconstructs the current best/returned node chain into a separate cached layer at alpha 210 (~82%); the moving preview uses the same stronger alpha. The final solution chain remains brightest through playback and after completion. No age fade occurs on render-only frames, pauses, or finished runs. The actual blue truck is fully opaque and drawn last. History survives route replacement, collision, search completion, driving, and result-window closing. Only reset, map change, or mode change clears it. These silhouettes are computed geometry, not physical vehicles.

Reference: https://ai.stanford.edu/~ddolgov/papers/dolgov_gpp_stair08.pdf. This project implements the hybrid-state search idea with the existing dynamic control model; it does not implement the paper's complete smoothing/optimization pipeline.

### Timing and saved attempts

`attempts.py` appends outcomes to `runs/attempts.jsonl` (Git-ignored) and reloads them on startup. Records contain UTC timestamp, full scenario and truck settings, outcome (success/failure/aborted), driving time, active planning time, and their sum. AI records also contain `algorithm` (`greedy_astar` or `ucs`), captured when search starts; Human records use null. Older rows without this field remain readable. A SHA-256 key over scenario + vehicle settings keeps comparisons specific to the same layout, starting pose, and truck. The UI compares the most recent successful Human and AI driving times; failures/aborts never replace a successful baseline. The right sidebar additionally shows all-time best successful Human and AI driving times for each map/configuration. `AttemptRecords.best_success()` uses an in-memory minimum index rebuilt from all JSONL records on startup and updated on each result. Times persist across runs/restarts; failures, aborts, and slower successes never overwrite a best. No online or cross-machine leaderboard is implemented.

Human timing starts on the first non-braked throttle input. Once started it includes stopped/thinking time, stops at the result, and counts fixed 1/120 s simulation ticks. AI starts after Enter but driving time counts only blue-truck playback; `planner.compute_seconds` tracks active search separately. Waiting before start, focus loss, and AI pause are excluded. Map selection aborts/resets the current attempt. The recorded sum is driving + active planning, not an end-to-end wall-clock duration. The live timers freeze on outcome. Reset clears only current timing; switching modes preserves the previous successful baseline. Reset/map/mode changes or app exit record an unfinished started attempt as aborted before changing its scenario/mode. Save failures retain session records and show an on-screen message.

### Verification

The local `.venv` uses Python 3.11.1 and Pygame 2.6.1. Run `.venv/bin/python -m unittest discover -s tests -v`: 82 tests pass. Tests cover motion, geometry, outcomes, actual AI replay, input controls (including debounced Shift mode toggling and category/map navigation and Enter-after-result reset without auto-start), fixed maps/previews, persistent per-map best times, timer start/pause/freeze, render-rate independence, mode comparison, persistence, failed/aborted attempts, interrupted records, and save errors. Additional checks cover carousel wrapping/immediate activation, arrow isolation, persistent silhouettes through success/collision, age-based alpha and final-route emphasis, restored AI success/failure windows, closing/reopening without reset, rejected-pose collection, and clearing on reset/map/mode changes. Smoke searches found and replayed collision-free parking routes on all 18 parking maps, including larger worlds, gate partitions, and their map-defined starts. Rendered screenshots verify category headers, both mode choices, the barrier geometry, and per-map best-time labels. The live browser verified the 18-map catalog without Basic, the corrected authored spawn on initial launch, category switching, automatic list scrolling, and the 100 x 70 m industrial terminal view. Earlier checks verified the mode toggle, records, and AI-ready reset. Full AI replay tests verify that Enter after a result resets without auto-starting. The UI refresh was verified in the live browser: category tabs highlight the browsed page without loading a map, scrollbar dragging reveals maps 3–6, selecting a later map activates it, and Shift updates the mode and Space keycap action. Tests also exercise native dragging, track clicks, pointer-event ordering, release, and focus-loss cancellation. Native desktop driving is not verified.

If running through VS Code, select `.venv/bin/python` and use **Run Python File in Terminal**; Code Runner's generic `python` command may select system Python without Pygame.

## Numbered implementation plan

Each iteration should leave a working application and a visible or measurable result before moving on.

1. **Initial Python GUI and empty 2D map - complete (headless verification).** Set up the Python dependencies and a simple entry point. Open a Pygame window with an empty bounded map, a consistent metres-to-pixels scale, and a working update/render loop. **Done when:** the application launches and closes cleanly and displays the map.

2. **Truck drawing, motion, and manual controls - complete (automated/headless verification).** Draw a truck with a clear front direction. Add configurable length, width, wheelbase, maximum steering angle, and speed limits. Implement forward driving, reversing, steering, stopping, and reset using a low-speed kinematic model and a fixed simulation timestep. **Done when:** a user can drive the truck smoothly, and its turning behavior respects the vehicle settings in both gears.

3. **Collisions and parking detection - complete under the user's requested rule.** Obstacles, map boundaries, full rotated footprint checks, sampled movement checks, and parking targets are implemented. Full body containment triggers green success; object/edge collisions trigger red failure. Both outcomes freeze the run until retry/reset. Per the user's instruction, there is no additional speed/heading requirement. **Done when:** collisions and valid parking are recognized consistently and stop the current run.

4. **Authored 2D maps and selection - implemented.** Eighteen reusable JSON layouts include fixed walled bays, map-specific dimensions/starts, progressive difficulty, and styled obstacles/roads. Category tabs/arrows, four preview cards, a draggable scrollbar, keyboard navigation, and saved per-map best times are implemented. Vehicle variations and broader evaluation are tracked under 10 and 11. JSON remains the map format; Tiled is not integrated. **Done when:** a user can select, load, and reset the intended test scenarios reliably.

5. **Manual baseline and performance recording - timing and persistent attempts implemented; other metrics pending.** Human/AI driving clocks, separate active planning time, durable success/failure/abort records, map/config-specific baselines, and side-by-side comparisons are implemented. Remaining: distance traveled, gear changes, maneuver definitions/counts, and a documented gear-change delay that contributes to parking time. **Done when:** attempts include all agreed evaluation metrics with matching Human/AI definitions.

6. **AI planning foundation - implemented.** Planner inputs include the current scenario, truck configuration, and starting state. It generates and rejects forward/reverse motion primitives using the shared model/geometry, retains continuous states inside discrete bins, and exposes candidate curves/actions for display. Goal checks use the same full-containment rule as human mode.

7. **First working Hybrid A* planner - implemented, further tuning pending.** Weighted search includes a priority queue, costs, heuristic, state merging, path reconstruction, and bounded failure handling. Valid forward/reverse routes have been found and replayed on all 18 supplied walled parking scenarios, including warehouse and parking-lot layouts. An obstacle-aware guidance field helps route around walls and partitions. Remaining refinement includes matching costs to the eventual measured time/gear-change model and testing wider scenario/configuration coverage.

8. **AI path display and execution - implemented, including local timing records.** Both views show Human/AI modes, Enter start, pause/reset/cancellation, explored curves, persistent orange candidate silhouettes with older routes fading and the latest path brightest, blue-truck control replay, outcomes, and saved timing comparisons. Remaining evaluation metrics are tracked under iteration 5. Keep search/preview work separate from actual driving records.

9. **Random parking scenarios - deferred by user; fixed maps only.** Random target placement and regeneration were removed at the user's request. Every target is now part of its map definition. Use predefined layouts for reproducible human/AI comparisons; do not restore random targets unless explicitly requested. Record this as a scope reduction from the proposal.

10. **Vehicle variation and planner refinement.** Test different rigid-truck dimensions, steering limits, turning radii, road widths, and parking-space sizes. Refine search resolution, motion lengths, costs, and heuristics based on recorded failures and runtime. Keep difficult predefined maps for repeatable checks. **Done when:** the planner has documented results across several configurations and reports failures or timeouts cleanly.

11. **Human-versus-AI evaluation.** Run manual and AI attempts from identical starts with identical vehicle settings. Include both development maps and new scenarios not used for tuning. Compare success rate, parking time including gear-change delays, distance, and maneuvers; report planning runtime separately. Retain collisions, timeouts, and failures in the results. **Done when:** saved results support comparison tables or plots and an honest discussion of limitations.

12. **Final demonstration, report, and source package.** Prepare reproducible parking demonstrations, finalize the results analysis, document setup and run instructions, and include scenario files, configurations, and source code. Explain the vehicle model, Hybrid A* design, human baseline, and any scope reductions. **Done when:** another person can run the simulator from the instructions and reproduce the reported demonstrations and evaluation setup.

## Prioritized next steps

These items are not implemented yet. Complete one useful, verifiable increment at a time.

1. **Complete shared attempt metrics (iteration 5).** Accumulate distance along accepted physical movement, excluding resets and orange previews. Count actual forward/reverse changes after the truck stops; do not count coasting or repeated throttle input as new gear changes. Define a maneuver as a continuous forward or reverse segment, with pauses in the same direction belonging to the same segment. Add a configurable gear-change delay to the shared model, search rollouts, and playback so both modes pay the same simulated cost. Document the chosen delay as an illustrative setting, and verify that rejected collisions, pauses, resets, and outcomes do not inflate metrics.
2. **Make records reproducible and exportable (iterations 5/11).** Version the attempt schema; save planner settings/version, expanded states, structured failure reason, and the new metrics alongside the existing map/truck settings. Keep old JSONL records readable, and show missing historical metrics as unavailable rather than zero. Add CSV export and an attempt-history table/filter. Export successes, failures, and aborts; a successful best time alone is not an evaluation dataset.
3. **Add an AI benchmark runner (iterations 10/11).** Run the planner and real collision-checked playback from authored starts without the GUI, using recorded settings and fixed limits. Save per-map success/failure, timeout reason, planning time, driving time, distance, maneuvers, and expansions. Cover all 18 layouts plus held-out scenarios and multiple rigid-truck configurations. Keep repeated runs/settings identifiable; deterministic repeats alone do not measure robustness.
4. **Collect the Human baseline and comparison results (iteration 11).** Choose and record a trial count/protocol before collecting results, use identical starts/vehicles, and retain failed attempts. Report success rate and driving metrics with active planning time separate. Human speed limits currently reach 6 m/s while AI primitives target 1.5 m/s; disclose this policy difference, and compare matched speed settings in an additional experiment before claiming one mode is faster. The existing recorded total excludes pauses/focus loss and is not end-to-end wall time.
5. **Refine planning from measured failures and runtime (iteration 10).** Tune resolution, primitive duration, reverse/steering penalties, and heuristic weight using benchmark evidence. Align the objective with the agreed time/distance/gear-delay metrics. Split guidance-grid initialization into bounded batches or another cancellable task so large maps do not stall input/rendering. Keep full-footprint checks and confirm that found controls still replay successfully; report bounded search failure without claiming a scenario is impossible.
6. **Prepare the reproducible final demo/report (iteration 12).** Verify native driving on the target Mac, repeat browser checks at the presentation window size, select representative easy/reverse/complex demonstrations, and generate comparison tables/plots from exported records. Document physics assumptions, timing rules, search limits, fixed-map scope reduction, and remaining limitations. Keep user timing data out of source-control commits.

## Feature suggestions and improvements

These are optional ideas, not completed features or a promise to implement them. Prioritize the evaluation work above before expanding scope.

| Suggestion | Benefit / implementation boundary |
| --- | --- |
| Attempt-history panel and CSV export | Review retries, failures, and Human/AI comparisons; use the same stored records as the report. |
| Layer controls and route replay | Toggle explored curves, orange silhouettes, and the final route for clarity; retain all planned poses and the default age-based opacity behavior. Replay stored controls without contaminating the original attempt metrics. |
| Zoom/pan with a reset-view button | Make 100 m maps easier to inspect. Keep physics in world coordinates and rebuild screen-space route caches when the camera changes. |
| Configurable rigid-truck presets | Compare a shorter delivery truck with the current rigid truck. Include every changed setting in comparison keys and validate starts, bays, and turning clearance. |
| Planner settings / progress panel | Show elapsed active planning time, expanded states, limits, and cancellation; label weighted search as heuristic rather than globally optimal. Save selected parameters with attempts. |
| Additional fixed challenge scenarios | Add angled entrances, constrained reverse docks, and narrow approaches with validated collision-free starts. Keep scenarios fixed and versioned for repeatable comparisons. |
| UI readability and accessibility | Check contrast, scalable text, window resizing, focus indication, and category/selection labels that remain understandable without relying only on color. Browser controls currently stream an image rather than exposing individual in-image buttons to assistive technology. |
| Small rendering/maintainability cleanup | Extract UI components from the growing `main.py` and profile route-history drawing/PNG streaming before optimizing. Preserve shared behavior between native and browser views. |

Do not reintroduce random parking targets, add trailer physics, or change the user's full-containment success rule without a new request. A map editor, articulated trailer, dynamic traffic/pedestrians, cloud leaderboards, and 3D graphics are outside the current delivery priorities.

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
- Whether any future scenario-editing request justifies a map editor; JSON is sufficient for the current authored layouts.
- Refinements to the implemented Hybrid A* resolutions, motion choices, heuristic, costs, and limits based on wider evaluation.
- The numerical gear-change delay, final maneuver-count convention, structured search/collision failure reasons, and evaluation trial counts/protocol. The next-step definitions above are proposals until implemented and documented.
- How Bipon and Ryan will divide implementation tasks.

## Guidance for future sessions

Read this file and inspect the current repository before continuing. Use the proposal as the original scope reference. Treat the roadmap and suggested structure as recommendations that can be adjusted, and distinguish implemented behavior from planned work.

After each completed iteration, update the date, current stage, iteration statuses, decisions made, run instructions, known issues, and next task in this file. Record actual results and limitations as they become available. Do not assume a milestone was completed just because its date has passed.
