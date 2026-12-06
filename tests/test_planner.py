"""Check that searched actions drive the actual model into the parking bay."""

from time import perf_counter
import unittest

from environment import (MapDefinition, Rectangle, advance_truck, create_scenario,
                         load_map_definitions, starting_truck)
from planner import ActionPlayer, HybridAStar, SearchNode, UniformCostSearch
from vehicle import Truck


class PlannerTests(unittest.TestCase):
    def solve_and_replay(self, scenario):
        truck = starting_truck(scenario.definition)
        planner = HybridAStar(truck, scenario, max_nodes=10000, max_seconds=15)
        deadline = perf_counter() + 20
        while planner.status == "searching" and perf_counter() < deadline:
            planner.step(0.02)
        self.assertEqual(planner.status, "found", planner.message)
        player = ActionPlayer(planner.actions)
        while (control := player.next_control()) is not None:
            self.assertFalse(advance_truck(truck, scenario, 1 / 120, *control, False))
        self.assertTrue(scenario.is_parked(truck))
        return planner

    def test_replays_route_on_a_fixed_map(self):
        scenario = create_scenario(load_map_definitions()[1])
        planner = self.solve_and_replay(scenario)
        self.assertGreater(planner.expanded, 1)
        self.assertGreater(len(planner.path_points()), 2)

    def test_search_can_reverse_into_a_bay_behind_the_truck(self):
        scenario = create_scenario(MapDefinition("reverse", "Reverse parking", (), Rectangle(-11, 0, 10, 4)))
        planner = self.solve_and_replay(scenario)
        self.assertTrue(any(action.throttle < 0 for action in planner.actions))

    def test_route_avoids_buildings_on_fixed_building_map(self):
        scenario = create_scenario(next(d for d in load_map_definitions() if d.id == "receiving_apron"))
        self.solve_and_replay(scenario)

    def test_search_limit_is_reported_without_claiming_impossibility(self):
        scenario = create_scenario(load_map_definitions()[1])
        planner = HybridAStar(Truck(), scenario, max_nodes=1)
        while planner.status == "searching":
            planner.step(0.02)
        self.assertEqual(planner.status, "failed")
        self.assertIn("limit", planner.message)
        self.assertFalse(planner.actions)

    def test_ucs_gear_switch_cost_scales_with_bay_distance(self):
        planner = object.__new__(UniformCostSearch)
        planner.goal_metrics = lambda state: (state[0], 0, 0)
        node = SearchNode((3.0, 0, 0, 0, 0), 0, None, None, 1)
        self.assertEqual(planner.gear_switch_cost(node, -1), 6.0)
        self.assertEqual(planner.gear_switch_cost(node, 1), 0.0)

    def test_ai_requires_a_parking_target(self):
        with self.assertRaisesRegex(ValueError, "parking zone"):
            HybridAStar(Truck(), create_scenario(MapDefinition("empty", "Empty fixture", ())))

    def test_guidance_routes_around_closed_bay_walls(self):
        definition = next(d for d in load_map_definitions() if d.id == 'training_turn')
        planner = self.solve_and_replay(create_scenario(definition))
        self.assertIsNotNone(planner.guide)
        self.assertGreater(planner.guide.distance(25,8,7), planner.guide.distance(11,8,7))
