"""Human/AI isolation, start controls, preview playback, and cancellation."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from main import ParkingSimulator
from planner import snapshot


class AIModeTests(unittest.TestCase):
    def setUp(self):
        self.app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        self.app.select_map(1)

    def key(self, key):
        self.app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))

    def test_ai_waits_for_enter_and_ignores_manual_driving(self):
        self.app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                                button=1, pos=self.app.mode_button.center))
        self.assertEqual(self.app.mode, "ai")
        initial = snapshot(self.app.truck)
        self.app.advance_simulation(0.25, 1, 1, False)
        self.app.update_ai(0.25)
        self.assertEqual(snapshot(self.app.truck), initial)
        self.assertIsNone(self.app.planner)
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.ai_phase, "searching")

    def test_enter_starts_ai_and_playback_parks_without_teleporting(self):
        self.app.set_mode("ai")
        self.key(pygame.K_RETURN)
        saw_driving = False
        for _ in range(6000):
            before = snapshot(self.app.truck)
            self.app.update_ai(1 / 30)
            if self.app.ai_phase == "driving":
                saw_driving = True
                self.assertLess(abs(self.app.truck.x - before[0]), 0.06)
                self.assertLess(abs(self.app.truck.y - before[1]), 0.06)
            if self.app.run_result is not None:
                break
        self.assertTrue(saw_driving)
        self.assertEqual(self.app.run_result, "success")
        self.assertTrue(self.app.scenario.is_parked(self.app.truck))

    def test_search_preview_moves_while_actual_truck_stays_at_start(self):
        self.app.select_map(4)
        self.app.set_mode("ai")
        self.app.start_ai()
        initial = snapshot(self.app.truck)
        for _ in range(40):
            self.app.update_ai(1 / 30)
        self.assertEqual(self.app.ai_phase, "searching")
        self.assertEqual(snapshot(self.app.truck), initial)
        self.assertIsNotNone(self.app.preview_truck)
        self.assertNotEqual(snapshot(self.app.preview_truck), initial)

    def test_space_pauses_search_and_reset_cancels_it(self):
        self.app.set_mode("ai")
        self.app.start_ai()
        self.key(pygame.K_SPACE)
        self.app.update_ai(0.25)
        self.assertEqual(self.app.planner.expanded, 0)
        self.key(pygame.K_SPACE)
        self.app.update_ai(1 / 60)
        self.assertGreater(self.app.planner.expanded, 0)
        self.key(pygame.K_r)
        self.assertIsNone(self.app.planner)
        self.assertEqual(self.app.ai_phase, "ready")

    def test_map_and_mode_changes_cancel_old_search(self):
        self.app.set_mode("ai")
        self.app.start_ai()
        self.app.select_map(2)
        self.assertIsNone(self.app.planner)
        self.assertEqual(self.app.ai_phase, "ready")
        self.app.start_ai()
        self.key(pygame.K_F2)
        self.assertEqual(self.app.mode, "human")
        self.assertIsNone(self.app.planner)
        self.app.advance_simulation(0.2, 1, 0, False)
        self.assertGreater(self.app.truck.speed, 0)

    def test_empty_map_enter_does_not_start_an_invalid_search(self):
        self.app.select_map(0)
        self.app.set_mode("ai")
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.ai_phase, "ready")
        self.assertIsNone(self.app.run_result)

    def test_browser_keys_and_blur_are_handled_safely(self):
        self.app.handle_browser_event({"type": "keydown", "key": "w"})
        self.assertIn(pygame.K_w, self.app.browser_keys)
        self.app.handle_browser_event({"type": "blur"})
        self.assertFalse(self.app.focused)
        self.assertFalse(self.app.browser_keys)
        self.app.handle_browser_event({"type": "focus"})
        self.assertTrue(self.app.focused)
        self.app.handle_browser_event({"type": "keydown", "key": []})
        self.assertFalse(self.app.browser_keys)
