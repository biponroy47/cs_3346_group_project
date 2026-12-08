"""Map definitions, parking geometry, and obstacle checks in world metres."""

from dataclasses import dataclass
from functools import cached_property
import json
from math import ceil, cos, hypot, pi, radians, sin, tan
from pathlib import Path

from vehicle import Truck


MAP_WIDTH_M = 40
MAP_HEIGHT_M = 25
MAP_CATEGORIES = ("Basic with barriers", "Industrial", "Parking lot")


@dataclass(frozen=True)
class Rectangle:
    """A rectangle centered at (x, y), oriented along heading."""

    x: float
    y: float
    length: float
    width: float
    heading: float = 0.0
    kind: str = "building"

    def __post_init__(self):
        if self.length <= 0 or self.width <= 0:
            raise ValueError("Rectangle dimensions must be positive")

    def corners(self):
        c, s = cos(self.heading), sin(self.heading)
        return tuple(
            (self.x + x * c - y * s, self.y + x * s + y * c)
            for x, y in (
                (-self.length / 2, -self.width / 2),
                (self.length / 2, -self.width / 2),
                (self.length / 2, self.width / 2),
                (-self.length / 2, self.width / 2),
            )
        )

    def expanded(self, clearance):
        return Rectangle(self.x, self.y, self.length + 2 * clearance,
                         self.width + 2 * clearance, self.heading)

    def contains(self, point):
        """Include boundary contact, allowing only floating-point roundoff."""
        dx, dy = point[0] - self.x, point[1] - self.y
        forward = dx * cos(self.heading) + dy * sin(self.heading)
        left = -dx * sin(self.heading) + dy * cos(self.heading)
        return (abs(forward) <= self.length / 2 + 1e-9
                and abs(left) <= self.width / 2 + 1e-9)


def polygons_overlap(first, second):
    """Separating-axis check for convex polygons, including edge contact."""
    for polygon in (first, second):
        for index, point in enumerate(polygon):
            following = polygon[(index + 1) % len(polygon)]
            axis = (point[1] - following[1], following[0] - point[0])
            a = [x * axis[0] + y * axis[1] for x, y in first]
            b = [x * axis[0] + y * axis[1] for x, y in second]
            if max(a) < min(b) or max(b) < min(a):
                return False
    return True


def truck_footprint(truck):
    cfg = truck.config
    return tuple(
        truck.local_to_world(x, y)
        for x, y in (
            (-cfg.rear_overhang, -cfg.width / 2),
            (cfg.length - cfg.rear_overhang, -cfg.width / 2),
            (cfg.length - cfg.rear_overhang, cfg.width / 2),
            (-cfg.rear_overhang, cfg.width / 2),
        )
    )


@dataclass(frozen=True)
class MapDefinition:
    id: str
    name: str
    obstacles: tuple[Rectangle, ...]
    parking: Rectangle | None = None
    decorations: tuple[Rectangle, ...] = ()
    start: tuple[float, float, float] = (-2.5, 0.0, 0.0)
    category: str = "Basic with barriers"
    width: float = MAP_WIDTH_M
    height: float = MAP_HEIGHT_M
    difficulty: int = 1
    briefing: str = ""
    parking_entrance_heading: float | None = None

    def __post_init__(self):
        if self.width <= 0 or self.height <= 0:
            raise ValueError("Map dimensions must be positive")


def parking_barriers(spot, closed_end="front", clearance=0.4, thickness=0.4):
    """Three solid walls outside a bay, leaving exactly one short end open."""
    if closed_end not in ("front", "rear"):
        raise ValueError("closed_end must be front or rear")
    c, s = cos(spot.heading), sin(spot.heading)
    def wall(forward, left, length, width):
        return Rectangle(spot.x + forward*c - left*s, spot.y + forward*s + left*c,
                         length, width, spot.heading, "barrier")
    side = spot.width/2 + clearance + thickness/2
    end = spot.length/2 + clearance + thickness/2
    return (
        wall(0, side, spot.length + 2*(clearance+thickness), thickness),
        wall(0, -side, spot.length + 2*(clearance+thickness), thickness),
        wall(end if closed_end == "front" else -end, 0, thickness,
             spot.width + 2*(clearance+thickness)),
    )


