"""Top-down truck parking simulator with human and live AI modes."""

import argparse
from math import cos, degrees, sin
import os

import pygame

from vehicle import Truck
from environment import (
    MAP_WIDTH_M, MAP_HEIGHT_M, advance_truck, create_scenario, load_map_definitions,
    truck_footprint,
    starting_truck,
)
from planner import ActionPlayer, HybridAStar, copy_truck
from attempts import AttemptRecords, DEFAULT_RECORD_PATH, comparison_key


WINDOW_SIZE = (960, 720)
PIXELS_PER_METRE = 20
MAP_TOP_LEFT = (
    (WINDOW_SIZE[0] - MAP_WIDTH_M * PIXELS_PER_METRE) // 2,
    (WINDOW_SIZE[1] - MAP_HEIGHT_M * PIXELS_PER_METRE) // 2,
)
TARGET_FPS = 60
SIMULATION_DT = 1 / 120

BACKGROUND = (240, 240, 240)
MAP_BACKGROUND = (35, 38, 42)
MAP_BORDER = (190, 190, 190)


class ParkingSimulator:
    """Own the window, events, coordinate conversion, and map drawing."""

    def __init__(self, browser_view=None, record_path=DEFAULT_RECORD_PATH):
        pygame.display.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption("CS3346 | Truck Parking Simulator")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 21)
        self.result_font = pygame.font.Font(None, 64)
        self.panel_font = pygame.font.Font(None, 32)
        self.small_font = pygame.font.Font(None, 18)
        self.truck = Truck()
        self.accumulator = 0.0
        self.focused = True
        self.maps = load_map_definitions()
        self.map_index = 0
        self.scenario = create_scenario(self.maps[0], self.truck.config)
        self.map_menu_open = False
        self.menu_selection = 0
        self.map_button = pygame.Rect(80, 24, 140, 30)
        self.map_panel = pygame.Rect(40, 14, 880, 692)
        self.map_close_button = pygame.Rect(828, 30, 66, 30)
        self.map_cards = [pygame.Rect(62 + (index % 3) * 284,
                                     117 + (index // 3) * 194, 264, 166)
                          for index in range(len(self.maps))]
        self.map_previews = [self.make_map_preview(definition) for definition in self.maps]
        self.run_result = None
        self.result_message = None
        self.mode = "human"
        self.records = AttemptRecords(record_path)
        self.attempt_started = False
        self.attempt_recorded = False
        self.driving_seconds = 0.0
        self.mode_button = pygame.Rect(600, 24, 140, 30)
        self.ai_phase = "ready"
        self.ai_paused = False
        self.planner = None
        self.ai_player = None
        self.preview_truck = None
        self.preview_player = None
        self.preview_accumulator = 0.0
        self.drive_accumulator = 0.0
        self.browser_view = browser_view
        self.browser_keys = set()
        self.map_rect = pygame.Rect(
            *MAP_TOP_LEFT,
            MAP_WIDTH_M * PIXELS_PER_METRE,
            MAP_HEIGHT_M * PIXELS_PER_METRE,
        )
        self.search_surface = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)

    def world_to_screen(self, x_m, y_m):
        """Convert metres to pixels; world (0, 0) is the map's center.

        World x increases right and world y increases up. Pygame screen y
        increases down, so invert it only here, at the drawing boundary.
        """
        return (
            round(self.map_rect.centerx + x_m * PIXELS_PER_METRE),
            round(self.map_rect.centery - y_m * PIXELS_PER_METRE),
        )

    @staticmethod
    def map_projection(rect):
        scale = min(rect.width / MAP_WIDTH_M, rect.height / MAP_HEIGHT_M)
        return lambda x, y: (round(rect.centerx + x * scale),
                             round(rect.centery - y * scale))

    def draw_scenario(self, surface, rect, scenario):
        """Use the same map geometry for the active view and every thumbnail."""
        project = self.map_projection(rect)
        pygame.draw.rect(surface, MAP_BACKGROUND, rect)
        pygame.draw.rect(surface, MAP_BORDER, rect, 1)
        scale = rect.width / MAP_WIDTH_M
        line_width = max(1, round(scale * 0.1))
        for marking in scenario.definition.decorations:
            corners = [project(*point) for point in marking.corners()]
            if marking.kind == "stall":
                pygame.draw.polygon(surface, (215, 217, 219), corners, line_width)
            else:
                pygame.draw.polygon(surface, (230, 195, 95) if marking.kind == "loading"
                                    else (218, 220, 222), corners)
        for obstacle in scenario.definition.obstacles:
            self.draw_obstacle(surface, project, obstacle, line_width)
        spot = scenario.parking
        if spot:
            corners = [project(*point) for point in spot.corners()]
            pygame.draw.polygon(surface, (255, 255, 255), corners, max(1, round(scale * 0.15)))

    @staticmethod
    def draw_obstacle(surface, project, obstacle, line_width):
        def point(x, y):
            return project(obstacle.x + x * cos(obstacle.heading) - y * sin(obstacle.heading),
                           obstacle.y + x * sin(obstacle.heading) + y * cos(obstacle.heading))
        def box(length, width, color, outline=0):
            pygame.draw.polygon(surface, color,
                                [point(x, y) for x, y in ((-length/2, -width/2),
                                 (length/2, -width/2), (length/2, width/2), (-length/2, width/2))], outline)
        kind = obstacle.kind
        length, width = obstacle.length, obstacle.width
        if kind.startswith("car_"):
            colors = {"car_blue": (65, 115, 150), "car_red": (155, 65, 61),
                      "car_silver": (164, 172, 179)}
            box(length, width, colors.get(kind, (110, 130, 145)))
            box(length, width, (22, 26, 29), line_width)
            for x in (-length * 0.24, length * 0.24):
                pygame.draw.line(surface, (30, 49, 60), point(x, -width*.38),
                                 point(x, width*.38), max(1, line_width*2))
        elif kind == "island":
            box(length, width, (183, 182, 172))
            box(max(.1, length-.5), max(.1, width-.5), (86, 114, 75))
        elif kind == "sidewalk":
            box(length, width, (177, 177, 169))
            box(length, width, (222, 219, 206), line_width)
        else:
            box(length, width, (151, 91, 62) if kind == "crate" else (122, 118, 111))
            box(length, width, (200, 151, 113) if kind == "crate" else (176, 172, 160), line_width)
            for fraction in (-.3, 0, .3):
                pygame.draw.line(surface, (94, 65, 49) if kind == "crate" else (143, 139, 130),
                                 point(length*fraction, -width*.43),
                                 point(length*fraction, width*.43), line_width)

    def draw_map(self):
        self.draw_scenario(self.screen, self.map_rect, self.scenario)

    def make_map_preview(self, definition):
        preview = pygame.Surface((192, 120))
        rect = preview.get_rect()
        self.draw_scenario(preview, rect, create_scenario(definition, self.truck.config))
        project = self.map_projection(rect)
        truck = starting_truck(definition, self.truck.config)
        pygame.draw.polygon(preview, (62, 132, 190),
                            [project(*point) for point in truck_footprint(truck)])
        front = truck.config.length - truck.config.rear_overhang
        pygame.draw.line(preview, (31, 58, 80),
                         project(*truck.local_to_world(front, -truck.config.width / 2)),
                         project(*truck.local_to_world(front, truck.config.width / 2)), 2)
        return preview

    def draw_truck(self, truck=None, preview=False):
        truck = self.truck if truck is None else truck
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
                  (255, 224, 183) if preview else (220, 225, 229), (65, 75, 85))
        rectangle(cab_start, front, -cfg.width / 2, cfg.width / 2,
                  (225, 142, 45) if preview else (62, 132, 190), (40, 72, 100))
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
        self.draw_timers()
        if self.mode == "ai":
            expanded = self.planner.expanded if self.planner else 0
            if self.ai_phase == "ready":
                ai_status = "AI ready - press Enter to start" if self.scenario.parking else "AI needs a parking target - select a parking map"
            elif self.ai_phase == "searching":
                ai_status = f"Searching: {expanded:,} states explored | Orange truck: candidate preview"
            elif self.ai_phase == "driving":
                action_index = self.ai_player.index + 1
                ai_status = f"Driving route: maneuver {min(action_index, len(self.ai_player.actions))}/{len(self.ai_player.actions)} | {expanded:,} states explored"
            else:
                ai_status = f"AI run finished | {expanded:,} states explored"
            if self.ai_paused:
                ai_status = "PAUSED - " + ai_status
            self.screen.blit(self.font.render(ai_status, True, (58, 102, 138)), (80, 94))
        else:
            timer_hint = "Timer starts on first drive. Paused while selecting maps or away from the window."
            self.screen.blit(self.small_font.render(timer_hint, True, (100, 100, 100)), (80, 94))
        controls = ("Enter: start / retry AI    Space: pause / resume    R: reset    F2: Human / AI"
                    if self.mode == "ai" else
                    "W / Up: forward    S / Down: reverse    A D / Left Right: steer    Space: brake    R: reset")
        self.screen.blit(self.font.render(controls, True, (70, 70, 70)), (80, 654))
        hint = ("Blue: actual truck. Orange: search preview. Map changes cancel the current search. Esc: quit."
                if self.mode == "ai" else
                "Release steering to straighten. Opposite direction brakes first. F2: AI mode. Esc: quit.")
        if self.records.error:
            hint = "Could not save timing records. Times remain available for this session."
        self.screen.blit(self.font.render(hint, True, (100, 100, 100)), (80, 680))

    @property
    def planning_seconds(self):
        return self.planner.compute_seconds if self.mode == "ai" and self.planner else 0.0

    def draw_timers(self):
        key = comparison_key(self.scenario, self.truck.config)
        human = self.records.latest_success(key, "human")
        ai = self.records.latest_success(key, "ai")
        for mode, saved, x in (("human", human, 80), ("ai", ai, 355)):
            if self.mode == mode:
                label = f"{mode.title()}: {self.driving_seconds:.2f} s"
                label += "  (" + (self.run_result or ("running" if self.attempt_started else "ready")) + ")"
            else:
                label = f"{mode.title()}: {saved['driving_seconds']:.2f} s (saved)" if saved else f"{mode.title()}: --"
            self.screen.blit(self.font.render(label, True, (43, 86, 119) if mode == "ai" else (55, 65, 75)), (x, 619))
        planning = self.planning_seconds if self.mode == "ai" else (ai['planning_seconds'] if ai else 0.0)
        label = f"AI planning: {planning:.2f} s"
        self.screen.blit(self.font.render(label, True, (80, 95, 108)), (650, 619))
        if human and ai:
            difference = ai['driving_seconds'] - human['driving_seconds']
            comparison = f"Last successful parks: AI {abs(difference):.2f} s {'slower' if difference > 0 else 'faster'} driving"
        else:
            comparison = "Comparing driving time on this map. AI planning is recorded separately."
        self.screen.blit(self.small_font.render(comparison, True, (95, 105, 115)), (80, 639))

    def draw_map_controls(self):
        def button(rect, label):
            hovered = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(self.screen, (224, 230, 235) if hovered else (255, 255, 255), rect)
            pygame.draw.rect(self.screen, (150, 155, 160), rect, 1)
            text = self.font.render(label, True, (45, 50, 55))
            self.screen.blit(text, text.get_rect(center=rect.center))

        button(self.map_button, "Select map")
        button(self.mode_button, "Mode: AI" if self.mode == "ai" else "Mode: Human")
        name = self.font.render(self.scenario.definition.name, True, (55, 60, 65))
        self.screen.blit(name, (235, 32))
        if self.map_menu_open:
            shade = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)
            shade.fill((25, 35, 45, 110))
            self.screen.blit(shade, (0, 0))
            pygame.draw.rect(self.screen, (246, 248, 250), self.map_panel, border_radius=12)
            title = self.panel_font.render("Select a map", True, (35, 45, 55))
            self.screen.blit(title, (62, 35))
            subtitle = "Fixed parking bays. Select a map to start a fresh attempt."
            self.screen.blit(self.font.render(subtitle, True, (80, 95, 108)), (62, 70))
            button(self.map_close_button, "Close")
            for row, label in enumerate(("1  BASIC / OPEN LOTS", "2  BUILDINGS / SHIPPING CRATES", "3  REALISTIC PARKING LOTS")):
                self.screen.blit(self.small_font.render(label, True, (70, 90, 106)), (62, 97 + row*194))
            for index, (definition, rect, preview) in enumerate(
                    zip(self.maps, self.map_cards, self.map_previews)):
                focused = index == self.menu_selection
                active = index == self.map_index
                pygame.draw.rect(self.screen, (228, 239, 249) if focused else (255, 255, 255),
                                 rect, border_radius=6)
                pygame.draw.rect(self.screen, (62, 132, 190) if focused else (190, 199, 207),
                                 rect, 2 if focused else 1, border_radius=6)
                label = self.font.render(definition.name + ("  *" if active else ""), True, (35, 45, 55))
                self.screen.blit(label, (rect.x + 12, rect.y + 12))
                self.screen.blit(preview, (rect.x + 36, rect.y + 34))
            hint = "White: target bay   Blue: truck   * Current map     Click or arrows + Enter to select. Esc: close."
            self.screen.blit(self.small_font.render(hint, True, (80, 95, 108)), (62, 685))

    def select_map(self, index):
        scenario = create_scenario(self.maps[index], self.truck.config)
        self.abandon_attempt()
        self.map_index = index
        self.scenario = scenario
        self.map_menu_open = False
        self.reset_truck()

    def reset_truck(self):
        self.abandon_attempt()
        self.truck.reset()
        self.truck.x, self.truck.y, self.truck.heading = self.scenario.definition.start
        self.driving_seconds = 0.0
        self.attempt_started = False
        self.attempt_recorded = False
        self.accumulator = 0.0
        self.run_result = None
        self.result_message = None
        self.planner = None
        self.ai_player = None
        self.preview_truck = None
        self.preview_player = None
        self.ai_phase = "ready"
        self.ai_paused = False
        self.preview_accumulator = self.drive_accumulator = 0.0
        self.search_surface.fill((0, 0, 0, 0))

    def set_mode(self, mode):
        if mode not in ("human", "ai"):
            raise ValueError("Mode must be human or ai")
        self.abandon_attempt()
        self.mode = mode
        self.map_menu_open = False
        self.browser_keys.clear()
        self.reset_truck()

    def save_attempt(self, result):
        if self.attempt_recorded:
            return
        self.records.record(self.scenario, self.truck.config, self.mode, result,
                            self.driving_seconds, self.planning_seconds)
        self.attempt_recorded = True

    def abandon_attempt(self):
        if self.attempt_started and not self.attempt_recorded:
            self.save_attempt("aborted")

    def start_ai(self):
        if self.mode != "ai" or self.scenario.parking is None:
            return
        self.planner = HybridAStar(self.truck, self.scenario)
        self.attempt_started = True
        self.ai_phase = "searching"
        self.ai_paused = False
        self.preview_truck = copy_truck(self.truck)

    def update_ai(self, elapsed):
        if (self.mode != "ai" or not self.focused or self.map_menu_open
                or self.run_result is not None or self.ai_paused):
            return
        if self.ai_phase == "searching":
            self.planner.step()
            while self.planner.new_edges:
                points = [self.world_to_screen(*point) for point in self.planner.new_edges.popleft()]
                pygame.draw.lines(self.search_surface, (128, 167, 194, 65), False, points, 1)
            if self.planner.status == "failed":
                self.ai_phase = "finished"
                self.finish_run("failure", self.planner.message)
                return
            if self.planner.status == "found":
                self.ai_player = ActionPlayer(self.planner.actions)
                self.ai_phase = "driving"
                self.preview_truck = None
                self.drive_accumulator = 0.0
                return
            # Replay a genuine current candidate while the incremental search
            # continues. This orange preview is separate from the actual truck.
            if self.preview_player is None:
                actions = self.planner.path_to()
                if actions:
                    self.preview_truck = copy_truck(self.planner.start)
                    self.preview_player = ActionPlayer(actions)
            if self.preview_player is not None:
                self.preview_accumulator += min(elapsed, 0.25)
                while self.preview_accumulator + 1e-12 >= SIMULATION_DT:
                    control = self.preview_player.next_control()
                    if control is None:
                        self.preview_player = None
                        self.preview_accumulator = 0.0
                        break
                    advance_truck(self.preview_truck, self.scenario, SIMULATION_DT, *control, False)
                    self.preview_accumulator = max(0.0, self.preview_accumulator - SIMULATION_DT)
        elif self.ai_phase == "driving":
            self.drive_accumulator += min(elapsed, 0.25)
            while self.drive_accumulator + 1e-12 >= SIMULATION_DT:
                control = self.ai_player.next_control()
                if control is None:
                    if self.scenario.is_parked(self.truck):
                        self.finish_run("success")
                    else:
                        self.finish_run("failure", "Route ended outside the parking zone. Reset to retry.")
                    return
                self.advance_simulation(SIMULATION_DT, *control, False, ai_control=True)
                self.drive_accumulator = max(0.0, self.drive_accumulator - SIMULATION_DT)
                if self.run_result is not None:
                    return

    def finish_run(self, result, message=None):
        if self.run_result is not None:
            return
        self.save_attempt(result)
        self.run_result = result
        self.result_message = message
        self.truck.speed = 0.0
        self.accumulator = 0.0
        if self.mode == "ai":
            self.ai_phase = "finished"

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
        message = self.result_message or ("The truck is completely inside the parking zone."
                                         if success else "You hit an object or the map boundary.")
        for text, y in (
            (message, panel.top + 105),
            (f"Driving: {self.driving_seconds:.2f} s" +
             (f"   |   AI planning: {self.planning_seconds:.2f} s" if self.mode == "ai" else
              "   |   " + ("Session time only" if self.records.error else "Time recorded")), panel.top + 136),
            ("Press Enter to continue or R to reset.", panel.top + 170),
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
                offsets = {pygame.K_LEFT: -1, pygame.K_RIGHT: 1,
                           pygame.K_UP: -3, pygame.K_DOWN: 3}
                if event.key in offsets:
                    self.menu_selection = (self.menu_selection + offsets[event.key]) % len(self.maps)
                elif event.key == pygame.K_RETURN:
                    self.select_map(self.menu_selection)
            elif event.key == pygame.K_r:
                self.reset_truck()
            elif event.key == pygame.K_F2:
                self.set_mode("ai" if self.mode == "human" else "human")
            elif event.key == pygame.K_SPACE and self.mode == "ai":
                if self.ai_phase in ("searching", "driving"):
                    self.ai_paused = not self.ai_paused
            elif event.key == pygame.K_RETURN and self.mode == "ai":
                if self.run_result is not None:
                    self.reset_truck()
                if self.ai_phase == "ready":
                    self.start_ai()
            elif event.key == pygame.K_RETURN and self.run_result is not None:
                # Begin a new attempt on the same map and parking target.
                self.reset_truck()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.map_button.collidepoint(event.pos):
                self.toggle_map_menu()
            elif self.map_menu_open:
                for index, rect in enumerate(self.map_cards):
                    if rect.collidepoint(event.pos):
                        self.select_map(index)
                        break
                if (self.map_close_button.collidepoint(event.pos)
                        or not self.map_panel.collidepoint(event.pos)):
                    self.map_menu_open = False
            elif self.mode_button.collidepoint(event.pos):
                self.set_mode("ai" if self.mode == "human" else "human")
        return True

    def draw(self):
        self.screen.fill(BACKGROUND)
        self.draw_map()
        self.screen.set_clip(self.map_rect.inflate(-2, -2))
        try:
            if self.mode == "ai" and self.planner is not None:
                self.screen.blit(self.search_surface, (0, 0))
                path = [self.world_to_screen(*point) for point in self.planner.path_points()]
                if len(path) > 1:
                    pygame.draw.lines(self.screen, (75, 133, 178), False, path, 2)
            self.draw_truck()
            if self.mode == "ai" and self.preview_truck is not None and self.ai_phase == "searching":
                self.draw_truck(self.preview_truck, preview=True)
        finally:
            self.screen.set_clip(None)
        self.draw_status()
        self.draw_result()
        self.draw_map_controls()
        pygame.display.flip()
        if self.browser_view is not None:
            self.browser_view.publish(self.screen)

    def advance_simulation(self, elapsed, throttle, steering, brake, *, ai_control=False):
        if self.mode == "ai" and not ai_control:
            return
        if self.map_menu_open or not self.focused or self.run_result is not None:
            return
        if self.scenario.is_parked(self.truck):
            self.finish_run("success")
            return
        if self.mode == "human" and throttle and not brake:
            self.attempt_started = True
        # Cap stalled frames to avoid a large jump after dragging the window.
        self.accumulator += min(elapsed, 0.25)
        # Tolerate rounding at an exact step boundary (e.g. a 144 Hz display).
        while self.accumulator + 1e-12 >= SIMULATION_DT:
            if self.attempt_started:
                self.driving_seconds += SIMULATION_DT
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
                if self.browser_view is not None:
                    for event in self.browser_view.drain_events():
                        self.handle_browser_event(event)
                for event in pygame.event.get():
                    if not self.handle_event(event):
                        running = False
                        break

                if not running:
                    break
                if self.focused:
                    if self.mode == "ai":
                        self.update_ai(elapsed)
                    else:
                        keys = pygame.key.get_pressed()
                        def held(*codes):
                            return any(keys[code] or code in self.browser_keys for code in codes)
                        throttle = int(held(pygame.K_w, pygame.K_UP)) - int(held(pygame.K_s, pygame.K_DOWN))
                        steering = int(held(pygame.K_a, pygame.K_LEFT)) - int(held(pygame.K_d, pygame.K_RIGHT))
                        self.advance_simulation(elapsed, throttle, steering, held(pygame.K_SPACE))
                self.draw()
        finally:
            self.abandon_attempt()
            pygame.quit()
            if self.browser_view is not None:
                self.browser_view.close()

    def handle_browser_event(self, event):
        key_codes = {"w": pygame.K_w, "a": pygame.K_a, "s": pygame.K_s,
                     "d": pygame.K_d, "r": pygame.K_r, "m": pygame.K_m,
                     "ArrowUp": pygame.K_UP, "ArrowDown": pygame.K_DOWN,
                     "ArrowLeft": pygame.K_LEFT, "ArrowRight": pygame.K_RIGHT,
                     " ": pygame.K_SPACE, "Enter": pygame.K_RETURN,
                     "Escape": pygame.K_ESCAPE, "F2": pygame.K_F2}
        kind = event.get("type")
        if kind in ("focus", "blur"):
            self.focused = kind == "focus"
            if not self.focused:
                self.browser_keys.clear()
                self.accumulator = 0.0
        elif kind == "click":
            try:
                x, y = float(event["x"]), float(event["y"])
                if 0 <= x <= WINDOW_SIZE[0] and 0 <= y <= WINDOW_SIZE[1]:
                    self.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y)))
            except (KeyError, ValueError, TypeError):
                return
        elif kind in ("keydown", "keyup"):
            key = event.get("key")
            code = key_codes.get(key) if isinstance(key, str) else None
            if code is None:
                return
            if kind == "keydown":
                self.browser_keys.add(code)
                if not self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=code)):
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
            else:
                self.browser_keys.discard(code)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="Run in a local browser instead of a native window")
    parser.add_argument("--port", type=int, default=8765, help="Local browser port (default: 8765)")
    args = parser.parse_args()
    view = None
    if args.browser:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        from browser_view import BrowserView

        try:
            view = BrowserView(args.port)
        except OSError as error:
            parser.error(f"Could not start browser view: {error}")
        print(f"Truck simulator: {view.url} (Ctrl+C to stop)", flush=True)
    try:
        ParkingSimulator(browser_view=view).run()
    except KeyboardInterrupt:
        pass
