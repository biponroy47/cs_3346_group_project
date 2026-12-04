"""Incremental weighted Hybrid A* using the simulator's truck motion model.

Continuous vehicle states are retained inside discretized search bins.
Reference: https://ai.stanford.edu/~ddolgov/papers/dolgov_gpp_stair08.pdf
This bounded, weighted search does not claim optimality or completeness.
"""

from collections import deque
from dataclasses import dataclass
import heapq
from math import atan2, cos, hypot, pi, sin, ceil, floor, sqrt
from time import perf_counter

from vehicle import Truck


SIMULATION_DT = 1 / 120


class GoalGuide:
    """Obstacle-aware 2D guidance; actual truck rollouts still check full geometry."""

    def __init__(self, scenario, config):
        self.distances = {}
        self.bounds = (ceil(-scenario.definition.width/2), floor(scenario.definition.width/2),
                       ceil(-scenario.definition.height/2), floor(scenario.definition.height/2))
        margin = config.width/2 + 0.3
        # Cache each obstacle's local transform for occupancy sampling.
        obstacles = [(r.x, r.y, cos(r.heading), sin(r.heading), r.length/2+margin, r.width/2+margin)
                     for r in scenario.definition.obstacles]
        xmin, xmax, ymin, ymax = self.bounds
        blocked = set()
        for x in range(xmin, xmax+1):
            for y in range(ymin, ymax+1):
                if (abs(x) > scenario.definition.width/2-margin
                        or abs(y) > scenario.definition.height/2-margin
                        or any(abs((x-ox)*c+(y-oy)*s) <= length
                               and abs(-(x-ox)*s+(y-oy)*c) <= width
                               for ox,oy,c,s,length,width in obstacles)):
                    blocked.add((x,y))
        goal = (round(scenario.parking.x), round(scenario.parking.y))
        self.distances[goal] = 0.0
        queue = [(0.0, *goal)]
        while queue:
            cost, x, y = heapq.heappop(queue)
            if cost != self.distances[(x,y)]:
                continue
            for dx,dy in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)):
                nx,ny = x+dx,y+dy
                if not (xmin <= nx <= xmax and ymin <= ny <= ymax) or (nx,ny) in blocked:
                    continue
                if dx and dy and ((x+dx,y) in blocked or (x,y+dy) in blocked):
                    continue
                following = cost + (sqrt(2) if dx and dy else 1.0)
                if following < self.distances.get((nx,ny), float('inf')):
                    self.distances[(nx,ny)] = following
                    heapq.heappush(queue, (following,nx,ny))

    def distance(self, x, y, fallback):
        # Neighbor interpolation lets a valid continuous pose border a blocked grid cell.
        gx,gy = round(x),round(y)
        values = [self.distances[(gx+dx,gy+dy)] + hypot(x-gx-dx,y-gy-dy)
                  for dx in (-1,0,1) for dy in (-1,0,1) if (gx+dx,gy+dy) in self.distances]
        return max(fallback, min(values)) if values else fallback+15.0


def snapshot(truck):
    return (truck.x, truck.y, truck.heading, truck.speed, truck.steering)


def restore(truck, state):
    truck.x, truck.y, truck.heading, truck.speed, truck.steering = state


def copy_truck(truck):
    result = Truck(truck.config)
    restore(result, snapshot(truck))
    return result


@dataclass(frozen=True)
class DrivingAction:
    throttle: float
    steering: float
    ticks: int
    steering_ticks: int | None = None


@dataclass
class SearchNode:
    state: tuple
    cost: float
    parent: int | None
    action: DrivingAction | None
    gear: int
    points: tuple = ()


class ActionPlayer:
    """Replay controls one physics tick at a time, without teleporting poses."""

    def __init__(self, actions):
        self.actions = tuple(actions)
        self.index = 0
        self.tick = 0

    def next_control(self):
        if self.index >= len(self.actions):
            return None
        action = self.actions[self.index]
        self.tick += 1
        steering = action.steering
        if action.steering_ticks is not None and self.tick > action.steering_ticks:
            steering = 0.0
        if self.tick >= action.ticks:
            self.index += 1
            self.tick = 0
        return action.throttle, steering


