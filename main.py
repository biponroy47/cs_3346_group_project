"""Top-down truck parking simulator with manual driving controls."""

from math import cos, degrees, sin

import pygame

from vehicle import Truck
from environment import (
    MAP_WIDTH_M, MAP_HEIGHT_M, advance_truck, create_scenario, load_map_definitions,
)


WINDOW_SIZE = (960, 720)
PIXELS_PER_METRE = 20
MAP_TOP_LEFT = (
    (WINDOW_SIZE[0] - MAP_WIDTH_M * PIXELS_PER_METRE) // 2,
    (WINDOW_SIZE[1] - MAP_HEIGHT_M * PIXELS_PER_METRE) // 2,
)
TARGET_FPS = 60
SIMULATION_DT = 1 / 120

BACKGROUND = (240, 240, 240)
MAP_BACKGROUND = (255, 255, 255)
MAP_BORDER = (190, 190, 190)


class ParkingSimulator:
    """Own the window, events, coordinate conversion, and map drawing."""

    def __init__(self):
        pygame.display.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption("CS3346 | Truck Parking Simulator")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 21)
        self.result_font = pygame.font.Font(None, 64)
        self.truck = Truck()
        self.accumulator = 0.0
        self.focused = True
        self.maps = load_map_definitions()
        self.map_index = 0
        self.scenario = create_scenario(self.maps[0], self.truck.config)
        self.map_menu_open = False
        self.menu_selection = 0
        self.map_button = pygame.Rect(80, 24, 140, 30)
        self.new_spot_button = pygame.Rect(760, 24, 120, 30)
        self.menu_rows = [pygame.Rect(80, 60 + index * 34, 360, 34)
                          for index in range(len(self.maps))]
        self.run_result = None
        self.map_rect = pygame.Rect(
            *MAP_TOP_LEFT,
            MAP_WIDTH_M * PIXELS_PER_METRE,
            MAP_HEIGHT_M * PIXELS_PER_METRE,
        )

    def world_to_screen(self, x_m, y_m):
        """Convert metres to pixels; world (0, 0) is the map's center.

        World x increases right and world y increases up. Pygame screen y
        increases down, so invert it only here, at the drawing boundary.
        """
        return (
            round(self.map_rect.centerx + x_m * PIXELS_PER_METRE),
            round(self.map_rect.centery - y_m * PIXELS_PER_METRE),
        )

    def draw_map(self):
        pygame.draw.rect(self.screen, MAP_BACKGROUND, self.map_rect)
        pygame.draw.rect(self.screen, MAP_BORDER, self.map_rect, 1)
        for obstacle in self.scenario.definition.obstacles:
            corners = [self.world_to_screen(*point) for point in obstacle.corners()]
            pygame.draw.polygon(self.screen, (185, 189, 193), corners)
            pygame.draw.polygon(self.screen, (105, 110, 115), corners, 2)
        spot = self.scenario.parking
        if spot:
            corners = [self.world_to_screen(*point) for point in spot.corners()]
            pygame.draw.polygon(self.screen, (239, 249, 241), corners)
            pygame.draw.polygon(self.screen, (62, 150, 86), corners, 2)
            # Arrow marks the intended truck heading, without coordinate labels.
            def spot_point(forward, left):
                return self.world_to_screen(
                    spot.x + forward * cos(spot.heading) - left * sin(spot.heading),
                    spot.y + forward * sin(spot.heading) + left * cos(spot.heading),
                )
            pygame.draw.line(self.screen, (62, 150, 86),
                             spot_point(-1, 0), spot_point(1, 0), 2)
            pygame.draw.lines(self.screen, (62, 150, 86), False,
                              [spot_point(0.4, 0.45), spot_point(1, 0),
                               spot_point(0.4, -0.45)], 2)

    def draw_truck(self):
        truck = self.truck
        cfg = truck.config
        rear = -cfg.rear_overhang
        front = cfg.length - cfg.rear_overhang
        cab_start = front - min(2.0, cfg.length * 0.3)

        def rectangle(start, end, bottom, top, color, outline=None):
            corners = [
                self.world_to_screen(*truck.local_to_world(x, y))
                for x, y in [(start, bottom), (end, bottom), (end, top), (start, top)]
            ]
            pygame.draw.polygon(self.screen, color, corners)
            if outline:
                pygame.draw.polygon(self.screen, outline, corners, 2)

        # Cargo body, blue cab, and windshield make the front easy to identify.
        rectangle(rear, cab_start, -cfg.width / 2, cfg.width / 2,
                  (220, 225, 229), (65, 75, 85))
        rectangle(cab_start, front, -cfg.width / 2, cfg.width / 2,
                  (62, 132, 190), (40, 72, 100))
        rectangle(front - 0.65, front - 0.25, -cfg.width * 0.38, cfg.width * 0.38,
                  (31, 58, 80))
        rectangle(rear + 0.12, rear + 0.24, -cfg.width * 0.43, cfg.width * 0.43,
                  (125, 137, 145))

        # Wheels rotate with the body; the front pair also shows steering input.
        wheel_length = min(0.8, cfg.wheelbase * 0.25)
        wheel_width = min(0.26, cfg.width * 0.1)
        for axle_x in (0.0, cfg.wheelbase):
            angle = truck.steering if axle_x else 0.0
            for side in (-1, 1):
                wheel_y = side * (cfg.width / 2 - wheel_length * 0.45)
                corners = []
                for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
                    dx, dy = x * wheel_length / 2, y * wheel_width / 2
                    local_x = axle_x + dx * cos(angle) - dy * sin(angle)
                    local_y = wheel_y + dx * sin(angle) + dy * cos(angle)
                    corners.append(self.world_to_screen(*truck.local_to_world(local_x, local_y)))
                pygame.draw.polygon(self.screen, (35, 39, 44), corners)

    def draw_status(self):
        truck = self.truck
        direction = "Forward" if truck.speed > 0 else "Reverse" if truck.speed < 0 else "Stopped"
        status = (
            f"{direction}   |   {abs(truck.speed) * 3.6:.1f} km/h   |   "
            f"Steering: {degrees(truck.steering):+.0f} deg"
        )
        self.screen.blit(self.font.render(status, True, (70, 70, 70)), (80, 70))
        controls = "W / Up: forward    S / Down: reverse    A D / Left Right: steer    Space: brake    R: reset"
        self.screen.blit(self.font.render(controls, True, (70, 70, 70)), (80, 640))
        hint = "Release steering to straighten. Opposite direction brakes first. Esc: quit."
        self.screen.blit(self.font.render(hint, True, (100, 100, 100)), (80, 665))

    def draw_map_controls(self):
        def button(rect, label):
            hovered = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(self.screen, (224, 230, 235) if hovered else (255, 255, 255), rect)
            pygame.draw.rect(self.screen, (150, 155, 160), rect, 1)
            text = self.font.render(label, True, (45, 50, 55))
            self.screen.blit(text, text.get_rect(center=rect.center))

        button(self.map_button, "Select map")
        name = self.font.render(self.scenario.definition.name, True, (55, 60, 65))
        self.screen.blit(name, (235, 32))
        if self.scenario.definition.random_parking:
            button(self.new_spot_button, "New spot")
        if self.map_menu_open:
            for index, (definition, rect) in enumerate(zip(self.maps, self.menu_rows)):
                highlighted = index == self.menu_selection or rect.collidepoint(pygame.mouse.get_pos())
                pygame.draw.rect(self.screen, (224, 236, 245) if highlighted else (255, 255, 255), rect)
                pygame.draw.rect(self.screen, (170, 175, 180), rect, 1)
                prefix = "> " if index == self.map_index else "  "
                label = self.font.render(prefix + definition.name, True, (40, 45, 50))
                self.screen.blit(label, (rect.x + 10, rect.y + 10))

    def select_map(self, index, seed=None):
        scenario = create_scenario(self.maps[index], self.truck.config, seed)
        self.map_index = index
        self.scenario = scenario
        self.map_menu_open = False
        self.reset_truck()

    def reset_truck(self):
        self.truck.reset()
        self.accumulator = 0.0
        self.run_result = None

    def finish_run(self, result):
        self.run_result = result
        self.truck.speed = 0.0
        self.accumulator = 0.0

    def draw_result(self):
        if self.run_result is None:
            return
        success = self.run_result == "success"
        color = (35, 145, 70) if success else (190, 45, 45)
        overlay = pygame.Surface(self.map_rect.size, pygame.SRCALPHA)
        overlay.fill((255, 255, 255, 170))
        self.screen.blit(overlay, self.map_rect.topleft)
        panel = pygame.Rect(0, 0, 520, 200)
        panel.center = self.map_rect.center
        pygame.draw.rect(self.screen, (255, 255, 255), panel)
        pygame.draw.rect(self.screen, color, panel, 3)
        title = self.result_font.render("SUCCESS" if success else "FAILED", True, color)
        self.screen.blit(title, title.get_rect(center=(panel.centerx, panel.top + 50)))
        message = ("The truck is completely inside the parking zone."
                   if success else "You hit an object or the map boundary.")
        for text, y in (
            (message, panel.top + 105),
            ("Press Enter to continue or R to reset.", panel.top + 150),
        ):
            label = self.font.render(text, True, (65, 65, 65))
            self.screen.blit(label, label.get_rect(center=(panel.centerx, y)))

    def toggle_map_menu(self):
        self.map_menu_open = not self.map_menu_open
        self.menu_selection = self.map_index
        self.accumulator = 0.0

    def handle_event(self, event):
        """Return False only when the application should close."""
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.WINDOWFOCUSLOST:
            self.focused = False
            self.accumulator = 0.0
        elif event.type == pygame.WINDOWFOCUSGAINED:
            self.focused = True
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                if self.map_menu_open:
                    self.map_menu_open = False
                else:
                    return False
            elif event.key == pygame.K_m:
                self.toggle_map_menu()
            elif self.map_menu_open:
                if event.key in (pygame.K_UP, pygame.K_DOWN):
                    self.menu_selection = (self.menu_selection +
                                           (1 if event.key == pygame.K_DOWN else -1)) % len(self.maps)
                elif event.key == pygame.K_RETURN:
                    self.select_map(self.menu_selection)
            elif event.key == pygame.K_r:
                self.reset_truck()
            elif event.key == pygame.K_RETURN and self.run_result is not None:
                # Begin a new attempt on the same map and parking target.
                self.reset_truck()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.map_button.collidepoint(event.pos):
                self.toggle_map_menu()
            elif self.map_menu_open:
                for index, rect in enumerate(self.menu_rows):
                    if rect.collidepoint(event.pos):
                        self.select_map(index)
                        break
                self.map_menu_open = False
            elif (self.scenario.definition.random_parking
                  and self.new_spot_button.collidepoint(event.pos)):
                self.select_map(self.map_index)
        return True

    def draw(self):
        self.screen.fill(BACKGROUND)
        self.draw_map()
        self.screen.set_clip(self.map_rect.inflate(-2, -2))
        try:
            self.draw_truck()
        finally:
            self.screen.set_clip(None)
        self.draw_status()
        self.draw_result()
        self.draw_map_controls()
        pygame.display.flip()

    def advance_simulation(self, elapsed, throttle, steering, brake):
        if self.map_menu_open or not self.focused or self.run_result is not None:
            return
        if self.scenario.is_parked(self.truck):
            self.finish_run("success")
            return
        # Cap stalled frames to avoid a large jump after dragging the window.
        self.accumulator += min(elapsed, 0.25)
        # Tolerate rounding at an exact step boundary (e.g. a 144 Hz display).
        while self.accumulator + 1e-12 >= SIMULATION_DT:
            if advance_truck(self.truck, self.scenario, SIMULATION_DT, throttle, steering, brake):
                self.finish_run("failure")
                return
            if self.scenario.is_parked(self.truck):
                self.finish_run("success")
                return
            self.accumulator = max(0.0, self.accumulator - SIMULATION_DT)

    def run(self):
        """Render at up to 60 FPS and simulate with a fixed 1/120-second step."""
        running = True
        try:
            while running:
                elapsed = self.clock.tick(TARGET_FPS) / 1000.0
                for event in pygame.event.get():
                    if not self.handle_event(event):
                        running = False
                        break

                if not running:
                    break
                if self.focused:
                    keys = pygame.key.get_pressed()
                    throttle = int(keys[pygame.K_w] or keys[pygame.K_UP]) - int(
                        keys[pygame.K_s] or keys[pygame.K_DOWN]
                    )
                    steering = int(keys[pygame.K_a] or keys[pygame.K_LEFT]) - int(
                        keys[pygame.K_d] or keys[pygame.K_RIGHT]
                    )
                    self.advance_simulation(elapsed, throttle, steering, keys[pygame.K_SPACE])
                self.draw()
        finally:
            pygame.quit()


if __name__ == "__main__":
    ParkingSimulator().run()
