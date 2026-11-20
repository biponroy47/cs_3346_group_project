"""Low-speed rigid-truck kinematics, independent of Pygame.

Position is the rear axle midpoint in metres. Angles are radians, with zero
heading pointing right and positive steering/heading turning counterclockwise.
Model reference: https://www.mathworks.com/help/robotics/ug/mobile-robot-kinematics-equations.html
"""

from dataclasses import dataclass, field
from math import atan2, cos, pi, sin, tan


@dataclass(frozen=True)
class TruckConfig:
    """Illustrative rigid-truck settings, not a calibrated real vehicle."""

    length: float = 8.0
    width: float = 2.5
    wheelbase: float = 4.5
    rear_overhang: float = 1.5
    max_steering: float = 35 * pi / 180
    steering_rate: float = 45 * pi / 180
    max_forward_speed: float = 6.0
    max_reverse_speed: float = 3.0
    acceleration: float = 1.5
    braking_deceleration: float = 3.0
    rolling_deceleration: float = 0.35

    def __post_init__(self):
        for name in (
            "length", "width", "wheelbase", "steering_rate",
            "max_forward_speed", "max_reverse_speed", "acceleration",
            "braking_deceleration",
        ):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if not 0 <= self.rear_overhang < self.length - self.wheelbase:
            raise ValueError("Both axles must lie within the truck body")
        if not 0 < self.max_steering < pi / 2:
            raise ValueError("max_steering must be between 0 and pi/2 radians")
        if self.rolling_deceleration < 0:
            raise ValueError("rolling_deceleration cannot be negative")

    @property
    def minimum_turning_radius(self):
        """Radius of the rear axle midpoint's path at full steering lock."""
        return self.wheelbase / tan(self.max_steering)


def move_towards(current, target, max_change):
    """Approach a value without overshooting it."""
    return current + max(-max_change, min(max_change, target - current))


@dataclass
class Truck:
    config: TruckConfig = field(default_factory=TruckConfig)
    x: float = field(init=False)
    y: float = field(init=False)
    heading: float = field(init=False)
    speed: float = field(init=False)
    steering: float = field(init=False)

    def __post_init__(self):
        self.reset()

    def reset(self):
        """Place the body center at (0, 0), facing right and stopped."""
        self.x = self.config.rear_overhang - self.config.length / 2
        self.y = 0.0
        self.heading = 0.0
        self.speed = 0.0
        self.steering = 0.0

    def local_to_world(self, forward, left):
        """Convert body coordinates relative to the rear axle to world metres."""
        return (
            self.x + forward * cos(self.heading) - left * sin(self.heading),
            self.y + forward * sin(self.heading) + left * cos(self.heading),
        )

    def update(self, dt, throttle=0.0, steering_input=0.0, brake=False):
        """Advance by dt seconds; control inputs range from -1 to +1.

        Positive throttle requests forward motion; negative requests reverse.
        Opposing throttle brakes to zero before accelerating the other way.
        Steering approaches its target gradually and returns to center when
        released. At rest the front wheels can turn, but the body cannot spin.
        """
        if dt < 0:
            raise ValueError("dt cannot be negative")
        if dt == 0:
            return
        cfg = self.config
        throttle = max(-1.0, min(1.0, throttle))
        steering_input = max(-1.0, min(1.0, steering_input))
        old_steering = self.steering
        self.steering = move_towards(
            self.steering, steering_input * cfg.max_steering, cfg.steering_rate * dt
        )

        old_speed = self.speed
        if brake or throttle * self.speed < 0:
            target_speed, rate = 0.0, cfg.braking_deceleration
        elif throttle == 0:
            target_speed, rate = 0.0, cfg.rolling_deceleration
        else:
            speed_limit = cfg.max_forward_speed if throttle > 0 else cfg.max_reverse_speed
            target_speed = throttle * speed_limit
            rate = cfg.acceleration
        self.speed = move_towards(self.speed, target_speed, rate * dt)

        distance = (old_speed + self.speed) * 0.5 * dt
        curvature = tan((old_steering + self.steering) * 0.5) / cfg.wheelbase
        new_heading = self.heading + distance * curvature
        if abs(curvature) < 1e-10:
            self.x += distance * cos(self.heading)
            self.y += distance * sin(self.heading)
        else:
            # Integrate an arc rather than stepping sideways or rotating in place.
            self.x += (sin(new_heading) - sin(self.heading)) / curvature
            self.y += (cos(self.heading) - cos(new_heading)) / curvature
        self.heading = atan2(sin(new_heading), cos(new_heading))