class HybridAStar:
    defer_goal_completion = False

    def action_duration(self, steering):
        return 120

    def __init__(self, truck, scenario, *, max_nodes=20000, max_seconds=40.0):
        if scenario.parking is None:
            raise ValueError("Choose a map with a parking zone")
        self.start = copy_truck(truck)
        self.scenario = scenario
        self.config = truck.config
        self.max_nodes = max_nodes
        self.max_seconds = max_seconds
        self.status = "searching"
        self.message = ""
        self.expanded = 0
        self.compute_seconds = 0.0
        self.guide = None
        self.actions = []
        self.new_edges = deque(maxlen=2000)
        self.rejected_poses = deque()
        self.nodes = [SearchNode(snapshot(truck), 0.0, None, None, 0)]
        self.best_index = 0
        self.best_heuristic = self.heuristic(self.nodes[0].state)
        self.frontier = [(self.best_heuristic, 0)]
        self.best_cost = {self.state_key(self.nodes[0].state, 0): 0.0}
        self.motion_cache = {}
        self.scratch = Truck(self.config)

    def state_key(self, state, gear):
        x, y, heading, speed, steering = state
        return (round(x / 0.5), round(y / 0.5),
                round((heading % (2 * pi)) / (pi / 18)) % 36,
                round(speed / 0.375), round(steering / self.config.max_steering), gear)

    def heuristic(self, state):
        x, y, heading, _, _ = state
        offset = self.config.length / 2 - self.config.rear_overhang
        center_x, center_y = x + offset * cos(heading), y + offset * sin(heading)
        spot = self.scenario.parking
        # Either heading along the bay can satisfy the user's containment rule.
        angle = abs((heading - spot.heading + pi / 2) % pi - pi / 2)
        distance = hypot(center_x - spot.x, center_y - spot.y)
        route_distance = self.guide.distance(center_x, center_y, distance) if self.guide else distance
        return route_distance + 8.0 * max(0.0, 1-distance/20) * max(0.0, angle-0.1)

    def priority(self, cost, state):
        return cost + 2.5 * self.heuristic(state)

    def path_to(self, index=None):
        index = self.best_index if index is None else index
        actions = []
        while self.nodes[index].parent is not None:
            node = self.nodes[index]
            actions.append(node.action)
            index = node.parent
        return list(reversed(actions))

    def path_points(self, index=None):
        index = self.best_index if index is None else index
        segments = []
        while index is not None:
            node = self.nodes[index]
            segments.append(node.points or (node.state[:2],))
            index = node.parent
        return [point for segment in reversed(segments) for point in segment]

    def _template(self, state, gear, steering):
        key = (round(state[3], 8), round(state[4], 8), gear, steering)
        if key not in self.motion_cache:
            truck = Truck(self.config)
            truck.x = truck.y = truck.heading = 0.0
            truck.speed, truck.steering = state[3:]
            limit = self.config.max_forward_speed if gear > 0 else self.config.max_reverse_speed
            throttle = gear * min(1.5, limit) / limit
            samples = []
            distance = 0.0
            for tick in range(1, self.action_duration(steering) + 1):
                old_speed = truck.speed
                truck.update(SIMULATION_DT, throttle, steering)
                distance += abs((old_speed + truck.speed) * 0.5 * SIMULATION_DT)
                if tick % 4 == 0:
                    samples.append((tick, snapshot(truck), distance))
            self.motion_cache[key] = throttle, tuple(samples)
        return self.motion_cache[key]

    def _expand_action(self, node, gear, steering):
        throttle, samples = self._template(node.state, gear, steering)
        x, y, heading, _, _ = node.state
        c, s = cos(heading), sin(heading)
        points = [(x, y)]
        for tick, local, distance in samples:
            lx, ly, lh, speed, wheel_angle = local
            world = (x + lx * c - ly * s, y + lx * s + ly * c,
                     atan2(sin(heading + lh), cos(heading + lh)), speed, wheel_angle)
            restore(self.scratch, world)
            # Conservative 8 cm margin compensates for 1/30-second search
            # collision sampling. Actual driving rechecks every physics tick.
            cfg = self.config
            footprint = tuple(self.scratch.local_to_world(px, py) for px, py in (
                (-cfg.rear_overhang - 0.08, -cfg.width / 2 - 0.08),
                (cfg.length - cfg.rear_overhang + 0.08, -cfg.width / 2 - 0.08),
                (cfg.length - cfg.rear_overhang + 0.08, cfg.width / 2 + 0.08),
                (-cfg.rear_overhang - 0.08, cfg.width / 2 + 0.08),
            ))
            if not self.scenario.is_clear(footprint):
                self.rejected_poses.append(world)
                return None
            points.append(world[:2])
            parked = self.scenario.is_parked(self.scratch)
            if parked or tick == self.action_duration(steering):
                cost = max(0.05, distance) * (1.1 if gear < 0 else 1.0)
                cost += 2.0 if node.gear and gear != node.gear else 0.0
                cost += 0.05 * abs(steering)
                return world, DrivingAction(throttle, steering, tick), cost, points, parked
        return None

    def step(self, budget_seconds=0.008):
        """Do a small amount of search, then return control to the UI."""
        if self.status != "searching":
            return
        started = perf_counter()
        deadline = started + budget_seconds
        try:
            if self.guide is None:
                self.guide = GoalGuide(self.scenario, self.config)
                self.best_heuristic = self.heuristic(self.nodes[0].state)
                self.frontier = [(self.priority(0.0, self.nodes[0].state), 0)]
            while self.frontier and perf_counter() < deadline:
                if self.expanded >= self.max_nodes or self.compute_seconds + perf_counter() - started >= self.max_seconds:
                    self.status = "failed"
                    self.message = "Search limit reached. Try another spot or reset."
                    return
                _, index = heapq.heappop(self.frontier)
                node = self.nodes[index]
                if node.cost > self.best_cost.get(self.state_key(node.state, node.gear), float("inf")) + 1e-9:
                    continue
                self.expanded += 1
                restore(self.scratch, node.state)
                if self.scenario.is_parked(self.scratch):
                    self.actions = self.path_to(index)
                    self.best_index = index
                    self.status = "found"
                    return
                for gear in (1, -1):
                    for steering in (0, 1, -1):
                        rollout = self._expand_action(node, gear, steering)
                        if rollout is None:
                            continue
                        state, action, added_cost, points, parked = rollout
                        key = self.state_key(state, gear)
                        cost = node.cost + added_cost
                        if cost >= self.best_cost.get(key, float("inf")):
                            continue
                        self.best_cost[key] = cost
                        child_index = len(self.nodes)
                        self.nodes.append(SearchNode(state, cost, index, action, gear, tuple(points)))
                        self.new_edges.append(points)
                        h = self.heuristic(state)
                        if h < self.best_heuristic:
                            self.best_heuristic = h
                            self.best_index = child_index
                        if parked and not self.defer_goal_completion:
                            self.best_index = child_index
                            self.actions = self.path_to(child_index)
                            self.status = "found"
                            return
                        heapq.heappush(self.frontier, (self.priority(cost, state), child_index))
            if not self.frontier:
                self.status = "failed"
                self.message = "No route found in the search grid. Try another spot."
        finally:
            self.compute_seconds += perf_counter() - started


