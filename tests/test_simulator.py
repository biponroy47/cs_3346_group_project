"""Ensure rendering frequency does not change the physical simulation."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from main import ParkingSimulator
from environment import MapDefinition, Rectangle, create_scenario


class SimulationTimingTests(unittest.TestCase):
    def test_entering_bay_finishes_and_freezes_run(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.scenario = create_scenario(MapDefinition(
            "straight", "Straight parking", (), Rectangle(10, 0, 10, 4)
        ))
        for _ in range(600):
            app.advance_simulation(1 / 60, 1, 0, False)
        self.assertEqual(app.run_result, "success")
        self.assertTrue(app.scenario.is_parked(app.truck))
        self.assertEqual(app.truck.speed, 0)
        pose = app.truck.x, app.truck.y, app.truck.heading, app.truck.steering
        app.advance_simulation(0.25, -1, 1, False)
        self.assertEqual((app.truck.x, app.truck.y, app.truck.heading, app.truck.steering), pose)

    def test_collision_finishes_and_freezes_run(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.scenario = create_scenario(MapDefinition(
            "wall", "Wall", (Rectangle(6, 0, 1, 8),)
        ))
        for _ in range(300):
            app.advance_simulation(1 / 60, 1, 0, False)
        self.assertEqual(app.run_result, "failure")
        self.assertEqual(app.truck.speed, 0)
        pose = app.truck.x, app.truck.y, app.truck.heading
        app.advance_simulation(0.25, -1, 1, False)
        self.assertEqual((app.truck.x, app.truck.y, app.truck.heading), pose)

    def test_boundary_collision_also_finishes_run(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        for _ in range(600):
            app.advance_simulation(1 / 60, 1, 0, False)
        self.assertEqual(app.run_result, "failure")

    def test_enter_and_reset_start_new_attempt_preserving_fixed_spot(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.select_map(3)
        original = app.scenario
        for result, key in (("success", pygame.K_RETURN), ("failure", pygame.K_r)):
            app.truck.x = 5
            app.finish_run(result)
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))
            self.assertIsNone(app.run_result)
            self.assertEqual(app.scenario, original)
            self.assertEqual(app.truck.x, -2.5)
            self.assertEqual(app.truck.speed, 0)

    def test_map_switch_clears_finished_run(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.finish_run("failure")
        app.select_map(1)
        self.assertIsNone(app.run_result)
        app.advance_simulation(0.2, 1, 0, False)
        self.assertGreater(app.truck.speed, 0)

    def test_same_motion_at_different_render_rates(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        results = []
        for fps in (30, 60, 144):
            app.truck.reset()
            app.accumulator = 0
            for _ in range(fps * 2):
                app.advance_simulation(1 / fps, 1, 1, False)
            results.append((app.truck.x, app.truck.y, app.truck.heading, app.truck.speed))
        for result in results[1:]:
            for actual, expected in zip(result, results[0]):
                self.assertAlmostEqual(actual, expected)

    def test_map_selection_pauses_driving_and_resets_the_truck(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.advance_simulation(0.2, 1, 0, False)
        before = app.truck.x, app.truck.speed
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                          button=1, pos=app.map_button.center))
        self.assertTrue(app.map_menu_open)
        app.advance_simulation(0.2, 1, 0, False)
        self.assertEqual((app.truck.x, app.truck.speed), before)
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                          button=1, pos=app.map_cards[3].center))
        self.assertEqual(app.map_index, 3)
        self.assertFalse(app.map_menu_open)
        self.assertEqual(app.truck.speed, 0)
        self.assertEqual(app.truck.y, 0)
        self.assertIsNotNone(app.scenario.parking)

    def test_reset_keeps_fixed_parking_spot(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.select_map(3)
        original = app.scenario
        app.advance_simulation(0.2, 1, 1, False)
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.assertEqual(app.scenario, original)
        self.assertEqual(app.truck.speed, 0)

    def test_reselecting_a_map_preserves_its_parking_bay(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        for index in range(len(app.maps)):
            app.select_map(index)
            original = app.scenario.parking
            app.select_map((index + 1) % len(app.maps))
            app.select_map(index)
            self.assertEqual(app.scenario.parking, original)

    def test_preview_cards_select_every_map(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        for index, rect in enumerate(app.map_cards):
            app.toggle_map_menu()
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                              button=1, pos=rect.center))
            self.assertEqual(app.map_index, index)
            self.assertFalse(app.map_menu_open)
            self.assertEqual(app.scenario.parking, app.maps[index].parking)

    def test_panel_navigation_and_close_controls(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.toggle_map_menu()
        for key in (pygame.K_DOWN, pygame.K_RIGHT, pygame.K_RETURN):
            app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.assertEqual(app.map_index, 4)
        self.assertFalse(app.map_menu_open)
        app.toggle_map_menu()
        # Gaps inside the panel leave it open and do not select another map.
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                          button=1, pos=(335, 300)))
        self.assertTrue(app.map_menu_open)
        self.assertEqual(app.map_index, 4)
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                          button=1, pos=app.map_close_button.center))
        self.assertFalse(app.map_menu_open)
        self.assertEqual(app.map_index, 4)

    def test_escape_closes_menu_before_exiting(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.toggle_map_menu()
        escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        self.assertTrue(app.handle_event(escape))
        self.assertFalse(app.map_menu_open)
        self.assertFalse(app.handle_event(escape))

    def test_entrance_map_uses_its_own_start_on_reset_and_mode_change(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.select_map(next(i for i, item in enumerate(app.maps) if item.id == "retail_entry"))
        expected = app.scenario.definition.start
        self.assertEqual((app.truck.x, app.truck.y, app.truck.heading), expected)
        app.advance_simulation(.2, 1, 0, False)
        app.reset_truck()
        self.assertEqual((app.truck.x, app.truck.y, app.truck.heading), expected)
        app.set_mode("ai")
        self.assertEqual((app.truck.x, app.truck.y, app.truck.heading), expected)
