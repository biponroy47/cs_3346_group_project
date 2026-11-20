"""Physical invariants that manual driving and future planning must preserve."""

import unittest
from math import hypot, pi

from vehicle import Truck, TruckConfig


DT = 1 / 120


class TruckMotionTests(unittest.TestCase):
    def test_stationary_steering_cannot_rotate_body(self):
        truck = Truck()
        initial_pose = truck.x, truck.y, truck.heading
        for _ in range(240):
            truck.update(DT, steering_input=1)
        self.assertEqual((truck.x, truck.y, truck.heading), initial_pose)
        self.assertEqual(truck.steering, truck.config.max_steering)

    def test_speed_and_steering_limits_in_both_directions(self):
        for direction, limit in [(1, 6.0), (-1, 3.0)]:
            truck = Truck()
            for _ in range(1200):
                truck.update(DT, throttle=direction, steering_input=direction)
            self.assertAlmostEqual(truck.speed, direction * limit)
            self.assertAlmostEqual(truck.steering, direction * truck.config.max_steering)

    def test_straight_acceleration_matches_distance(self):
        truck = Truck()
        start_x = truck.x
        for _ in range(120):
            truck.update(DT, throttle=1)
        self.assertAlmostEqual(truck.speed, 1.5)
        self.assertAlmostEqual(truck.x - start_x, 0.75)
        self.assertEqual(truck.y, 0)
        self.assertEqual(truck.heading, 0)

    def test_full_lock_follows_expected_circle_and_reverses_along_it(self):
        truck = Truck(TruckConfig(rolling_deceleration=0))
        truck.speed = 2
        truck.steering = truck.config.max_steering
        start_x, start_y = truck.x, truck.y
        radius = truck.config.minimum_turning_radius
        center_x, center_y = start_x, start_y + radius
        for _ in range(240):
            truck.update(DT, steering_input=1)
        self.assertGreater(truck.heading, 0)
        self.assertAlmostEqual(hypot(truck.x - center_x, truck.y - center_y), radius)
        truck.speed = -2
        for _ in range(240):
            truck.update(DT, steering_input=1)
        self.assertAlmostEqual(truck.x, start_x)
        self.assertAlmostEqual(truck.y, start_y)
        self.assertAlmostEqual(truck.heading, 0)

    def test_opposite_throttle_stops_before_reversing(self):
        truck = Truck()
        truck.speed = 2
        speeds = []
        for _ in range(240):
            truck.update(DT, throttle=-1)
            speeds.append(truck.speed)
        zero_index = speeds.index(0)
        self.assertTrue(all(v >= 0 for v in speeds[:zero_index]))
        self.assertLess(speeds[zero_index + 1], 0)

    def test_brakes_stop_without_accelerating_or_crossing_zero(self):
        for speed in (2, -2):
            truck = Truck()
            truck.speed = speed
            for _ in range(120):
                previous = abs(truck.speed)
                truck.update(DT, throttle=-1 if speed > 0 else 1, brake=True)
                self.assertLessEqual(abs(truck.speed), previous)
                self.assertGreaterEqual(truck.speed * speed, 0)
            self.assertEqual(truck.speed, 0)

    def test_coasting_and_steering_return_to_rest(self):
        truck = Truck()
        truck.speed = 1
        truck.steering = truck.config.max_steering
        for _ in range(480):
            truck.update(DT)
        self.assertEqual(truck.speed, 0)
        self.assertEqual(truck.steering, 0)

    def test_reset_centers_body_and_clears_motion(self):
        truck = Truck()
        truck.update(1, throttle=1, steering_input=-1)
        truck.reset()
        cfg = truck.config
        self.assertEqual(truck.local_to_world(cfg.length / 2 - cfg.rear_overhang, 0), (0, 0))
        self.assertEqual((truck.speed, truck.steering, truck.heading), (0, 0, 0))

    def test_invalid_geometry_is_rejected(self):
        for kwargs in ({"wheelbase": 10}, {"max_steering": pi / 2}, {"width": 0}):
            with self.assertRaises(ValueError):
                TruckConfig(**kwargs)


if __name__ == "__main__":
    unittest.main()
