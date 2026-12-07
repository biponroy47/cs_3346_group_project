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
UCS_MIN_EDGE_COST = 1e-6
UCS_DISTANCE_PROGRESS_WEIGHT = 1.2
UCS_ORIENTATION_REWARD_WEIGHT = 1.5
UCS_ENTRANCE_ANGLE_REWARD_WEIGHT = 1.5
UCS_GOAL_REWARD = 1_000_000.0
UCS_STEERING_ACTION_COST = 1.0
UCS_GEAR_SWITCH_DISTANCE_WEIGHT = 2.0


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

    def gear_switch_cost(self, node, gear):
        return 2.0 if node.gear and gear != node.gear else 0.0

    def action_duration(self, steering):
        return 120

    def __init__(self, truck, scenario, *, max_nodes=20000, max_seconds=None):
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
        self.pruned_actions = 0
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
        euclidean_distance = hypot(center_x - spot.x, center_y - spot.y)
        # Prefer the obstacle-aware route field when it is available; fall back
        # to straight-line distance before guide initialization or if it has no
        # nearby reachable cells.
        distance = (self.guide.distance(center_x, center_y, euclidean_distance)
                    if self.guide is not None else euclidean_distance)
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
                cost += self.gear_switch_cost(node, gear)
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
                if (self.expanded >= self.max_nodes or
                        (self.max_seconds is not None and
                         self.compute_seconds + perf_counter() - started >= self.max_seconds)):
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
                if getattr(self, "prune_actions", False):
                    candidates = [
                        (gear, steering, self._expand_action(node, gear, steering))
                        for gear in (1, -1) for steering in (0, 1, -1)
                    ]
                    candidates = self.prune_action_candidates(node, candidates)
                else:
                    # Keep the original lazy expansion order and early goal
                    # behavior for Greedy A*.
                    candidates = (
                        (gear, steering, self._expand_action(node, gear, steering))
                        for gear in (1, -1) for steering in (0, 1, -1)
                    )
                for gear, steering, rollout in candidates:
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
    prune_actions = True

    def action_duration(self, steering):
        # Leave enough time for the wheel to reach the selected angle and
        # return to center before the next planned maneuver.
        return 192 if steering else 120

    def priority(self, cost, state):
        return cost

    def gear_switch_cost(self, node, gear):
        if not node.gear or gear == node.gear:
            return 0.0
        distance_to_bay = self.goal_metrics(node.state)[0]
        return UCS_GEAR_SWITCH_DISTANCE_WEIGHT * distance_to_bay

    def progress_score(self, state):
        """Lower is better; combines route distance with both alignment terms."""
        distance, heading_alignment, entrance_alignment = self.goal_metrics(state)
        return (UCS_DISTANCE_PROGRESS_WEIGHT * distance
                - UCS_ORIENTATION_REWARD_WEIGHT * heading_alignment
                - UCS_ENTRANCE_ANGLE_REWARD_WEIGHT * entrance_alignment)

    def prune_action_candidates(self, node, candidates):
        """Drop dominated steering choices while retaining a fallback move.

        A steering rollout is removed only when the same-gear straight rollout
        is no worse in route distance, bay heading, entrance side, and edge cost.
        If every remaining valid child regresses on the combined progress score,
        keep the least-regressive one so UCS cannot stall at a local minimum.
        """
        valid = [item for item in candidates if item[2] is not None]
        if not valid:
            return candidates
        metrics = {(item[0], item[1]): self.goal_metrics(item[2][0]) for item in valid}
        removed = set()
        for gear, steering, rollout in valid:
            if steering == 0 or rollout[4]:
                continue
            distance, alignment, entrance = metrics[(gear, steering)]
            for straight_gear, straight_steering, straight_rollout in valid:
                if straight_gear != gear or straight_steering != 0 or straight_rollout[4]:
                    continue
                straight_distance, straight_alignment, straight_entrance = metrics[
                    (straight_gear, straight_steering)
                ]
                no_worse = (
                    straight_distance <= distance + 0.05
                    and straight_alignment >= alignment - 0.03
                    and straight_entrance >= entrance - 0.03
                    and straight_rollout[2] <= rollout[2] + 1e-9
                )
                if no_worse:
                    removed.add((gear, steering))
                    break

        kept = [item for item in candidates
                if item[2] is None or (item[0], item[1]) not in removed]
        # If every valid action fails to improve the goal-progress score,
        # retain only the best fallback (plus any goal children).
        old_score = self.progress_score(node.state)
        valid_kept = [item for item in kept if item[2] is not None]
        if valid_kept and all(self.progress_score(item[2][0]) >= old_score - 0.01
                              for item in valid_kept):
            best = min(valid_kept,
                       key=lambda item: (self.progress_score(item[2][0]), item[2][2]))
            kept = [item for item in kept
                    if item[2] is None or item[2][4] or item is best]
        self.pruned_actions += len(candidates) - len(kept)
        return kept

    def goal_metrics(self, state):
        """Return route distance and bay-relative heading/entrance alignment."""
        x, y, heading, _, _ = state
        center_offset = self.config.length / 2 - self.config.rear_overhang
        center_x = x + center_offset * cos(heading)
        center_y = y + center_offset * sin(heading)
        spot = self.scenario.parking
        position_distance = hypot(center_x - spot.x, center_y - spot.y)
        distance = (self.guide.distance(center_x, center_y, position_distance)
                    if self.guide is not None else position_distance)
        # Modulo pi treats facing forwards and backwards along the bay as aligned.
        relative_angle = (heading - spot.heading + pi / 2) % pi - pi / 2
        parallel_alignment = cos(2 * relative_angle)
        entrance_heading = self.scenario.definition.parking_entrance_heading
        if entrance_heading is None:
            entrance_heading = spot.heading + pi
        if position_distance <= 1e-9:
            entrance_alignment = 0.0
        else:
            entrance_alignment = (
                (center_x - spot.x) * cos(entrance_heading)
                + (center_y - spot.y) * sin(entrance_heading)
            ) / position_distance
            entrance_alignment = max(-1.0, min(1.0, entrance_alignment))
        return distance, parallel_alignment, entrance_alignment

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
        old_distance, old_alignment, old_entrance_alignment = self.goal_metrics(node.state)
        new_distance, new_alignment, new_entrance_alignment = self.goal_metrics(state)
        # Progress and better alignment earn positive rewards, represented as
        # discounts from the physical movement cost. Moving away or becoming
        # less aligned adds cost. Clamp the edge to keep UCS valid.
        added_cost += UCS_DISTANCE_PROGRESS_WEIGHT * (new_distance - old_distance)
        added_cost -= UCS_ORIENTATION_REWARD_WEIGHT * (new_alignment - old_alignment)
        added_cost -= UCS_ENTRANCE_ANGLE_REWARD_WEIGHT * (
            new_entrance_alignment - old_entrance_alignment
        )
        added_cost += UCS_STEERING_ACTION_COST if steering else 0.0
        if parked:
            # Treat complete bay entry as a very large reward. The reward
            # discounts this edge to a tiny positive value rather than creating
            # a negative edge, which UCS cannot safely process.
            added_cost = max(UCS_MIN_EDGE_COST, added_cost - UCS_GOAL_REWARD)
        else:
            added_cost = max(UCS_MIN_EDGE_COST, added_cost)
        if steering:
            action = DrivingAction(action.throttle, action.steering, action.ticks, 90)
        return state, action, added_cost, points, parked
