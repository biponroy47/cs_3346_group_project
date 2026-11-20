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
- **AI:** Hybrid A*, building on the A* algorithm covered in class. Planning must account for position, heading, truck size, steering constraints, obstacles, and forward/reverse maneuvers.
- **Maps:** Six selectable layouts are implemented in `maps.json`: empty, two fixed parking layouts, and three building/object layouts with random parking spots. Tiled was proposed but is not currently needed; layouts use simple JSON. More general randomly generated scenes remain future work.
- **Evaluation:** Compare manual and AI attempts using parking success, parking time in seconds, distance traveled in metres, and number of maneuvers. Gear changes must add to parking time.
- **Records:** Keep vehicle specifications, scenario settings, planner parameters, results, and limitations, using local JSON files or spreadsheets.
- **Excluded:** Traffic simulation, pedestrians, and detailed 3D graphics. An articulated tractor-trailer is beyond the initial rigid-truck implementation.

The proposal aims to optimize time and distance. Treat optimality as something to evaluate and justify, rather than assuming every returned path is globally optimal.

## Current stage

**Stage: iterations 1-3 complete under the user's full-containment parking rule, with six selectable layouts and random parking targets also implemented.**

The local checkout includes `main.py` (Pygame interface), `vehicle.py` (vehicle model), `environment.py` (scenarios and geometry), `maps.json` (six layouts), `tests/`, dependency configuration, and documentation. The truck supports gradual acceleration, coasting, braking, reversing, steering limits, and reset. The white 40 x 25 metre map retains its thin gray border and centered origin, with no grid or coordinate labels. A Select map button opens a paused dropdown. Two open layouts have fixed green parking bays; three building layouts generate random green parking bays. Full containment in a bay produces a green SUCCESS screen; collisions with gray objects or map edges produce a red FAILED screen. Both outcomes freeze the run. Enter or R restarts on the same map and target. No AI planner or evaluation records exist yet. Work in other branches or elsewhere has not been verified.

Iterations 1-3 are implemented. Parts of iterations 4 and 9 were brought forward: reusable JSON layouts, map selection, and random target placement. Thirty automated checks pass. All six maps, the dropdown, and success/failure screens have been rendered and visually inspected with a headless display. Interactive driving in a native desktop window has not been checked in this session. The remaining roadmap is derived from the proposal, not a schedule quoted from it.

**Next step:** Remaining iteration 4 scenario configuration work, then iteration 5 manual-baseline performance recording. Follow the user's next request when prioritizing.

### Run instructions and implementation decisions

Use Python 3.11 or newer. Create a virtual environment with `python3 -m venv .venv`, then install dependencies with `.venv/bin/python -m pip install -r requirements.txt`. Launch with `.venv/bin/python main.py`.

- Pygame is pinned to version 2.6.1. No physics engine is installed.
- Window: 960 x 720 pixels. Map: 40 x 25 metres. Scale: 20 pixels per metre.
- World origin: center of the map is (0, 0), with x right and y up. Bounds: x = -20 to +20 metres; y = -12.5 to +12.5 metres. `world_to_screen()` converts to Pygame's screen coordinates.
- Appearance: white map, thin gray border, light gray surrounding area. The user requested this simpler appearance and centered coordinates. Status and control hints are outside the map.
- Controls: W/Up = forward; S/Down = reverse; A/Left and D/Right = steer; Space = brake; R = reset; Enter after a result = fresh attempt on the same map/target; M/Select map = open dropdown; New spot = regenerate target on random-parking maps. Escape closes the dropdown first, otherwise exits; the window close button always exits. Opposing throttle brakes before reversing. Releasing throttle coasts; releasing steering gradually straightens the wheels. Losing focus or opening the dropdown pauses the simulation. Dropdown navigation also supports Up/Down and Enter.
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
| Courtyard - random parking | Random center and cardinal heading | Two buildings |
| Warehouses - random parking | Random center and cardinal heading | Two long buildings |
| Loading yard - random parking | Random center and cardinal heading | Three rectangles |

All layouts share the same dimensions and centered starting truck. Fixed parking bays are 10 x 4 metres; random bays use truck length + 2 m and truck width + 1.5 m. Arrows indicate the target heading. Selecting any map resets the truck. Random layouts generate a target once on selection or New spot; R resets only the truck and preserves the target and seed. Scenario seeds are retained in memory, not yet exported. Generation rejects overlaps with the starting truck, obstacles, or edges, adding 0.75 m clearance around the bay. Geometric validity does not establish route feasibility; procedural obstacle generation remains future work.

