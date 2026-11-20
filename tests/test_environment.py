"""Scenario validity and physical obstacle blocking."""

from math import cos, pi, sin
import unittest

from environment import (
    MAP_WIDTH_M, MapDefinition, Rectangle, Scenario, advance_truck, create_scenario,
    load_map_definitions, polygons_overlap, truck_footprint, starting_truck,
)
from vehicle import Truck


DT = 1 / 120


class ScenarioTests(unittest.TestCase):
    def test_parking_checks_entire_body_in_horizontal_and_rotated_bays(self):
        for heading in (0, pi / 2, pi / 5):
            with self.subTest(heading=heading):
                spot = Rectangle(0, 0, 10, 4, heading)
                scenario = Scenario(MapDefinition("parking", "Parking", ()), spot)
                truck = Truck()
                truck.heading = heading
                offset = truck.config.length / 2 - truck.config.rear_overhang
                truck.x, truck.y = -offset * cos(heading), -offset * sin(heading)
                self.assertTrue(scenario.is_parked(truck))
                truck.x += 1.1 * cos(heading)
                truck.y += 1.1 * sin(heading)
                self.assertFalse(scenario.is_parked(truck))

    def test_partial_overlap_does_not_count_as_parking(self):
        scenario = Scenario(MapDefinition("parking", "Parking", ()), Rectangle(0, 0, 10, 4))
        truck = Truck()
        truck.x = 0  # Rear axle is inside, but the nose extends outside.
        self.assertFalse(scenario.is_parked(truck))
        truck.reset()
        truck.y = 0.8  # Most of the body is inside; one side still protrudes.
        self.assertFalse(scenario.is_parked(truck))

    def test_boundary_contact_and_backwards_parking_are_allowed(self):
        truck = Truck()
        definition = MapDefinition("parking", "Parking", ())
        exact_fit = Scenario(definition, Rectangle(0, 0, 8, 2.5))
        self.assertTrue(exact_fit.is_parked(truck))
        truck.heading = pi
        truck.x = 2.5
        truck.speed = -2
        self.assertTrue(exact_fit.is_parked(truck))

    def test_empty_map_cannot_trigger_parking_success(self):
        scenario = create_scenario(MapDefinition("empty", "Empty fixture", ()))
        self.assertFalse(scenario.is_parked(Truck()))

    def test_all_map_starts_and_parking_spots_are_clear(self):
        for definition in load_map_definitions():
            with self.subTest(map=definition.id):
                spawn = truck_footprint(starting_truck(definition))
                scenario = create_scenario(definition)
                self.assertTrue(scenario.is_clear(spawn))
                if scenario.parking:
                    self.assertTrue(scenario.is_clear(scenario.parking.corners()))
                    self.assertFalse(polygons_overlap(spawn, scenario.parking.corners()))

    def test_realistic_maps_block_cars_curbs_and_islands_but_allow_paint(self):
        definitions = load_map_definitions()
        self.assertEqual(len(definitions), 18)
        self.assertTrue(all(item.parking is not None for item in definitions))
        for definition in (item for item in definitions if item.category == "Parking lot"):
            scenario = create_scenario(definition)
            kinds = {item.kind for item in definition.obstacles}
            self.assertIn("sidewalk", kinds)
            self.assertIn("island", kinds)
            self.assertTrue(any(kind.startswith("car_") for kind in kinds))
            for obstacle in definition.obstacles:
                self.assertFalse(scenario.is_clear(Rectangle(obstacle.x, obstacle.y, .1, .1).corners()))
            self.assertTrue(scenario.is_clear(truck_footprint(starting_truck(definition))))

    def test_parking_bays_are_fixed_in_map_data_across_reloads(self):
        for first, reloaded in zip(load_map_definitions(), load_map_definitions()):
            self.assertEqual(create_scenario(first).parking, first.parking)
            self.assertEqual(create_scenario(first), create_scenario(reloaded))
            if first.id != "empty":
                self.assertIsNotNone(first.parking)

    def test_rotated_geometry_includes_corners_without_aabb_false_positive(self):
        body = Rectangle(0, 0, 8, 2, pi / 4).corners()
        self.assertTrue(polygons_overlap(body, Rectangle(2.7, 2.7, 0.2, 0.2).corners()))
        self.assertFalse(polygons_overlap(body, Rectangle(-3, 3, 0.2, 0.2).corners()))

    def test_obstacle_detection_checks_body_not_only_rear_axle(self):
        definition = MapDefinition("overlap", "Overlap", (Rectangle(3.9, 0, 0.5, 0.5),))
        with self.assertRaises(ValueError):
            create_scenario(definition)

    def test_collision_stops_truck_and_allows_backing_away(self):
        truck = Truck()
        definition = MapDefinition("wall", "Wall", (Rectangle(6, 0, 1, 8),))
        scenario = create_scenario(definition)
        collisions = 0
        for _ in range(600):
            collisions += advance_truck(truck, scenario, DT, 1, 0, False)
            self.assertTrue(scenario.is_clear(truck_footprint(truck)))
        self.assertGreater(collisions, 0)
        self.assertAlmostEqual(truck.speed, 0, delta=0.05)
        stopped_x = truck.x
        for _ in range(120):
            advance_truck(truck, scenario, DT, -1, 0, False)
        self.assertLess(truck.x, stopped_x - 0.5)

    def test_map_edge_blocks_whole_body(self):
        truck = Truck()
        scenario = create_scenario(MapDefinition("empty", "Empty fixture", ()))
        collisions = 0
        for _ in range(1200):
            collisions += advance_truck(truck, scenario, DT, 1, 0, False)
        self.assertGreater(collisions, 0)
        self.assertTrue(scenario.is_clear(truck_footprint(truck)))
        self.assertLessEqual(max(x for x, _ in truck_footprint(truck)), MAP_WIDTH_M / 2)

    def test_thin_obstacle_cannot_be_skipped_on_a_long_frame(self):
        truck = Truck()
        truck.speed = truck.config.max_forward_speed
        scenario = create_scenario(MapDefinition("thin", "Thin wall", (Rectangle(4.3, 0, 0.01, 8),)))
        self.assertTrue(advance_truck(truck, scenario, 0.25, 1, 0, False))
        self.assertTrue(scenario.is_clear(truck_footprint(truck)))
        self.assertEqual(truck.speed, 0)
