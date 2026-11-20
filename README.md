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

- **W:** accelerate forward; brake first if reversing.
- **S:** accelerate in reverse; brake first if moving forward.
- **A** and **D:** steer the front wheels left/right.
- **Space:** brake to a stop.
- **R:** reset the truck to the map's starting pose, keeping the current parking spot.
- **Shift:** cycle Human / AI once per press. Both options stay visible as a toggle; click either option to select it. Switching modes resets the run. F2 remains an alias.
- **Enter** in AI mode: start when ready; after a result, reset the truck and timer and wait. Press Enter again to start a new search.
- **Space** in AI mode: pause/resume the search or driving.
- **Enter** after a human result: reset on the same map and parking spot.
- **Left / Right arrows** or **< / >** buttons: browse category pages with wrapping, preserving the active run.
- **Map thumbnails:** click to activate a map; the selected card is highlighted green.
- **H** after a result: show/hide the result window without resetting the run.
- **Up / Down:** select the previous/next map on the visible page, wrapping within that category. Selecting a different map resets the run.
- **Escape:** exit. The window's close button also exits.

Release the driving keys to coast to a stop. Release steering to gradually
straighten the wheels. Steering while stopped turns the wheels, not the truck
body. The simulation pauses when the window loses focus. The right-hand carousel
shows one map category at a time, with 128 x 80 previews and saved best times.
Browsing pages preserves the current run. Selecting a map loads it immediately.
Click a category tab or the category arrows to browse. The active category is
green and its page number is shown above the cards. Use the mouse wheel, drag
the vertical scrollbar, or click its track to reveal more maps. Scrolling does
not select a map or reset an attempt. A keyboard diagram along the bottom shows
the driving, navigation, mode, pause/brake, reset, result, and exit shortcuts.
The native window and browser share the refreshed panel layout and system fonts.

## AI mode

1. Select a map with a parking zone.
2. Click **AI** on the toggle, or press Shift to switch modes.
3. Press **Enter** to start.

The AI runs incremental weighted Hybrid A* search, yielding back to the interface
after small computation batches. Pale blue curves show explored movements; the
stronger blue curve shows the best current candidate. An **orange preview truck**
replays candidate controls while searching. Orange silhouettes retain each computed
candidate endpoint, rejected collision pose, and finished/colliding preview pose.
Older orange positions fade as new planning batches add routes. A faint permanent
layer (about 8% opacity) keeps the oldest positions visible; recent positions start
near 50% and fade with subsequent batches. The latest returned route and moving
preview are brightest (about 82%). When a solution is found, its route stays bright
through driving and after the outcome. Rendering, pausing, or waiting after a result
does not keep fading the scene. Resetting, changing maps, or switching modes clears
all route layers. The actual blue truck is fully opaque and drawn on top.

The blue truck stays at the starting pose until a complete route is found, then
drives using the same vehicle updates/collision checks as human mode. Previews
are separate from executed driving and do not affect timing or physical collisions.
Both modes show the green SUCCESS / red FAILED window with timing and retry
controls. Click Close or press H to inspect the saved route history without
resetting; H reopens the window. Enter and R reset and wait for another Enter
to start AI.

Human throttle/steering input is disabled in AI mode. R, map selection,
and mode changes cancel the current AI attempt. Space pauses/resumes. The empty
custom scenarios without targets cannot start AI; every supplied map has a walled target.

The initial planner uses 0.5 m position bins, 10-degree heading bins, and
speed/steering/direction bookkeeping. It tries one-second forward/reverse
movements with straight, left, or right steering, at up to 1.5 m/s. Motion
templates use the same 1/120-second truck updates. Search collision samples
are four ticks apart with a conservative 8 cm body margin; actual playback
checks every physics tick. The score favors distance and penalizes reversing,
direction changes, and steering. A weighted distance/heading heuristic speeds
up search; global optimality and completeness are not guaranteed.

The search also builds an obstacle-aware 1 m guidance grid from the selected map's
actual bounds, with a width-based obstacle margin. This guides candidates around
closed bay walls and long partitions; heading alignment gets more weight near the
goal. Actual rollouts and playback still check the full rotated truck footprint.
Guidance setup is counted in active planning time. The grid is only guidance and
does not guarantee that every suggested corridor is driveable by the truck.

Search stops after 20,000 expanded states or 40 seconds of active computation.
Failure to find a route within those limits is reported separately from a
collision and does not prove a map is impossible. Driving times and planning times are saved locally for comparing attempts.
Distance, maneuvers, and gear-change delays remain future work.

