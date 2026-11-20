"""Map definitions, parking geometry, and obstacle checks in world metres."""

from dataclasses import dataclass
import json
from math import ceil, cos, hypot, pi, radians, sin, tan
from pathlib import Path
import random

from vehicle import Truck


MAP_WIDTH_M = 40
MAP_HEIGHT_M = 25


@dataclass(frozen=True)
class Rectangle:
    """A rectangle centered at (x, y), oriented along heading."""

    x: float
    y: float
    length: float
    width: float
    heading: float = 0.0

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
    random_parking: bool = False


@dataclass(frozen=True)
class Scenario:
    definition: MapDefinition
    parking: Rectangle | None
    seed: int | None = None

    def is_clear(self, polygon):
        if any(abs(x) > MAP_WIDTH_M / 2 or abs(y) > MAP_HEIGHT_M / 2
               for x, y in polygon):
            return False
        return not any(polygons_overlap(polygon, obstacle.corners())
                       for obstacle in self.definition.obstacles)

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
                         radians(data.get("heading_degrees", 0)))

    definitions = []
    for data in json.loads(path.read_text()):
        definitions.append(MapDefinition(
            id=data["id"],
            name=data["name"],
            obstacles=tuple(rectangle(item) for item in data.get("obstacles", [])),
            parking=rectangle(data["parking"]) if data.get("parking") else None,
            random_parking=data.get("random_parking", False),
        ))
    return tuple(definitions)


def create_scenario(definition, truck_config=None, seed=None):
    """Choose one free parking spot; never regenerate during rendering/reset.

    Reject spots near the starting truck, inside objects, or outside the map.
    This checks geometry, not whether a driving route exists.
    """
    truck = Truck() if truck_config is None else Truck(truck_config)
    scenario = Scenario(definition, definition.parking)
    spawn = truck_footprint(truck)
    if not scenario.is_clear(spawn):
        raise ValueError(f"Truck start is obstructed in {definition.name}")
    if not definition.random_parking:
        if scenario.parking and (
            not scenario.is_clear(scenario.parking.corners())
            or polygons_overlap(scenario.parking.corners(), spawn)
        ):
            raise ValueError(f"Parking spot is obstructed in {definition.name}")
        return scenario

    seed = seed if seed is not None else random.SystemRandom().randrange(2**32)
    rng = random.Random(seed)
    for _ in range(1000):
        spot = Rectangle(
            rng.uniform(-MAP_WIDTH_M / 2, MAP_WIDTH_M / 2),
            rng.uniform(-MAP_HEIGHT_M / 2, MAP_HEIGHT_M / 2),
            truck.config.length + 2, truck.config.width + 1.5,
            rng.choice((0, pi / 2, pi, -pi / 2)),
        )
        clearance = spot.expanded(0.75).corners()
        if scenario.is_clear(clearance) and not polygons_overlap(clearance, spawn):
            return Scenario(definition, spot, seed)
    raise ValueError(f"No free parking spot found in {definition.name}")


def advance_truck(truck, scenario, dt, throttle, steering, brake):
    """Stop at obstacles/edges, rolling back to the last valid pose.

    Subdivide motion so even the farthest body corner moves at most about
    4 cm per collision sample with this bounded-speed kinematic model.
    """
    cfg = truck.config
    reach = hypot(max(cfg.rear_overhang, cfg.length - cfg.rear_overhang), cfg.width / 2)
    distance_bound = (abs(truck.speed) + cfg.acceleration * dt) * dt
    corner_motion_bound = distance_bound * (1 + reach * tan(cfg.max_steering) / cfg.wheelbase)
    substeps = max(1, ceil(corner_motion_bound / 0.04))
    for _ in range(substeps):
        previous = truck.x, truck.y, truck.heading
        truck.update(dt / substeps, throttle, steering, brake)
        if not scenario.is_clear(truck_footprint(truck)):
            truck.x, truck.y, truck.heading = previous
            truck.speed = 0.0
            return True
    return False