class UniformCostSearch(HybridAStar):
    """Uniform-cost search using nonnegative maneuver costs.

    A reward is represented as a reduction in a positive edge cost: UCS needs
    nonnegative edges for its first-goal-is-cheapest guarantee. Each steering
    action has a modest cost so routes favor fewer, deliberate turns.
    """

    defer_goal_completion = True

    def action_duration(self, steering):
        # Leave enough time for the wheel to reach the selected angle and
        # return to center before the next planned maneuver.
        return 192 if steering else 120

    def priority(self, cost, state):
        return cost

    def _template(self, state, gear, steering):
        key = ("ucs", round(state[3], 8), round(state[4], 8), gear, steering)
        if key not in self.motion_cache:
            truck = Truck(self.config)
            truck.x = truck.y = truck.heading = 0.0
            truck.speed, truck.steering = state[3:]
            limit = self.config.max_forward_speed if gear > 0 else self.config.max_reverse_speed
            target_speed = (min(1.8, limit) if steering else limit)
            throttle = gear * target_speed / limit
            steering_ticks = 90 if steering else 120
            samples = []
            distance = 0.0
            for tick in range(1, self.action_duration(steering) + 1):
                old_speed = truck.speed
                # Apply a brief steering pulse, then let the front wheels
                # return to center instead of holding lock for the whole arc.
                truck.update(SIMULATION_DT, throttle, steering if tick <= steering_ticks else 0)
                distance += abs((old_speed + truck.speed) * 0.5 * SIMULATION_DT)
                if tick % 4 == 0:
                    samples.append((tick, snapshot(truck), distance))
            self.motion_cache[key] = throttle, tuple(samples)
        return self.motion_cache[key]

    def _expand_action(self, node, gear, steering):
        rollout = super()._expand_action(node, gear, steering)
        if rollout is None:
            return None
        state, action, added_cost, points, parked = rollout
        # Keep the UCS cost positive while making an unnecessary steering
        # maneuver less attractive than continuing straight.
        added_cost += 0.45 if steering else 0.0
        if steering:
            action = DrivingAction(action.throttle, action.steering, action.ticks, 90)
        return state, action, added_cost, points, parked
