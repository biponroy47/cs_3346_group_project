"""Human/AI isolation, start controls, preview playback, and cancellation."""

import os
import unittest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from main import ParkingSimulator
from planner import snapshot
from environment import MapDefinition, create_scenario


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
        completed = len(self.app.records.attempts)
        self.key(pygame.K_RETURN)
        self.assertIsNone(self.app.run_result)
        self.assertEqual(self.app.ai_phase, "ready")
        self.assertIsNone(self.app.planner)
        self.assertEqual(self.app.driving_seconds, 0)
        self.assertEqual(self.app.planning_seconds, 0)
        self.assertEqual((self.app.truck.x, self.app.truck.y, self.app.truck.heading), self.app.scenario.definition.start)
        self.app.update_ai(.25)
        self.assertEqual(self.app.ai_phase, "ready")
        self.assertFalse(self.app.attempt_started)
        self.assertEqual(len(self.app.records.attempts), completed)
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.ai_phase, "searching")

    def test_search_preview_moves_while_actual_truck_stays_at_start(self):
        self.app.select_map(next(i for i,d in enumerate(self.app.maps) if d.id == "warehouse_turn"))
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
        self.app.scenario = create_scenario(MapDefinition("empty", "Empty fixture", ()))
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

    def test_shift_cycles_modes_once_per_press_and_waits_for_enter(self):
        self.app.advance_simulation(.2, 1, 0, False)
        self.key(pygame.K_LSHIFT)
        self.assertEqual(self.app.mode, "ai")
        self.assertEqual(self.app.ai_phase, "ready")
        self.assertIsNone(self.app.planner)
        self.assertEqual(self.app.driving_seconds, 0)
        self.key(pygame.K_RETURN)
        planner = self.app.planner
        self.key(pygame.K_LSHIFT)
        self.key(pygame.K_RSHIFT)
        self.assertIs(self.app.planner, planner)
        for key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
            self.app.handle_event(pygame.event.Event(pygame.KEYUP, key=key))
        self.key(pygame.K_RSHIFT)
        self.assertEqual(self.app.mode, "human")
        self.assertIsNone(self.app.planner)

    def test_browser_shift_releases_and_toggles_again(self):
        for expected in ("ai", "human", "ai"):
            self.app.handle_browser_event({"type":"keydown", "key":"Shift"})
            self.assertEqual(self.app.mode, expected)
            self.app.handle_browser_event({"type":"keydown", "key":"Shift"})
            self.assertEqual(self.app.mode, expected)
            self.app.handle_browser_event({"type":"keyup", "key":"Shift"})
            self.assertFalse(self.app.shift_keys)
            self.assertFalse(self.app.browser_keys)

    def test_clicking_active_toggle_option_preserves_current_attempt(self):
        self.app.advance_simulation(.2, 1, 0, False)
        before = snapshot(self.app.truck)
        self.app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=self.app.human_mode_button.center))
        self.assertEqual(snapshot(self.app.truck), before)
        self.app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=self.app.ai_mode_button.center))
        self.assertEqual(self.app.mode, "ai")
        self.assertEqual(self.app.ai_phase, "ready")
        self.app.start_ai()
        planner = self.app.planner
        self.app.change_category(1)
        self.assertIs(self.app.planner, planner)

    def test_enter_after_failed_ai_run_resets_without_searching(self):
        self.app.set_mode("ai")
        self.app.start_ai()
        self.app.finish_run("failure")
        self.key(pygame.K_RETURN)
        self.assertEqual(self.app.ai_phase, "ready")
        self.assertIsNone(self.app.planner)
        self.assertEqual(self.app.driving_seconds, 0)
