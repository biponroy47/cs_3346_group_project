"""Ensure rendering frequency does not change the physical simulation."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from main import ParkingSimulator
from environment import MapDefinition, Rectangle, create_scenario


class SimulationTimingTests(unittest.TestCase):
    def test_entering_bay_finishes_and_freezes_run(self):
        app = ParkingSimulator()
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
        app = ParkingSimulator()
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
        app = ParkingSimulator()
        self.addCleanup(pygame.quit)
        for _ in range(600):
            app.advance_simulation(1 / 60, 1, 0, False)
        self.assertEqual(app.run_result, "failure")

    def test_enter_and_reset_start_new_attempt_preserving_random_spot(self):
        app = ParkingSimulator()
        self.addCleanup(pygame.quit)
        app.select_map(3, seed=42)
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
        app = ParkingSimulator()
        self.addCleanup(pygame.quit)
        app.finish_run("failure")
        app.select_map(1)
        self.assertIsNone(app.run_result)
        app.advance_simulation(0.2, 1, 0, False)
        self.assertGreater(app.truck.speed, 0)

    def test_same_motion_at_different_render_rates(self):
        app = ParkingSimulator()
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
        app = ParkingSimulator()
        self.addCleanup(pygame.quit)
        app.advance_simulation(0.2, 1, 0, False)
        before = app.truck.x, app.truck.speed
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                          button=1, pos=app.map_button.center))
        self.assertTrue(app.map_menu_open)
        app.advance_simulation(0.2, 1, 0, False)
        self.assertEqual((app.truck.x, app.truck.speed), before)
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                          button=1, pos=app.menu_rows[3].center))
        self.assertEqual(app.map_index, 3)
        self.assertFalse(app.map_menu_open)
        self.assertEqual(app.truck.speed, 0)
        self.assertEqual(app.truck.y, 0)
        self.assertIsNotNone(app.scenario.parking)

    def test_reset_keeps_random_parking_spot(self):
        app = ParkingSimulator()
        self.addCleanup(pygame.quit)
        app.select_map(3, seed=42)
        original = app.scenario
        app.advance_simulation(0.2, 1, 1, False)
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_r))
        self.assertEqual(app.scenario, original)
        self.assertEqual(app.truck.speed, 0)

    def test_new_spot_button_regenerates_and_resets_motion(self):
        from unittest.mock import patch

        app = ParkingSimulator()
        self.addCleanup(pygame.quit)
        app.select_map(3, seed=42)
        original = app.scenario.parking
        app.advance_simulation(0.2, 1, 0, False)
        with patch("environment.random.SystemRandom.randrange", return_value=43):
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                              button=1, pos=app.new_spot_button.center))
        self.assertEqual(app.scenario.seed, 43)
        self.assertNotEqual(app.scenario.parking, original)
        self.assertEqual(app.truck.speed, 0)

    def test_escape_closes_menu_before_exiting(self):
        app = ParkingSimulator()
        self.addCleanup(pygame.quit)
        app.toggle_map_menu()
        escape = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)
        self.assertTrue(app.handle_event(escape))
        self.assertFalse(app.map_menu_open)
        self.assertFalse(app.handle_event(escape))
