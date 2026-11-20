# Truck Parking Simulator

CS3346A, Group 38 - Bipon Roy and Ryan Bomon Irani.

A Python/Pygame simulator for comparing manual truck parking with an AI planner.
The current version supports driving a rigid truck across selectable parking maps with solid obstacles. See [context.md](context.md) for the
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

## Controls

- **W / Up:** accelerate forward; brake first if reversing.
- **S / Down:** accelerate in reverse; brake first if moving forward.
- **A / Left** and **D / Right:** steer the front wheels left/right.
- **Space:** brake to a stop.
- **R:** reset the truck to the map center, keeping the current parking spot.
- **Enter** after success/failure: start another attempt on the same map and parking spot.
- **Select map** button or **M:** open/close the map menu.
- **New spot** button: generate a new parking spot on a random-parking map and reset the truck.
- **Escape:** close the map menu first; otherwise exit. The window's close button also exits.

Release the driving keys to coast to a stop. Release steering to gradually
straighten the wheels. Steering while stopped turns the wheels, not the truck
body. The simulation pauses when the window loses focus or the map menu is open.
Click a menu row to select a map, or use Up/Down and Enter while the menu is open.

## Maps

| Choice | Contents |
| --- | --- |
| Empty map | No parking target or obstacles |
| Open lot - east parking | Fixed horizontal parking bay in the upper-right area |
| Open lot - north parking | Fixed vertical parking bay in the upper-left area |
| Courtyard - random parking | Two buildings and a randomized parking bay |
| Warehouses - random parking | Two long buildings and a randomized parking bay |
| Loading yard - random parking | Three rectangular objects and a randomized parking bay |

Parking bays have green outlines and an arrow indicating the intended heading.
Gray rectangles are solid buildings/objects. Changing maps resets the truck.
Random spots are generated when selecting a map or clicking **New spot**, and
stay unchanged while driving or pressing R. Generation rejects spots outside
the map, overlapping buildings, or too close to the starting truck. This checks
geometry; it does not guarantee a feasible driving route.

Map layouts are defined in `maps.json`, with world coordinates in metres and
`heading_degrees` for parking orientation. `environment.py` loads these files,
generates parking spots, and handles geometry/collisions. Each generated scenario
retains a seed in memory for reproducible checks; saved scenario export is future work.

## Success and failure

- **Green SUCCESS screen:** the entire truck body is inside the parking zone.
  All four corners are checked, including for rotated parking bays. No additional
  speed or heading requirement applies; the arrow is a visual guide.
- **Red FAILED screen:** the truck hits a building/object or the map boundary.
- Either outcome immediately stops and freezes the current run. Driving and
  steering inputs cannot move the truck while the result is displayed.
- Press **Enter** to continue with a fresh attempt, or **R** to reset. Both
  return the truck to its starting pose and preserve the current map/target.
  You can also select another map or use **New spot** for a different target.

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

Step 3 is complete using the requested full-containment parking rule. Next:
remaining scenario configuration work and manual-baseline performance recording.
