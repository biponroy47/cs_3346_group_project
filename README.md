# Truck Parking Simulator

CS3346A, Group 38 - Bipon Roy and Ryan Bomon Irani.

A Python/Pygame simulator for comparing manual truck parking with an AI planner.
The current version supports human driving and live AI parking across selectable maps, in a Pygame window or a local browser. See [context.md](context.md) for the
project scope and numbered implementation plan.

## Setup

Use Python 3.11 or newer. From the repository folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run

```bash
python main.py
```

If the virtual environment is not activated, use `.venv/bin/python main.py`.

In VS Code, select `.venv/bin/python` as the Python interpreter and use
**Run Python File in Terminal**. Code Runner may use system Python instead.

### Live browser

```bash
.venv/bin/python main.py --browser
```

Open http://127.0.0.1:8765. The browser streams the same Pygame rendering and
sends keyboard/mouse input to the same simulation. It does not need another
Python package. Use `--port 8766` if the default port is occupied. Ctrl+C stops
the local server. Running without `--browser` keeps the native Pygame window.

## Controls

- **W / Up:** accelerate forward; brake first if reversing.
- **S / Down:** accelerate in reverse; brake first if moving forward.
- **A / Left** and **D / Right:** steer the front wheels left/right.
- **Space:** brake to a stop.
- **R:** reset the truck to the map's starting pose, keeping the current parking spot.
- **Mode: Human / Mode: AI** button or **F2:** switch modes and reset the truck.
- **Enter** in AI mode: start searching; after a result, reset and start another AI attempt.
- **Space** in AI mode: pause/resume the search or driving.
- **Enter** after a human result: reset on the same map and parking spot.
- **Select map** button or **M:** open/close the map preview panel.
- **Escape:** close the map menu first; otherwise exit. The window's close button also exits.

Release the driving keys to coast to a stop. Release steering to gradually
straighten the wheels. Steering while stopped turns the wheels, not the truck
body. The simulation pauses when the window loses focus or the map menu is open.
The panel shows all nine maps as labeled previews, including their fixed bays, obstacles,
and starting trucks. Click a card or use arrow keys and Enter to select it. Close or
Escape dismisses the panel without changing maps.

## AI mode

1. Select a map with a parking zone.
2. Click **Mode: Human** to switch to **AI**, or press F2.
3. Press **Enter** to start.

The AI runs incremental weighted Hybrid A* search, yielding back to the interface
after small computation batches. Pale blue curves show explored movements; the
stronger blue curve shows the best current candidate. An **orange preview truck**
replays candidate controls while the search continues. It is a search preview,
not movement of the actual vehicle. The **blue truck** stays at the starting pose
until a complete route is found, then drives it in real time using the same
vehicle updates and collision checks as human mode. No poses are teleported.

Human throttle/steering input is disabled in AI mode. R, map selection,
and mode changes cancel the current AI attempt. Space pauses/resumes. The empty
map has no target, so AI mode asks you to select a parking map.

The initial planner uses 0.5 m position bins, 10-degree heading bins, and
speed/steering/direction bookkeeping. It tries one-second forward/reverse
movements with straight, left, or right steering, at up to 1.5 m/s. Motion
templates use the same 1/120-second truck updates. Search collision samples
are four ticks apart with a conservative 8 cm body margin; actual playback
checks every physics tick. The score favors distance and penalizes reversing,
direction changes, and steering. A weighted distance/heading heuristic speeds
up search; global optimality and completeness are not guaranteed.

Search stops after 20,000 expanded states or 40 seconds of active computation.
Failure to find a route within those limits is reported separately from a
collision and does not prove a map is impossible. Driving times and planning times are saved locally for comparing attempts.
Distance, maneuvers, and gear-change delays remain future work.