`environment.py` is independent of Pygame. Collision checks use the full rotated truck rectangle, convex polygon overlap checks, and map containment. Motion is sampled with adaptive subdivisions limiting estimated farthest-corner movement to about 4 cm. Blocked movement rolls back to the preceding valid pose and sets speed to zero; the application then ends the run in failure. This is sampled collision checking, not a general continuous swept-volume guarantee. Parking outlines are drivable target markings, not solid obstacles.

### Run outcomes

The user explicitly requested success when the truck is completely inside the parking zone. `Scenario.is_parked()` checks all four body corners in the bay's local coordinates, allowing only 1e-9 m roundoff tolerance. There is no separate heading or speed requirement; facing backwards is allowed if the full body fits. Bay arrows remain visual guidance. This replaces the earlier roadmap suggestion to require alignment and a stopped vehicle.

`main.py` tracks `run_result` as None, "success", or "failure". Success shows a centered green SUCCESS panel; hitting an object or map boundary shows a red FAILED panel. Either outcome sets speed to zero, clears accumulated time, and prevents further motion or steering updates. Enter or R clears the result and resets the starting pose, preserving the current scenario and random seed. Map selection and New spot remain available and also clear the result. The empty map cannot trigger success because it has no parking bay.

### Verification

The local `.venv` uses Python 3.11.1 and Pygame 2.6.1. Run `.venv/bin/python -m unittest discover -s tests -v`: 30 checks pass. These cover truck motion at the new speeds, rendering-rate independence, rotated obstacle geometry, collision blocking, random generation, map controls, full containment in horizontal/rotated bays, rejection of partial overlap, allowed backwards/boundary-fit parking, empty-map behavior, success/failure freezing, retries, and clearing results on map changes. Geometry-level checks still verify rolling back from contact; application-level checks verify contact ends the run. Scenario validity checks include 50 seeds per random layout (150 targets). Success and building-collision failure screens were triggered through application logic, rendered, and visually inspected; clean window-close handling also passed headlessly. Native desktop interaction has not been checked in this session.

If running through VS Code, select `.venv/bin/python` and use **Run Python File in Terminal**; Code Runner's generic `python` command may select system Python without Pygame.

## Numbered implementation plan

Each iteration should leave a working application and a visible or measurable result before moving on.

1. **Initial Python GUI and empty 2D map - complete (headless verification).** Set up the Python dependencies and a simple entry point. Open a Pygame window with an empty bounded map, a consistent metres-to-pixels scale, and a working update/render loop. **Done when:** the application launches and closes cleanly and displays the map.

2. **Truck drawing, motion, and manual controls - complete (automated/headless verification).** Draw a truck with a clear front direction. Add configurable length, width, wheelbase, maximum steering angle, and speed limits. Implement forward driving, reversing, steering, stopping, and reset using a low-speed kinematic model and a fixed simulation timestep. **Done when:** a user can drive the truck smoothly, and its turning behavior respects the vehicle settings in both gears.

3. **Collisions and parking detection - complete under the user's requested rule.** Obstacles, map boundaries, full rotated footprint checks, sampled movement checks, and parking targets are implemented. Full body containment triggers green success; object/edge collisions trigger red failure. Both outcomes freeze the run until retry/reset. Per the user's instruction, there is no additional speed/heading requirement. **Done when:** collisions and valid parking are recognized consistently and stop the current run.

4. **More 2D maps and scenario configurations - partially complete.** Six reusable JSON layouts, selectable/resettable maps, fixed parking poses, and varied rectangular obstacles are implemented. Remaining: scenario-specific starting poses and dimensions if needed, more deliberate reverse-parking/loading-dock difficulty progression, and saved generated scenarios. Simple JSON is the current map format; Tiled is not integrated. **Done when:** a user can select, load, and reset the intended test scenarios reliably.

5. **Manual baseline and performance recording.** Show elapsed simulation time, distance traveled, gear changes, maneuvers, and success/failure. Define how maneuvers are counted and choose a documented gear-change delay that contributes to parking time. Export attempts with their scenario and vehicle settings. **Done when:** a manual parking attempt produces a reproducible result record that the AI can use in the same format.

