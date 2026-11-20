"""AI silhouettes persist through retries within a search and after outcomes."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame

from main import ParkingSimulator, MAP_BACKGROUND
from planner import ActionPlayer, DrivingAction, HybridAStar, copy_truck, snapshot
from environment import MapDefinition, Rectangle, create_scenario


class GhostHistoryTests(unittest.TestCase):
    def setUp(self):
        self.app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        self.app.select_map(1)
        self.app.set_mode('ai')

    def test_planned_and_rejected_poses_remain_after_success(self):
        self.app.start_ai()
        for _ in range(8000):
            self.app.update_ai(1/30)
            if self.app.run_result:
                break
        self.assertEqual(self.app.run_result, 'success')
        self.assertGreater(len(self.app.ghost_positions), 1)
        self.assertEqual(self.app.route_node_index, self.app.planner.best_index)
        self.assertNotEqual(self.app.route_surface.get_bounding_rect().size, (0, 0))
        self.assertTrue(self.app.result_visible)
        self.assertEqual(self.app.ghost_node_index, len(self.app.planner.nodes))
        self.assertFalse(self.app.planner.rejected_poses)
        original = list(self.app.ghost_positions)
        before = pygame.image.tostring(self.app.ghost_surface, 'RGBA')
        self.app.draw()
        self.app.update_ai(.2)
        self.app.draw()
        self.assertEqual(self.app.ghost_positions, original)
        self.assertEqual(pygame.image.tostring(self.app.ghost_surface, 'RGBA'), before)

    def test_colliding_preview_is_archived_before_next_candidate(self):
        self.app.select_map(4)
        self.app.start_ai()
        self.app.preview_truck.x = -1.123
        self.app.preview_player = ActionPlayer([DrivingAction(1, 0, 120)])
        stopped = snapshot(self.app.preview_truck)
        with patch.object(self.app.planner, 'step'), patch('main.advance_truck', return_value=True):
            self.app.update_ai(1/60)
        self.assertIsNone(self.app.preview_player)
        self.assertIn(stopped, self.app.ghost_positions)
        self.app.update_ai(1/30)
        self.assertIn(stopped, self.app.ghost_positions)

    def test_older_positions_fade_and_latest_route_is_brightest(self):
        old = copy_truck(self.app.truck)
        old.x = -14.5
        self.app.retain_ghost(old)
        point = self.app.world_to_screen(-13, 0)
        original_alpha = self.app.recent_ghost_surface.get_at(point).a
        self.app.start_ai()
        self.app.collect_planning_ghosts()
        aged_alpha = self.app.recent_ghost_surface.get_at(point).a
        self.assertLess(aged_alpha, original_alpha)
        new = copy_truck(old)
        new.x = 9.5
        self.app.retain_ghost(new)
        self.assertGreater(self.app.recent_ghost_surface.get_at(self.app.world_to_screen(11, 0)).a, aged_alpha)
        self.assertLess(self.app.ghost_surface.get_alpha(), self.app.recent_ghost_surface.get_alpha())
        self.assertGreater(self.app.route_surface.get_alpha(), self.app.recent_ghost_surface.get_alpha())
        self.assertEqual(self.app.ghost_surface.get_at(point).a, 255)
        # Rendering and paused planning do not continue fading a finished view.
        self.app.draw()
        self.app.collect_planning_ghosts()
        self.assertEqual(self.app.recent_ghost_surface.get_at(point).a, aged_alpha)

    def test_ai_success_and_failure_show_dialog_and_close_preserves_history(self):
        truck = copy_truck(self.app.truck)
        truck.x = -12.5
        for result, color in (("success", (35, 145, 70)), ("failure", (190, 45, 45))):
            self.app.reset_truck()
            self.app.retain_ghost(truck)
            self.app.finish_run(result)
            self.app.draw()
            border = (self.app.map_rect.centerx - 260, self.app.map_rect.centery)
            self.assertEqual(tuple(self.app.screen.get_at(border))[:3], color)
            self.assertTrue(self.app.result_visible)
            history = list(self.app.ghost_positions)
            self.app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                      button=1, pos=self.app.result_close_button.center))
            self.assertFalse(self.app.result_visible)
            self.assertEqual(self.app.run_result, result)
            self.assertEqual(self.app.ghost_positions, history)
            self.app.draw()
            self.assertEqual(tuple(self.app.screen.get_at(self.app.world_to_screen(0, -10)))[:3], MAP_BACKGROUND)
            self.app.handle_browser_event({'type':'keydown', 'key':'h'})
            self.assertTrue(self.app.result_visible)
            self.assertEqual(self.app.run_result, result)

    def test_reset_mode_and_map_clear_the_previous_runs_history(self):
        for reset in (self.app.reset_truck, lambda: self.app.select_map(2), lambda: self.app.set_mode('human')):
            self.app.retain_ghost(self.app.truck)
            self.assertTrue(self.app.ghost_positions)
            reset()
            self.assertFalse(self.app.ghost_positions)
            self.assertEqual(self.app.ghost_surface.get_bounding_rect().size, (0, 0))
            self.assertEqual(self.app.recent_ghost_surface.get_bounding_rect().size, (0, 0))
            self.assertEqual(self.app.route_surface.get_bounding_rect().size, (0, 0))
            self.assertIsNone(self.app.route_node_index)

    def test_search_collision_reports_rejected_pose_for_visualization(self):
        scenario = create_scenario(MapDefinition('wall', 'Wall', (Rectangle(4.3, 0, .1, 8),), Rectangle(-11, 0, 10, 4)))
        truck = copy_truck(self.app.truck)
        truck.reset()
        planner = HybridAStar(truck, scenario)
        self.assertIsNone(planner._expand_action(planner.nodes[0], 1, 0))
        self.assertTrue(planner.rejected_poses)
        self.app.planner = planner
        self.app.collect_planning_ghosts()
        self.assertGreater(len(self.app.ghost_positions), 1)
        self.assertFalse(planner.rejected_poses)