Planner reference: [Dolgov et al., Practical Search Techniques in Path Planning for Autonomous Driving](https://ai.stanford.edu/~ddolgov/papers/dolgov_gpp_stair08.pdf).

## Maps

The selector has three rows, with smaller 192 x 120 previews:

| Row | Maps | Contents |
| --- | --- | --- |
| Basic / open lots | Free practice, East bay, North bay | Empty pavement; the latter two have fixed bays at different positions/orientations |
| Buildings / shipping crates | Building courtyard, Warehouse aisle, Shipping yard | Fixed target bays among buildings and containers |
| Realistic parking lots | Retail lot entrance, Divided parking lot, Service loading dock | Parked cars, curbs/sidewalks, planted dividers, marked car spaces, and loading areas |

Pavement is dark charcoal, truck bays use white outlines without arrows, sidewalks
are concrete, islands have green interiors, and containers have rust-colored ribs.
Parked cars, buildings, crates, islands, and sidewalks are solid obstacles. Paint
and other markings are drivable. The origin remains at the map center.

Every bay is fixed in `maps.json`; the basic maps have varied predefined locations.
Resetting, reselecting, or restarting preserves the layout. The retail entrance
starts the truck near the left entrance; other maps start at the center. Human
and AI always share the same map-specific start. Thumbnails render the same map
geometry and obstacles as the full view.

`maps.json` stores world coordinates in metres, `heading_degrees`, optional
`start` poses, obstacle `kind` styles, and non-colliding `decorations`.

## Parking timers and saved comparisons

- Human time starts on the first forward/reverse input, then includes stopped
  time spent thinking or braking until success/failure.
- AI driving time starts when the actual blue truck begins control replay.
  Search/candidate animation does not count as driving. Active AI planning time
  has its own readout and is saved separately.
- Both driving clocks count simulation time at the same physics timestep. Map
  selection and loss of focus pause timing; Space also pauses AI. Initial waiting
  before driving/Enter is excluded.
- Finishing freezes and saves the time. Switching to AI keeps the latest successful
  Human time visible beside the fresh AI clock. After both succeed, the comparison
  reports the difference in driving time.
- Successes, failures, and started attempts abandoned by reset/map/mode changes or
  exit append to `runs/attempts.jsonl`. Records include a timestamp, full map and
  truck settings, result, driving seconds, active planning seconds, and their sum.
  This sum is not an end-to-end wall-clock measurement.
- Successful baselines reload on restart and are specific to the map layout,
  starting pose, and vehicle settings. Failed/aborted retries do not replace them.
  R resets the live clock and preserves saved results. Local result files are
  ignored by Git. An on-screen message reports an actual save error while keeping
  the timing in memory for the session.

## Success and failure

- **Green SUCCESS screen:** the entire truck body is inside the parking zone.
  All four corners are checked, including for rotated parking bays. No additional
  speed or heading requirement applies.
- **Red FAILED screen:** the truck hits a building/object or the map boundary.
- Either outcome immediately stops and freezes the current run. Driving and
  steering inputs cannot move the truck while the result is displayed.
- Press **Enter** to continue with a fresh attempt, or **R** to reset. Both
  return the truck to its starting pose and preserve the current map/target.
  In AI mode, Enter starts another search; R waits for Enter before starting.
  Select another map for a different target.

The empty map has no success target, but collisions with its boundary still fail.

## Map and motion

The map is 40 by 25 metres, displayed at 20 pixels per metre in a 960 by 720
window. The map uses dark pavement and white parking outlines, with no grid or coordinate labels.
Map controls, speed, direction, and steering appear above it; driving controls appear below it.
World coordinates start at the map's center, (0, 0); x increases right and y
increases up. The map spans x = -20 to +20 metres and y = -12.5 to +12.5 metres.
The display loop is capped at 60 FPS; physics runs in fixed 1/120-second steps.

The truck uses a simplified low-speed kinematic bicycle model, with dimensions
and limits defined in `TruckConfig` in `vehicle.py`. Position tracks the rear
axle midpoint. Most maps reset the **body center** to world (0, 0); the
retail entrance uses its map-defined starting pose.

| Setting | Default |
| --- | --- |
| Body length / width | 8 m / 2.5 m |
| Wheelbase / rear overhang | 4.5 m / 1.5 m |
| Maximum front-wheel steering | 35 degrees |
| Steering change rate | 45 degrees per second |
| Forward / reverse speed limit | 6 m/s / 3 m/s (21.6 / 10.8 km/h) |
| Acceleration | 1.5 m/s² |
| Brake deceleration | 3 m/s² |
| Coasting deceleration | 0.35 m/s² |

The rear axle's minimum turning radius is approximately 6.43 m. The body follows
turning arcs and reverses along the corresponding arc when backing up. These
are illustrative parameters, not calibration data from a specific truck. The
model omits tire slip, suspension, trailer articulation, and detailed drivetrain
physics. The front wheels are drawn with the same simplified steering angle.

Collision checks use the full rotated body at short movement intervals rather
than only the rear axle. A blocked movement returns to the last valid pose and
ends the run in failure. This is collision blocking, not an impact/bounce
simulation. Gear-change delays, distance, and maneuver logging remain future work.

Model reference: [MathWorks mobile robot kinematics equations](https://www.mathworks.com/help/robotics/ug/mobile-robot-kinematics-equations.html).

## Checks

```bash
.venv/bin/python -m unittest discover -s tests -v
```

All 56 tests pass. AI routes have been solved and replayed without collisions on
all eight parking maps.

Human/AI controls, an initial Hybrid A* planner, and route animation are now
implemented, together with saved Human/AI timing comparisons. Next: distance,
maneuver and gear-change recording, broader evaluation, and planner tuning.