6. **AI planning foundation.** Define the planner input and output: scenario, vehicle settings, starting pose, target pose, and a path containing poses and driving actions. Generate short forward/reverse steering movements using the same vehicle model and collision checks as manual driving. Choose position/heading bins for tracking explored states and explicit parking tolerances. **Done when:** candidate movements can be displayed and invalid movements are rejected.

7. **First working Hybrid A* planner.** Add the search queue, accumulated route cost, heuristic, visited-state handling, and path reconstruction. Start with the easiest map and allow both forward and reverse driving. Include a search limit and clear failure result. Define the cost terms for distance, travel time, and gear changes so they match the evaluation goals. **Done when:** the planner finds a valid parking route on a simple scenario, including a scenario that requires reversing.

8. **AI path display and execution.** Draw the planned path and animate the truck following its driving actions through the simulator. Add manual/AI mode selection, start, pause, and reset. Recheck collisions and parking success during execution. Record AI attempts with the same metrics as manual attempts, while recording planning runtime separately from simulated parking time. **Done when:** the AI visibly completes a parking maneuver and exports its result.

9. **Random parking scenarios - target placement implemented; broader generation pending.** Three fixed obstacle layouts support random targets with reproducible in-memory seeds and invalid-geometry rejection. Remaining: varied obstacle placements and starts, saved scenario/seed export, and tracking unsolved cases. Valid geometry alone does not establish solvability. **Done when:** a generated scenario can be saved, replayed, and used for identical manual and AI attempts.

10. **Vehicle variation and planner refinement.** Test different rigid-truck dimensions, steering limits, turning radii, road widths, and parking-space sizes. Refine search resolution, motion lengths, costs, and heuristics based on recorded failures and runtime. Keep difficult predefined maps for repeatable checks. **Done when:** the planner has documented results across several configurations and reports failures or timeouts cleanly.

11. **Human-versus-AI evaluation.** Run manual and AI attempts from identical starts with identical vehicle settings. Include both development maps and new scenarios not used for tuning. Compare success rate, parking time including gear-change delays, distance, and maneuvers; report planning runtime separately. Retain collisions, timeouts, and failures in the results. **Done when:** saved results support comparison tables or plots and an honest discussion of limitations.

12. **Final demonstration, report, and source package.** Prepare reproducible parking demonstrations, finalize the results analysis, document setup and run instructions, and include scenario files, configurations, and source code. Explain the vehicle model, Hybrid A* design, human baseline, and any scope reductions. **Done when:** another person can run the simulator from the instructions and reproduce the reported demonstrations and evaluation setup.

## Suggested implementation structure

The GUI, vehicle model, and environment are separated into `main.py`, `vehicle.py`, and `environment.py`; layout data lives in `maps.json`. Planning and evaluation are still future work. Keep it small initially and split files as needed.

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

As of this local inspection, the project is within the proposal's midpoint window. The manually driven demo includes maps, obstacles, parking recognition, and stopped success/failure screens. AI parking and baseline performance recording remain priorities.

## Risks and scope reductions allowed by the proposal

- Start with a rigid truck and simplified low-speed steering to control physics complexity.
- If scenario generation takes too long, use fewer predefined environments while preserving vehicle movement constraints. Record this as a reduction from the proposed random-scenario deliverable.
- If Hybrid A* is infeasible, the proposal permits UCS as a fallback. It must still use valid truck movements and collision checks; document the algorithm change and measured limitations.
- Trailer articulation, advanced graphics, and extra interface polish should not delay the simulator, planner, or evaluation.

## Decisions still to make

- Any further vehicle tuning based on driving feedback. Parking success currently follows the user's full-containment-only rule.
- Whether richer scenario requirements justify Tiled beyond the current JSON layouts.
- Hybrid A* resolutions, motion choices, heuristic, route cost weights, and search limits.
- Gear-change delay, maneuver definition, failure rules, and evaluation trial counts.
- How Bipon and Ryan will divide implementation tasks.

## Guidance for future sessions

Read this file and inspect the current repository before continuing. Use the proposal as the original scope reference. Treat the roadmap and suggested structure as recommendations that can be adjusted, and distinguish implemented behavior from planned work.

After each completed iteration, update the date, current stage, iteration statuses, decisions made, run instructions, known issues, and next task in this file. Record actual results and limitations as they become available. Do not assume a milestone was completed just because its date has passed.