Planner reference: [Dolgov et al., Practical Search Techniques in Path Planning for Autonomous Driving](https://ai.stanford.edu/~ddolgov/papers/dolgov_gpp_stair08.pdf).

## Maps

The open **Basic** category and free-practice maps have been removed. Every map
now has a fixed parking bay enclosed along both long sides and one short side.
The remaining three pages each contain six levels:

| Category | Levels | World size progression | Examples |
| --- | --- | --- | --- |
| Basic with barriers | 1-6 | 40 x 28 to 76 x 50 m | Straight approach, reverse bay, northbound entry, offset bay, corner yard, alternating gates |
| Industrial | 1-6 | 44 x 30 to 100 x 70 m | Receiving entrance, dispatch reverse dock, warehouse transfer, distribution yard, cross-dock campus, freight terminal |
| Parking lot | 1-6 | 44 x 30 to 100 x 66 m | Retail entrance, side delivery, island turnaround, shopping centre, divided multi-lot, terminal access roads |

Later levels have larger driving areas and more objects, roads, walls, cars,
warehouses, and dividers. Every layout has an explicit realistic starting pose,
such as an access-road entrance, receiving apron, dispatch lane, or another
warehouse zone. The header shows the active scenario name and description; map cards show dimensions,
and previews show the same starting pose and full layout.

Left/Right browses categories without interrupting the active attempt. Up/Down
selects maps within a category and automatically scrolls the list; the mouse wheel
over the sidebar browses the six examples. Four cards are visible at once. Each
card shows its level, dimensions, and saved best Human/AI driving times. Clicking
a different map loads it and resets the run. All targets remain fixed.

World size, geometry, and starts are part of the comparison key. Earlier records
remain on disk, while redesigned layouts get separate best times.

Pavement is dark charcoal, truck bays use white outlines without arrows, sidewalks
are concrete, islands have green interiors, and containers have rust-colored ribs.
Parked cars, buildings, crates, islands, and sidewalks are solid obstacles. Paint
and other markings are drivable. The origin remains at the map center.

Every bay is fixed in `maps.json`. The JSON includes `width`, `height`, `difficulty`,
`briefing`, explicit `start`, `category`, styled solid `obstacles`, drivable
`decorations`, and mandatory `bay_barriers` settings for these authored layouts.
`parking_barriers()` generates the three walls with 0.4 m clearance and thickness.
Human and AI always share identical starts and layouts.

## Parking timers and saved comparisons

- Human time starts on the first forward/reverse input, then includes stopped
  time spent thinking or braking until success/failure.
- AI driving time starts when the actual blue truck begins control replay.
  Search/candidate animation does not count as driving. Active AI planning time
  has its own readout and is saved separately.
- Both driving clocks count simulation time at the same physics timestep. Loss of focus pauses timing; Space also pauses AI. Map selection resets the
  attempt and records a started unfinished run as aborted. Initial waiting
  before driving/Enter is excluded.
- Finishing freezes and saves the time. Switching to AI keeps the latest successful
  Human time visible beside the fresh AI clock. After both succeed, the comparison
  reports the difference in driving time.
- Successes, failures, and started attempts abandoned by reset/map/mode changes or
  exit append to `runs/attempts.jsonl`. Records include a timestamp, full map and
  truck settings, result, driving seconds, active planning seconds, and their sum.
  This sum is not an end-to-end wall-clock measurement.
- The sidebar shows each map's fastest successful Human and AI driving times
  across saved sessions. The lower comparison area still shows the latest successful
  attempt, while the sidebar keeps the all-time best.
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
  In AI mode, Enter after a result resets and waits; another Enter starts searching.
  R also resets and waits.
  Select another map for a different target.

All supplied maps have parking targets; touching their world boundary still fails.

## Map and motion

The window is 1220 by 740 pixels. Maps have independent world dimensions, up to
100 x 70 metres. A uniform scale fits the entire map inside the 800 x 500 map
viewport without stretching. Previews fit the same bounds. World (0, 0) remains
at each map's center, x increases right, y increases up, and collisions use the
selected map's actual bounds. Truck dimensions and physics stay in metres as
maps grow; larger scenes show a proportionally smaller truck. Simulation uses
fixed 1/120-second steps and rendering is capped at 60 FPS.

The truck uses a simplified low-speed kinematic bicycle model, with dimensions
and limits defined in `TruckConfig` in `vehicle.py`. Position tracks the rear
axle midpoint. Every map resets the rear axle to its own `start` pose and heading.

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

All 82 tests pass. AI routes have been solved and replayed without collisions on
all 18 parking maps.

## Next steps

1. Record distance, gear changes, and maneuvers; add the same gear-change delay
   to manual driving, AI planning, and replay.
2. Version evaluation records, save planner parameters/failure reasons, and add
   attempt history plus CSV export.
3. Benchmark all maps and additional truck configurations, then collect matching
   Human trials and report success rates, driving metrics, and planning time.
4. Use the results to tune the planner and prepare reproducible demos/report.

Human controls allow higher speeds than the current AI primitive target; evaluation
must disclose this and include a matched-speed comparison before making speed claims.
Optional improvements include route-layer controls/replay, zoom/pan for large maps,
truck presets, and UI scaling/accessibility. See [context.md](context.md#prioritized-next-steps)
for the detailed roadmap, acceptance criteria, suggestions, and current limitations.
These items are planned; the current build records timing rather than the full metrics set.
