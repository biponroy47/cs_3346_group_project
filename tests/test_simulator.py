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
        app.scenario = create_scenario(MapDefinition("empty", "Empty fixture", ()))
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
            self.assertEqual(app.truck.x, app.scenario.definition.start[0])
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
        app.scenario = create_scenario(MapDefinition("timing", "Timing fixture", ()))
        for fps in (30, 60, 144):
            app.truck.reset()
            app.accumulator = 0
            for _ in range(fps * 2):
                app.advance_simulation(1 / fps, 1, 1, False)
            results.append((app.truck.x, app.truck.y, app.truck.heading, app.truck.speed))
        for result in results[1:]:
            for actual, expected in zip(result, results[0]):
                self.assertAlmostEqual(actual, expected)

    def test_category_browsing_preserves_run_until_a_map_is_selected(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.advance_simulation(.2, 1, 0, False)
        before = app.truck.x, app.truck.speed, app.driving_seconds
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RIGHT))
        self.assertEqual(app.category_index, 1)
        self.assertEqual(app.map_index, 0)
        self.assertEqual((app.truck.x, app.truck.speed, app.driving_seconds), before)
        self.assertFalse(app.records.attempts)
        index = app.visible_map_indices[0]
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=app.map_cards[index].center))
        self.assertEqual(app.map_index, index)
        self.assertEqual(app.truck.speed, 0)
        self.assertEqual(app.driving_seconds, 0)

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
            app.category_index = app.categories.index(app.maps[index].category)
            app.ensure_map_visible(index)
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,
                                              button=1, pos=rect.center))
            self.assertEqual(app.map_index, index)
            self.assertEqual(app.scenario.parking, app.maps[index].parking)

    def test_category_keyboard_and_buttons_wrap_through_all_pages(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LEFT))
        self.assertEqual(app.category_index, len(app.categories)-1)
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=app.map_right_button.center))
        self.assertEqual(app.category_index, 0)
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=app.map_left_button.center))
        self.assertEqual(app.category_index, len(app.categories)-1)
        self.assertEqual(app.map_index, 0)

    def test_up_down_select_only_maps_on_visible_page(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.change_category(1)
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_DOWN))
        self.assertEqual(app.map_index, app.visible_map_indices[0])
        app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_UP))
        self.assertEqual(app.map_index, app.visible_map_indices[-1])
        self.assertEqual(app.mode, "human")

    def test_browser_arrows_select_maps_and_never_become_driving_keys(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        for key in ('ArrowRight', 'ArrowLeft', 'ArrowUp', 'ArrowDown'):
            before = app.truck.x, app.truck.y
            app.handle_browser_event({'type':'keydown', 'key':key})
            self.assertFalse(app.browser_keys)
            self.assertEqual(app.truck.speed, 0)
            if key in ('ArrowLeft', 'ArrowRight'):
                self.assertEqual((app.truck.x, app.truck.y), before)
            else:
                self.assertEqual((app.truck.x, app.truck.y, app.truck.heading), app.scenario.definition.start)
            app.handle_browser_event({'type':'keyup', 'key':key})
        self.assertEqual(app.mode, "human")
        self.assertIn(app.map_index, app.category_maps[app.category_index])
        self.assertFalse(app.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)))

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

    def test_map_world_bounds_fit_viewport_without_stretching(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        for index in (0, 11, 17):
            app.select_map(index)
            d = app.scenario.definition
            self.assertEqual(app.world_to_screen(0, 0), app.map_rect.center)
            self.assertAlmostEqual(app.world_to_screen(d.width/2, 0)[0], app.map_rect.right, delta=1)
            self.assertAlmostEqual(app.world_to_screen(0, d.height/2)[1], app.map_rect.top, delta=1)
            self.assertTrue(app.map_viewport.contains(app.map_rect))
            center = app.world_to_screen(0, 0)
            self.assertAlmostEqual(app.world_to_screen(1,0)[0]-center[0], center[1]-app.world_to_screen(0,1)[1], delta=1)

    def test_scrolling_and_keyboard_navigation_reveal_all_six_maps(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        group = app.category_maps[0]
        app.select_map(group[-1])
        self.assertIn(group[-1], app.visible_map_indices)
        self.assertEqual(len(app.visible_map_indices), 4)
        self.assertLess(app.map_cards[group[-1]].bottom, 650)
        original = app.map_index
        app.handle_browser_event({'type':'wheel', 'x':900, 'dy':-120})
        self.assertEqual(app.map_index, original)
        app.scroll_maps(-100)
        self.assertEqual(app.visible_map_indices, group[:4])
        app.handle_event(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_DOWN))
        self.assertEqual(app.map_index, group[0])
        self.assertEqual(app.map_scroll[0], 0)
        app.scroll_maps(100)
        self.assertEqual(app.visible_map_indices, group[-4:])
        index = app.visible_map_indices[0]
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN,button=1,pos=app.map_cards[index].center))
        self.assertEqual(app.map_index, index)

    def test_initial_launch_uses_first_maps_authored_spawn(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        self.assertEqual((app.truck.x, app.truck.y, app.truck.heading), app.scenario.definition.start)
        self.assertNotEqual(app.scenario.definition.start, (-2.5, 0, 0))

    def test_category_tabs_browse_without_resetting_the_active_attempt(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        app.advance_simulation(0.1, 1, 0, False)
        pose = app.truck.x, app.truck.y
        elapsed = app.driving_seconds
        for category, rect in enumerate(app.category_buttons):
            app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center))
            self.assertEqual(app.category_index, category)
            self.assertEqual(app.map_index, 0)
            self.assertEqual((app.truck.x, app.truck.y), pose)
            self.assertEqual(app.driving_seconds, elapsed)

    def test_native_scrollbar_drag_reveals_last_maps_without_selecting_one(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        thumb = app.map_scroll_thumb
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=thumb.center))
        app.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(thumb.centerx, 900)))
        self.assertEqual(app.visible_map_indices, app.category_maps[0][-4:])
        self.assertEqual(app.map_scroll_thumb.bottom, app.map_scroll_track.bottom)
        self.assertEqual(app.map_index, 0)
        app.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(thumb.centerx, 900)))
        app.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=thumb.center))
        self.assertEqual(app.visible_map_indices, app.category_maps[0][-4:])
        self.assertIsNone(app.scroll_drag_offset)

    def test_browser_scrollbar_click_drag_and_blur_release(self):
        app = ParkingSimulator(record_path=None)
        self.addCleanup(pygame.quit)
        track = app.map_scroll_track
        app.handle_browser_event({'type': 'click', 'x': track.centerx, 'y': track.bottom-1})
        self.assertEqual(app.visible_map_indices, app.category_maps[0][-4:])
        self.assertIsNone(app.scroll_drag_offset)
        thumb = app.map_scroll_thumb
        app.handle_browser_event({'type': 'pointerdown', 'x': thumb.centerx, 'y': thumb.centery})
        app.handle_browser_event({'type': 'pointermove', 'x': thumb.centerx, 'y': -100})
        self.assertEqual(app.visible_map_indices, app.category_maps[0][:4])
        app.handle_browser_event({'type': 'pointerup', 'x': thumb.centerx, 'y': -100})
        self.assertIsNone(app.scroll_drag_offset)
        app.handle_browser_event({'type': 'pointerdown', 'x': thumb.centerx, 'y': track.top+1})
        app.handle_browser_event({'type': 'blur'})
        self.assertIsNone(app.scroll_drag_offset)
        app.handle_browser_event({'type': 'pointermove', 'x': thumb.centerx, 'y': 900})
        self.assertEqual(app.visible_map_indices, app.category_maps[0][:4])
