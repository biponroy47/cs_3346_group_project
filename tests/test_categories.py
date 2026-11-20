"""Category pages, legacy records, and the single-entry barrier geometry."""

from dataclasses import asdict, replace
import hashlib
import json
from math import pi
import unittest

from attempts import comparison_key
from environment import (MAP_CATEGORIES, MapDefinition, Rectangle, advance_truck,
                         create_scenario, load_map_definitions, parking_barriers, starting_truck)
from planner import HybridAStar, ActionPlayer
from vehicle import Truck


class CategoryMapTests(unittest.TestCase):
    def test_three_categories_cover_every_map_and_barrier_layouts_have_three_walls(self):
        maps = load_map_definitions()
        self.assertEqual(MAP_CATEGORIES, ('Basic with barriers', 'Industrial', 'Parking lot'))
        for category in MAP_CATEGORIES:
            self.assertGreaterEqual(sum(item.category == category for item in maps), 3)
        for item in maps:
            walls = [obj for obj in item.obstacles if obj.kind == 'barrier']
            if item.parking:
                self.assertEqual(len(walls), 3)
                self.assertTrue(create_scenario(item).is_clear(item.parking.corners()))
        self.assertTrue(any(item.category == 'Industrial' and any(obj.kind == 'barrier' for obj in item.obstacles) for item in maps))

    def test_barrier_bay_accepts_open_end_but_blocks_both_long_sides_and_closed_end(self):
        spot = Rectangle(0, 0, 10, 4)
        definition = MapDefinition('walls', 'Walls', parking_barriers(spot), spot, start=(-12, 0, 0))
        scenario = create_scenario(definition)
        for pose, should_park in (((-12, 0, 0), True), ((14, 0, pi), False),
                                 ((0, -10, pi/2), False), ((0, 10, -pi/2), False)):
            with self.subTest(pose=pose):
                truck = Truck()
                truck.x, truck.y, truck.heading = pose
                collision = parked = False
                for _ in range(1200):
                    collision = advance_truck(truck, scenario, 1/120, 1, 0, False)
                    parked = scenario.is_parked(truck)
                    if collision or parked:
                        break
                self.assertEqual(parked, should_park)
                self.assertEqual(collision, not should_park)

    def test_planner_replays_new_barrier_maps_through_the_only_entrance(self):
        for definition in load_map_definitions():
            if definition.difficulty > 3 or definition.category != 'Basic with barriers':
                continue
            with self.subTest(map=definition.id):
                scenario = create_scenario(definition)
                truck = starting_truck(definition)
                planner = HybridAStar(truck, scenario, max_seconds=5)
                while planner.status == 'searching':
                    planner.step(.02)
                self.assertEqual(planner.status, 'found', planner.message)
                player = ActionPlayer(planner.actions)
                while (control := player.next_control()) is not None:
                    self.assertFalse(advance_truck(truck, scenario, 1/120, *control, False))
                self.assertTrue(scenario.is_parked(truck))

    def test_presentation_categories_preserve_existing_comparison_keys(self):
        scenario = create_scenario(load_map_definitions()[1])
        config = Truck().config
        legacy_definition = asdict(scenario.definition)
        for field in ('category', 'difficulty', 'briefing'):
            legacy_definition.pop(field)
        legacy_payload = {'map': legacy_definition, 'parking': asdict(scenario.parking), 'vehicle': asdict(config)}
        legacy_key = hashlib.sha256(json.dumps(legacy_payload, sort_keys=True).encode()).hexdigest()
        self.assertEqual(comparison_key(scenario, config), legacy_key)
        recategorized = replace(scenario, definition=replace(scenario.definition, category='Industrial'))
        self.assertEqual(comparison_key(recategorized, config), legacy_key)

    def test_categories_grow_in_world_size_and_obstacles_and_have_distinct_starts(self):
        maps = load_map_definitions()
        self.assertNotIn("Basic", MAP_CATEGORIES)
        for category in MAP_CATEGORIES:
            group = [item for item in maps if item.category == category]
            self.assertEqual(len(group), 6)
            self.assertEqual([item.difficulty for item in group], list(range(1, 7)))
            self.assertEqual(len({item.start for item in group}), len(group))
            for first, later in zip(group, group[1:]):
                self.assertGreater(later.width * later.height, first.width * first.height)
                self.assertGreaterEqual(len(later.obstacles), len(first.obstacles))
            self.assertTrue(all(item.start != (-2.5, 0, 0) and item.briefing for item in group))

    def test_larger_world_bounds_are_used_for_collision_and_records(self):
        d = load_map_definitions()[-1]
        scenario = create_scenario(d)
        self.assertTrue(scenario.is_clear(((-44,-3),(-43,-3),(-43,-2),(-44,-2))))
        self.assertFalse(scenario.is_clear(((d.width/2+1,0),(d.width/2+2,0),(d.width/2+2,1))))
        resized = replace(scenario, definition=replace(d, width=d.width+10))
        self.assertNotEqual(comparison_key(scenario, Truck().config), comparison_key(resized, Truck().config))
