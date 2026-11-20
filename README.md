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
- **R:** reset the truck to the map center, keeping the current parking spot.
- **Mode: Human / Mode: AI** button or **F2:** switch modes and reset the truck.
- **Enter** in AI mode: start searching; after a result, reset and start another AI attempt.
- **Space** in AI mode: pause/resume the search or driving.
- **Enter** after a human result: reset on the same map and parking spot.
- **Select map** button or **M:** open/close the map preview panel.
- **Escape:** close the map menu first; otherwise exit. The window's close button also exits.

Release the driving keys to coast to a stop. Release steering to gradually
straighten the wheels. Steering while stopped turns the wheels, not the truck
body. The simulation pauses when the window loses focus or the map menu is open.
The panel shows all six maps as labeled previews, including their fixed bays, obstacles,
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
collision and does not prove a map is impossible. Performance recording/export
for comparing human and AI attempts is still future work.

Planner reference: [Dolgov et al., Practical Search Techniques in Path Planning for Autonomous Driving](https://ai.stanford.edu/~ddolgov/papers/dolgov_gpp_stair08.pdf).

## Maps

| Choice | Contents |
| --- | --- |
| Empty map | No parking target or obstacles |
| Open lot - east parking | Fixed horizontal parking bay in the upper-right area |
| Open lot - north parking | Fixed vertical parking bay in the upper-left area |
| Courtyard | Two buildings and a fixed bay at (-10, -9) |
| Warehouses | Two long buildings and a fixed bay at (3, 5) |
| Loading yard | Three rectangular objects and a fixed bay at (-11, 0) |

Parking bays have green outlines and an arrow indicating the intended heading.
Gray rectangles are solid buildings/objects. Changing maps resets the truck.
All parking bays are fixed in `maps.json`. Resetting, switching maps, and restarting
the app preserve each map's parking position and orientation. The empty map has
no parking bay. Previews use the same map data and drawing code as the active map.

Map layouts use world coordinates in metres and `heading_degrees` for parking
orientation. `environment.py` loads the fixed bays, validates starts and parking
geometry, and handles collisions.

## Success and failure

- **Green SUCCESS screen:** the entire truck body is inside the parking zone.
  All four corners are checked, including for rotated parking bays. No additional
  speed or heading requirement applies; the arrow is a visual guide.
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
window. The map stays white with a thin gray border and no grid or coordinate labels.
Map controls, speed, direction, and steering appear above it; driving controls appear below it.
World coordinates start at the map's center, (0, 0); x increases right and y
increases up. The map spans x = -20 to +20 metres and y = -12.5 to +12.5 metres.
The display loop is capped at 60 FPS; physics runs in fixed 1/120-second steps.

The truck uses a simplified low-speed kinematic bicycle model, with dimensions
and limits defined in `TruckConfig` in `vehicle.py`. Position tracks the rear
axle midpoint; resetting places the **body center** at world (0, 0).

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
simulation. Gear-change delays and evaluation logging are still future work.

Model reference: [MathWorks mobile robot kinematics equations](https://www.mathworks.com/help/robotics/ug/mobile-robot-kinematics-equations.html).

## Checks

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Human/AI controls, an initial Hybrid A* planner, and route animation are now
implemented. Next: performance recording, broader scenario testing, and tuning.
