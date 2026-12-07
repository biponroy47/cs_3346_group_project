"""Timing, durable baselines, retry isolation, and interrupted records."""

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
import pygame

from attempts import AttemptRecords, comparison_key
from environment import MapDefinition, Rectangle, create_scenario
from main import ParkingSimulator


class TimingTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'attempts.jsonl'
        self.app = ParkingSimulator(record_path=self.path)
        self.addCleanup(pygame.quit)
        self.app.scenario = create_scenario(MapDefinition('straight', 'Straight bay', (), Rectangle(10, 0, 10, 4)))

    def park_human(self):
        for _ in range(1000):
            self.app.advance_simulation(1/60, 1, 0, False)
            if self.app.run_result:
                break
        self.assertEqual(self.app.run_result, 'success')
        return self.app.driving_seconds

    def test_clock_waits_for_first_drive_then_includes_thinking_time(self):
        self.app.advance_simulation(.2, 0, 1, False)
        self.assertEqual(self.app.driving_seconds, 0)
        self.app.advance_simulation(.2, 1, 0, False)
        self.app.advance_simulation(.2, 0, 0, False)
        self.assertAlmostEqual(self.app.driving_seconds, .4)
        self.app.focused = False
        self.app.advance_simulation(.2, 1, 0, False)
        self.assertAlmostEqual(self.app.driving_seconds, .4)

    def test_parking_records_once_freezes_and_survives_restart(self):
        duration = self.park_human()
        for _ in range(10):
            self.app.advance_simulation(.2, 1, 1, False)
            self.app.finish_run('success')
        self.assertEqual(self.app.driving_seconds, duration)
        stored = AttemptRecords(self.path)
        self.assertEqual(len(stored.attempts), 1)
        key = comparison_key(self.app.scenario, self.app.truck.config)
        self.assertAlmostEqual(stored.latest_success(key, 'human')['driving_seconds'], duration, places=5)
        self.assertEqual(stored.attempts[0]['planning_seconds'], 0)

    def test_mode_switch_preserves_human_baseline_and_ai_has_its_own_clock(self):
        human = self.park_human()
        key = comparison_key(self.app.scenario, self.app.truck.config)
        self.app.set_mode('ai')
        self.assertEqual(self.app.driving_seconds, 0)
        self.assertAlmostEqual(self.app.records.latest_success(key, 'human')['driving_seconds'], human, places=5)
        self.app.update_ai(.2)
        self.assertEqual(self.app.driving_seconds, 0)
        self.app.start_ai()
        self.app.ai_paused = True
        self.app.update_ai(.2)
        self.assertEqual(self.app.planning_seconds, 0)
        self.app.ai_paused = False
        for _ in range(6000):
            self.app.update_ai(1/30)
            if self.app.run_result:
                break
        self.assertEqual(self.app.run_result, 'success')
        stored = AttemptRecords(self.path)
        result = stored.latest_success(key, 'ai')
        self.assertGreater(result['driving_seconds'], 0)
        self.assertGreater(result['planning_seconds'], 0)
        self.assertAlmostEqual(result['total_seconds'], result['driving_seconds'] + result['planning_seconds'], places=5)
        self.assertEqual(len(stored.attempts), 2)
        self.app.reset_truck()
        self.assertIsNotNone(self.app.records.latest_success(key, 'human'))
        self.assertIsNotNone(self.app.records.latest_success(key, 'ai'))

    def test_ai_attempt_records_the_algorithm_selected_when_search_started(self):
        self.app.set_mode('ai')
        self.app.ai_algorithm = 'ucs'
        self.app.start_ai()
        self.app.ai_algorithm = 'astar'  # A later UI selection must not relabel this run.
        self.app.reset_truck()  # Records the started search as aborted.
        stored = AttemptRecords(self.path)
        self.assertEqual(stored.attempts[-1]['algorithm'], 'ucs')

    def test_failed_and_aborted_runs_do_not_replace_successful_baseline(self):
        self.park_human()
        key = comparison_key(self.app.scenario, self.app.truck.config)
        previous = self.app.records.latest_success(key, 'human')
        self.app.reset_truck()
        for _ in range(1000):
            self.app.advance_simulation(1/60, -1, 0, False)
            if self.app.run_result:
                break
        self.assertEqual(self.app.run_result, 'failure')
        self.assertEqual(self.app.records.latest_success(key, 'human'), previous)
        self.app.reset_truck()
        self.app.advance_simulation(.2, 1, 0, False)
        self.app.select_map(1)
        self.assertEqual(self.app.records.attempts[-1]['result'], 'aborted')
        self.assertEqual(self.app.records.attempts[-1]['map_id'], 'straight')
        self.assertEqual(self.app.records.latest_success(key, 'human'), previous)
        other_key = comparison_key(self.app.scenario, self.app.truck.config)
        self.assertIsNone(self.app.records.latest_success(other_key, 'human'))

    def test_clock_is_independent_of_render_rate(self):
        for fps in (30, 60, 144):
            self.app.reset_truck()
            for _ in range(fps*2):
                self.app.advance_simulation(1/fps, 1, 0, False)
            self.assertAlmostEqual(self.app.driving_seconds, 2)

    def test_truncated_record_does_not_hide_prior_or_later_results(self):
        self.park_human()
        with self.path.open('a') as stream:
            stream.write('{"partial":')
        self.app.reset_truck()
        self.park_human()
        records = AttemptRecords(self.path)
        self.assertEqual(len(records.attempts), 2)
        self.assertTrue(all(item['result'] == 'success' for item in records.attempts))

    def test_save_error_keeps_time_available_in_memory(self):
        self.path.parent.joinpath('blocked').write_text('a file')
        self.app.records = AttemptRecords(self.path.parent / 'blocked' / 'attempts.jsonl')
        self.park_human()
        self.assertIsNotNone(self.app.records.error)
        self.assertEqual(len(self.app.records.attempts), 1)

    def test_best_times_use_fastest_success_across_sessions_and_ignore_failed_retries(self):
        key = comparison_key(self.app.scenario, self.app.truck.config)
        for mode, outcome, duration in (("human", "success", 20), ("human", "success", 12),
                ("human", "success", 18), ("human", "failure", 3), ("human", "aborted", 1),
                ("ai", "success", 16), ("ai", "success", 9), ("ai", "success", 14)):
            self.app.records.record(self.app.scenario, self.app.truck.config, mode, outcome, duration, 0)
        for records in (self.app.records, AttemptRecords(self.path)):
            self.assertEqual(records.best_success(key, "human")["driving_seconds"], 12)
            self.assertEqual(records.best_success(key, "ai")["driving_seconds"], 9)
            self.assertEqual(records.latest_success(key, "human")["driving_seconds"], 18)
            self.assertIsNone(records.best_success("other-map", "human"))
        other = create_scenario(self.app.maps[2])
        self.app.records.record(other, self.app.truck.config, "human", "success", 2, 0)
        self.assertEqual(self.app.records.best_success(key, "human")["driving_seconds"], 12)
        self.assertEqual(self.app.records.best_success(comparison_key(other, self.app.truck.config), "human")["driving_seconds"], 2)

    def test_sidebar_best_times_update_and_survive_reset_mode_change_and_restart(self):
        self.app.select_map(1)
        key = self.app.map_comparison_keys[1]
        self.app.driving_seconds = 21
        self.app.finish_run("success")
        self.app.reset_truck()
        self.app.driving_seconds = 25
        self.app.finish_run("success")
        self.app.set_mode("ai")
        self.app.driving_seconds = 17
        self.app.finish_run("success")
        restored = ParkingSimulator(record_path=self.path)
        self.assertEqual(restored.records.best_success(restored.map_comparison_keys[1], "human")["driving_seconds"], 21)
        self.assertEqual(restored.records.best_success(restored.map_comparison_keys[1], "ai")["driving_seconds"], 17)
        self.assertIsNone(restored.records.best_success(restored.map_comparison_keys[0], "human"))
        self.assertEqual(self.app.records.best_success(key, "human")["driving_seconds"], 21)
        restored.draw()