@dataclass(frozen=True)
class Scenario:
    definition: MapDefinition
    parking: Rectangle | None

    @cached_property
    def obstacle_polygons(self):
        return tuple(obstacle.corners() for obstacle in self.definition.obstacles)

    def is_clear(self, polygon):
        if any(abs(x) > self.definition.width / 2 or abs(y) > self.definition.height / 2
               for x, y in polygon):
            return False
        return not any(polygons_overlap(polygon, obstacle)
                       for obstacle in self.obstacle_polygons)

    def is_parked(self, truck):
        """The user's success rule: the entire body must be in the bay.

        No additional heading or speed requirement; parking freezes the run.
        Checking all corners is sufficient for these convex rectangles.
        """
        return self.parking is not None and all(
            self.parking.contains(point) for point in truck_footprint(truck)
        )


def load_map_definitions(path=None):
    path = Path(path) if path else Path(__file__).with_name("maps.json")

    def rectangle(data):
        return Rectangle(data["x"], data["y"], data["length"], data["width"],
                         radians(data.get("heading_degrees", 0)), data.get("kind", "building"))

    definitions = []
    for data in json.loads(path.read_text()):
        category = data.get("category", MAP_CATEGORIES[0])
        if category not in MAP_CATEGORIES:
            raise ValueError(f"Unknown map category: {category}")
        parking = rectangle(data["parking"]) if data.get("parking") else None
        obstacles = tuple(rectangle(item) for item in data.get("obstacles", []))
        if data.get("bay_barriers"):
            if parking is None:
                raise ValueError("Bay barriers require a parking spot")
            obstacles += parking_barriers(parking, **data["bay_barriers"])
        barrier_settings = data.get("bay_barriers") or {}
        parking_entrance_heading = None
        if parking is not None and data.get("bay_barriers"):
            closed_end = barrier_settings.get("closed_end", "front")
            parking_entrance_heading = parking.heading + (pi if closed_end == "front" else 0.0)
        definitions.append(MapDefinition(
            id=data["id"],
            name=data["name"],
            obstacles=obstacles,
            parking=parking,
            decorations=tuple(rectangle(item) for item in data.get("decorations", [])),
            start=(data.get("start", {}).get("x", -2.5),
                   data.get("start", {}).get("y", 0.0),
                   radians(data.get("start", {}).get("heading_degrees", 0))),
            category=category,
            width=data.get("width", MAP_WIDTH_M),
            height=data.get("height", MAP_HEIGHT_M),
            difficulty=data.get("difficulty", 1),
            briefing=data.get("briefing", ""),
            parking_entrance_heading=parking_entrance_heading,
        ))
    return tuple(definitions)


def starting_truck(definition, truck_config=None):
    truck = Truck() if truck_config is None else Truck(truck_config)
    truck.x, truck.y, truck.heading = definition.start
    return truck


def create_scenario(definition, truck_config=None):
    """Load the map's fixed bay and validate its geometry and truck start."""
    truck = starting_truck(definition, truck_config)
    scenario = Scenario(definition, definition.parking)
    spawn = truck_footprint(truck)
    if not scenario.is_clear(spawn):
        raise ValueError(f"Truck start is obstructed in {definition.name}")
    if scenario.parking and (
        not scenario.is_clear(scenario.parking.corners())
        or polygons_overlap(scenario.parking.corners(), spawn)
    ):
        raise ValueError(f"Parking spot is obstructed in {definition.name}")
    return scenario


def advance_truck(truck, scenario, dt, throttle, steering, brake, *, logger=None):
    """Stop at obstacles/edges, rolling back to the last valid pose.

    Subdivide motion so even the farthest body corner moves at most about
    4 cm per collision sample with this bounded-speed kinematic model.
    """
    cfg = truck.config
    reach = hypot(max(cfg.rear_overhang, cfg.length - cfg.rear_overhang), cfg.width / 2)
    distance_bound = (abs(truck.speed) + cfg.acceleration * dt) * dt
    corner_motion_bound = distance_bound * (1 + reach * tan(cfg.max_steering) / cfg.wheelbase)
    substeps = max(1, ceil(corner_motion_bound / 0.04))
    if logger is not None:
        logger.every("environment_motion", 1200, "environment.motion_check",
                     substeps=substeps, throttle=throttle, steering=steering,
                     brake=brake, dt=dt)
    for _ in range(substeps):
        previous = truck.x, truck.y, truck.heading
        truck.update(dt / substeps, throttle, steering, brake)
        if not scenario.is_clear(truck_footprint(truck)):
            if logger is not None:
                logger.event("environment.motion_blocked", pose=(truck.x, truck.y, truck.heading),
                             throttle=throttle, steering=steering, substeps=substeps)
            truck.x, truck.y, truck.heading = previous
            truck.speed = 0.0
            return True
    return False
