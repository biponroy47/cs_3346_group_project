"""Top-down truck parking simulator with human and live AI modes."""

import argparse
import sys
from math import cos, degrees, sin
import os

import pygame

from vehicle import Truck
from environment import (
    MAP_CATEGORIES, advance_truck, create_scenario, load_map_definitions,
    truck_footprint,
    starting_truck,
)
from planner import (
    ActionPlayer, HybridAStar, UniformCostSearch, UCS_DISTANCE_PROGRESS_WEIGHT,
    UCS_ENTRANCE_ANGLE_REWARD_WEIGHT, UCS_GOAL_REWARD,
    UCS_ORIENTATION_REWARD_WEIGHT, copy_truck, restore, snapshot,
)
from attempts import AttemptRecords, DEFAULT_RECORD_PATH, comparison_key
from debuglog import RunLogger


WINDOW_SIZE = (1220, 740)
MAP_TOP_LEFT = (24, 112)
TARGET_FPS = 60
SIMULATION_DT = 1 / 120

BACKGROUND = (235, 239, 245)
PANEL = (255, 255, 255)
INK = (30, 44, 61)
MUTED = (104, 120, 137)
OUTLINE = (218, 225, 234)
ACCENT = (28, 133, 91)
MAP_BACKGROUND = (35, 38, 42)
MAP_BORDER = (190, 190, 190)


class ParkingSimulator:
    """Own the window, events, coordinate conversion, and map drawing."""

    def __init__(self, browser_view=None, record_path=DEFAULT_RECORD_PATH, logger=None):
        self.logger = logger or RunLogger()
        self.logger.event("startup.pygame.begin")
        pygame.display.init()
        pygame.font.init()
        self.screen = pygame.display.set_mode(WINDOW_SIZE)
        pygame.display.set_caption("CS3346 | Truck Parking Simulator")
        self.clock = pygame.time.Clock()
        # Use the host's UI typeface; Pygame's bundled font is the fallback.
        families = "sfprotext,segoeui,sourcesanspro,dejavusans,liberationsans"
        face = pygame.font.match_font(families)
        bold_face = pygame.font.match_font(families, bold=True)
        self.font = pygame.font.Font(face, 16)
        self.result_font = pygame.font.Font(bold_face, 48)
        self.panel_font = pygame.font.Font(bold_face, 24)
        self.small_font = pygame.font.Font(face, 13)
        self.category_font = pygame.font.Font(face, 12)
        self.key_font = pygame.font.Font(face, 12)
        self.truck = Truck()
        self.accumulator = 0.0
        self.focused = True
        self.maps = load_map_definitions()
        self.logger.event("scenario.catalog.loaded", count=len(self.maps), source="maps.json")
        self.map_index = 0
        self.map_scroll = [0] * len(MAP_CATEGORIES)
        self.categories = MAP_CATEGORIES
        self.category_index = 0
        self.category_maps = [tuple(i for i, item in enumerate(self.maps) if item.category == category)
                              for category in self.categories]
        self.scenario = create_scenario(self.maps[0], self.truck.config)
        self.logger.event("scenario.created", map_id=self.maps[0].id,
                          obstacles=len(self.scenario.definition.obstacles))
        self.truck = starting_truck(self.maps[0], self.truck.config)
        self.map_left_button = pygame.Rect(850, 68, 30, 30)
        self.map_right_button = pygame.Rect(1162, 68, 30, 30)
        self.category_buttons = [pygame.Rect(850 + i*114, 24, 110, 30)
                                 for i in range(len(self.categories))]
        self.map_scroll_track = pygame.Rect(1185, 140, 7, 500)
        self.scroll_drag_offset = None
        self.map_cards = [pygame.Rect(850, 140 + (self.category_maps[self.categories.index(item.category)].index(index) % 4)*128,
                                      326, 116)
                          for index, item in enumerate(self.maps)]
        self.map_comparison_keys = [comparison_key(create_scenario(item, self.truck.config), self.truck.config)
                                    for item in self.maps]
        self.map_previews = [self.make_map_preview(definition) for definition in self.maps]
        self.run_result = None
        self.result_message = None
        self.result_visible = True
        self.result_close_button = pygame.Rect(0, 0, 58, 24)
        self.mode = "human"
        self.ai_algorithm = "astar"
        self.records = AttemptRecords(record_path)
        self.attempt_started = False
        self.attempt_recorded = False
        self.attempt_algorithm = None
        self.driving_seconds = 0.0
        self.mode_button = pygame.Rect(624, 24, 200, 34)
        self.human_mode_button = pygame.Rect(624, 24, 100, 34)
        self.ai_mode_button = pygame.Rect(724, 24, 100, 34)
        self.ucs_button = pygame.Rect(500, 54, 82, 24)
        self.astar_button = pygame.Rect(586, 54, 112, 24)
        self.shift_keys = set()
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
        self.map_viewport = pygame.Rect(*MAP_TOP_LEFT, 800, 500)
        self.configure_map_view()
        self.search_surface = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)
        self.ghost_surface = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)
        self.ghost_surface.set_alpha(20)
        self.recent_ghost_surface = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)
        self.recent_ghost_surface.set_alpha(128)
        self.route_surface = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)
        self.route_surface.set_alpha(210)
        self.route_node_index = None
        self.preview_surface = pygame.Surface(WINDOW_SIZE, pygame.SRCALPHA)
        self.preview_surface.set_alpha(210)
        self.ghost_positions = []
        self.ghost_keys = set()
        self.ghost_node_index = 0
        self.logger.event("startup.ready", mode=self.mode, map_id=self.maps[self.map_index].id)

    def world_to_screen(self, x_m, y_m):
        """Convert metres to pixels; world (0, 0) is the map's center.

        World x increases right and world y increases up. Pygame screen y
        increases down, so invert it only here, at the drawing boundary.
        """
        return self.map_projection(self.map_rect, self.scenario.definition)(x_m, y_m)

    def configure_map_view(self):
        definition = self.scenario.definition
        self.map_rect = pygame.Rect(0, 0, round(definition.width*100), round(definition.height*100)).fit(self.map_viewport)

    @staticmethod
    def map_projection(rect, definition):
        scale = min(rect.width / definition.width, rect.height / definition.height)
        return lambda x, y: (round(rect.centerx + x * scale),
                             round(rect.centery - y * scale))

    def draw_scenario(self, surface, rect, scenario):
        """Use the same map geometry for the active view and every thumbnail."""
        definition = scenario.definition
        rect = pygame.Rect(0, 0, round(definition.width*100), round(definition.height*100)).fit(rect)
        project = self.map_projection(rect, definition)
        pygame.draw.rect(surface, MAP_BACKGROUND, rect)
        pygame.draw.rect(surface, MAP_BORDER, rect, 1)
        scale = min(rect.width / scenario.definition.width, rect.height / scenario.definition.height)
        line_width = max(1, round(scale * 0.1))
        for marking in scenario.definition.decorations:
            corners = [project(*point) for point in marking.corners()]
            if marking.kind == "road":
                pygame.draw.polygon(surface, (49, 52, 55), corners)
            elif marking.kind == "stall":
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
        elif kind in ("barrier", "wall"):
            box(length, width, (218, 178, 63) if kind == "barrier" else (125, 135, 145))
            box(length, width, (255, 220, 110) if kind == "barrier" else (185, 195, 205), line_width)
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
        preview = pygame.Surface((128, 80))
        preview.fill(BACKGROUND)
        rect = preview.get_rect()
        self.draw_scenario(preview, rect, create_scenario(definition, self.truck.config))
        project = self.map_projection(rect, definition)
        truck = starting_truck(definition, self.truck.config)
        pygame.draw.polygon(preview, (62, 132, 190),
                            [project(*point) for point in truck_footprint(truck)])
        front = truck.config.length - truck.config.rear_overhang
        pygame.draw.line(preview, (31, 58, 80),
                         project(*truck.local_to_world(front, -truck.config.width / 2)),
                         project(*truck.local_to_world(front, truck.config.width / 2)), 2)
        return preview

    def draw_truck(self, truck=None, preview=False, surface=None):
        truck = self.truck if truck is None else truck
        surface = self.screen if surface is None else surface
        cfg = truck.config
        rear = -cfg.rear_overhang
        front = cfg.length - cfg.rear_overhang
        cab_start = front - min(2.0, cfg.length * 0.3)

        def rectangle(start, end, bottom, top, color, outline=None):
            corners = [
                self.world_to_screen(*truck.local_to_world(x, y))
                for x, y in [(start, bottom), (end, bottom), (end, top), (start, top)]
            ]
            pygame.draw.polygon(surface, color, corners)
            if outline:
                pygame.draw.polygon(surface, outline, corners, 2)

        # Cargo body, blue cab, and windshield make the front easy to identify.
        rectangle(rear, cab_start, -cfg.width / 2, cfg.width / 2,
                  (255, 176, 70) if preview else (220, 225, 229),
                  (150, 82, 23) if preview else (65, 75, 85))
        rectangle(cab_start, front, -cfg.width / 2, cfg.width / 2,
                  (255, 143, 25) if preview else (62, 132, 190),
                  (150, 82, 23) if preview else (40, 72, 100))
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
                pygame.draw.polygon(surface, (35, 39, 44), corners)

    def label(self, text, position, *, font=None, color=INK, width=None):
        """Render labels within their panel, shortening long map descriptions."""
        font = font or self.font
        if width is not None and font.size(text)[0] > width:
            while text and font.size(text + "…")[0] > width:
                text = text[:-1]
            text += "…"
        self.screen.blit(font.render(text, True, color), position)

    def draw_panels(self):
        for rect in ((12, 12, 824, 92), (838, 12, 370, 655), (12, 620, 824, 47)):
            panel = pygame.Rect(rect)
            pygame.draw.rect(self.screen, (225, 231, 239), panel.move(0, 2), border_radius=12)
            pygame.draw.rect(self.screen, PANEL, panel, border_radius=12)
            pygame.draw.rect(self.screen, OUTLINE, panel, 1, border_radius=12)
        pygame.draw.rect(self.screen, (24, 30, 38), self.map_viewport.inflate(12, 12), border_radius=10)

    def draw_status(self):
        truck = self.truck
        direction = "Forward" if truck.speed > 0 else "Reverse" if truck.speed < 0 else "Stopped"
        status = f"{direction}   ·   {abs(truck.speed)*3.6:.1f} km/h   ·   Steering {degrees(truck.steering):+.0f}°"
        self.label(status, (24, 80), font=self.small_font, color=MUTED)
        if self.mode == "ai":
            expanded = self.planner.expanded if self.planner else 0
            if self.ai_phase == "ready":
                state = "Ready · Enter to plan a route"
            elif self.ai_phase == "searching":
                state = f"Planning · {expanded:,} states · orange = explored routes"
            elif self.ai_phase == "driving":
                state = f"Following route · maneuver {min(self.ai_player.index+1, len(self.ai_player.actions))}/{len(self.ai_player.actions)}"
            else:
                state = "Run finished · Enter to reset · H to view route"
            if self.ai_paused:
                state = "Paused · " + state
        else:
            state = "Drive with WASD · timer starts when you move"
        if self.records.error:
            state = "Timing records could not be saved · session times retained"
        self.label(state, (360, 80), font=self.small_font, color=ACCENT, width=450)
        self.draw_timers()

    def draw_keyboard_guide(self):
        """Compact keycaps show the spatial layout as well as each action."""
        pygame.draw.rect(self.screen, (29, 43, 60), (12, 674, 1196, 54), border_radius=10)

        def cap(text, x, y, width=22):
            rect = pygame.Rect(x, y, width, 20)
            pygame.draw.rect(self.screen, (51, 68, 88), rect.move(0, 1), border_radius=4)
            pygame.draw.rect(self.screen, (66, 84, 105), rect, border_radius=4)
            pygame.draw.rect(self.screen, (106, 125, 145), rect, 1, border_radius=4)
            if text in ("↑", "↓", "←", "→"):
                dx, dy = {"↑": (0, -1), "↓": (0, 1), "←": (-1, 0), "→": (1, 0)}[text]
                cx, cy = rect.center
                tip = (cx+dx*5, cy+dy*5)
                color = (246, 249, 252)
                pygame.draw.line(self.screen, color, (cx-dx*4, cy-dy*4), tip, 2)
                pygame.draw.lines(self.screen, color, False,
                                  [(tip[0]-dx*4-dy*3, tip[1]-dy*4+dx*3), tip,
                                   (tip[0]-dx*4+dy*3, tip[1]-dy*4-dx*3)], 2)
            else:
                surface = self.key_font.render(text, True, (246, 249, 252))
                self.screen.blit(surface, surface.get_rect(center=rect.center))

        def action(text, x, y=691):
            self.label(text, (x, y), font=self.key_font, color=(215, 225, 236))

        cap("W", 48, 679)
        for key, x in zip("ASD", (24, 48, 72)):
            cap(key, x, 702)
        action("Drive / steer", 104)
        cap("↑", 228, 679)
        for key, x in zip(("←", "↓", "→"), (204, 228, 252)):
            cap(key, x, 702)
        action("Up/down: Maps", 284, 682)
        action("Left/right: Categories", 284, 701)
        cap("Shift", 402, 690, 46)
        action("Human / AI", 456)
        cap("Space", 550, 690, 50)
        action("Pause / resume" if self.mode == "ai" else "Brake", 608)
        cap("Enter", 720, 690, 46)
        action("Start / retry", 774)
        cap("R", 868, 690)
        action("Reset", 898)
        cap("H", 958, 690)
        action("Result", 988)
        cap("Esc", 1062, 690, 34)
        action("Quit", 1104)

    @property
    def planning_seconds(self):
        return self.planner.compute_seconds if self.mode == "ai" and self.planner else 0.0

    def draw_timers(self):
        key = comparison_key(self.scenario, self.truck.config)
        human = self.records.latest_success(key, "human")
        ai = self.records.latest_success(key, "ai")
        for mode, saved, x in (("human", human, 24), ("ai", ai, 292)):
            if self.mode == mode:
                label = f"{mode.title()}: {self.driving_seconds:.2f} s"
                label += "  (" + (self.run_result or ("running" if self.attempt_started else "ready")) + ")"
            else:
                label = f"{mode.title()}: {saved['driving_seconds']:.2f} s (saved)" if saved else f"{mode.title()}: --"
            self.screen.blit(self.small_font.render(label, True, (43, 86, 119) if mode == "ai" else INK), (x, 628))
        planning = self.planning_seconds if self.mode == "ai" else (ai['planning_seconds'] if ai else 0.0)
        label = f"AI planning: {planning:.2f} s"
        self.screen.blit(self.small_font.render(label, True, MUTED), (575, 628))
        if human and ai:
            difference = ai['driving_seconds'] - human['driving_seconds']
            comparison = f"Last successful parks: AI {abs(difference):.2f} s {'slower' if difference > 0 else 'faster'} driving"
        else:
            comparison = "Comparing driving time on this map. AI planning is recorded separately."
        self.screen.blit(self.small_font.render(comparison, True, (95, 105, 115)), (24, 650))

    def draw_map_controls(self):
        self.label(self.scenario.definition.name, (24, 23), font=self.panel_font, width=575)
        self.label(self.scenario.definition.briefing, (24, 56), font=self.small_font, color=MUTED, width=580)
        for mode, rect, label in (("human", self.human_mode_button, "Human"), ("ai", self.ai_mode_button, "AI")):
            active = self.mode == mode
            pygame.draw.rect(self.screen, ACCENT if active else (239, 243, 248), rect, border_radius=8)
            self.label(label, (rect.centerx-self.font.size(label)[0]//2, rect.y+7), color=PANEL if active else MUTED)
        self.label("Shift to switch mode", (700, 61), font=self.category_font, color=MUTED)
        if self.mode == "ai":
            self.label("Planner", (440, 59), font=self.category_font, color=MUTED)
            for algorithm, rect, title in (("ucs", self.ucs_button, "UCS"),
                                           ("astar", self.astar_button, "Greedy A*")):
                active = self.ai_algorithm == algorithm
                center = (rect.x + 10, rect.centery)
                pygame.draw.circle(self.screen, ACCENT if active else MUTED, center, 7, 1)
                if active:
                    pygame.draw.circle(self.screen, ACCENT, center, 4)
                text = self.category_font.render(title, True, INK if active else MUTED)
                self.screen.blit(text, (rect.x + 22, rect.centery - text.get_height() // 2))

        for i, (rect, title) in enumerate(zip(self.category_buttons, ("Barrier bays", "Industrial", "Parking lot"))):
            active = i == self.category_index
            pygame.draw.rect(self.screen, ACCENT if active else (239, 243, 248), rect, border_radius=7)
            text = self.category_font.render(title, True, PANEL if active else MUTED)
            self.screen.blit(text, text.get_rect(center=rect.center))
        for rect, symbol in ((self.map_left_button, "‹"), (self.map_right_button, "›")):
            pygame.draw.rect(self.screen, (239, 243, 248), rect, border_radius=7)
            text = self.panel_font.render(symbol, True, INK)
            self.screen.blit(text, text.get_rect(center=rect.center))
        category = self.categories[self.category_index]
        text = self.font.render(category, True, INK)
        self.screen.blit(text, text.get_rect(center=(1021, 82)))
        count = len(self.category_maps[self.category_index])
        subtitle = f"CATEGORY {self.category_index+1} / {len(self.categories)}   ·   {count} MAPS   ·   BEST TIMES"
        self.label(subtitle, (864, 113), font=self.category_font, color=MUTED)
        for index in self.visible_map_indices:
            definition, preview = self.maps[index], self.map_previews[index]
            rect = self.map_cards[index]
            active = index == self.map_index
            pygame.draw.rect(self.screen, (235, 248, 241) if active else (247, 249, 252), rect, border_radius=9)
            pygame.draw.rect(self.screen, ACCENT if active else OUTLINE, rect, 2 if active else 1, border_radius=9)
            self.label(definition.name, (rect.x+10, rect.y+6), font=self.small_font,
                       color=ACCENT if active else INK, width=rect.width-20)
            self.screen.blit(preview, (rect.x+8, rect.y+29))
            for mode, y in (("human", 43), ("ai", 66)):
                best = self.records.best_success(self.map_comparison_keys[index], mode)
                value = f"{best['driving_seconds']:.2f} s" if best else "—"
                self.label(f"{'Human' if mode == 'human' else 'AI'}: {value}", (rect.x+151, rect.y+y),
                           font=self.small_font, color=INK)
            info = f"Level {definition.difficulty}  ·  {definition.width:g} × {definition.height:g} m"
            self.label(info, (rect.x+151, rect.y+92), font=self.category_font, color=MUTED)
        pygame.draw.rect(self.screen, (232, 237, 243), self.map_scroll_track, border_radius=4)
        pygame.draw.rect(self.screen, ACCENT, self.map_scroll_thumb, border_radius=4)
        first = self.map_scroll[self.category_index]
        count = f"{first+1}–{first+len(self.visible_map_indices)} of {count} maps · scroll or drag to browse"
        self.label(count, (850, 647), font=self.category_font, color=MUTED)

    @property
    def map_scroll_thumb(self):
        total = len(self.category_maps[self.category_index])
        track = self.map_scroll_track
        height = round(track.height * min(1, 4/max(1, total)))
        maximum = max(0, total-4)
        offset = round((track.height-height)*self.map_scroll[self.category_index]/maximum) if maximum else 0
        return pygame.Rect(track.x, track.y+offset, track.width, height)

    def begin_scroll_drag(self, position):
        hit_area = self.map_scroll_track.inflate(14, 0)
        if not hit_area.collidepoint(position):
            return False
        thumb = self.map_scroll_thumb
        if thumb.top <= position[1] < thumb.bottom:
            self.scroll_drag_offset = position[1]-thumb.y
        else:
            self.scroll_drag_offset = thumb.height/2
            self.drag_map_scroll(position[1])
        return True

    def drag_map_scroll(self, y):
        if self.scroll_drag_offset is None:
            return
        track, thumb = self.map_scroll_track, self.map_scroll_thumb
        travel = track.height-thumb.height
        maximum = max(0, len(self.category_maps[self.category_index])-4)
        if travel > 0:
            fraction = min(1, max(0, (y-self.scroll_drag_offset-track.y)/travel))
            self.map_scroll[self.category_index] = round(fraction*maximum)
            self.layout_map_cards()

    @property
    def visible_map_indices(self):
        start = self.map_scroll[self.category_index]
        return self.category_maps[self.category_index][start:start+4]

    def scroll_maps(self, offset):
        maximum = max(0, len(self.category_maps[self.category_index]) - 4)
        self.map_scroll[self.category_index] = min(maximum, max(0, self.map_scroll[self.category_index] + offset))
        self.layout_map_cards()

    def layout_map_cards(self):
        for row, index in enumerate(self.visible_map_indices):
            self.map_cards[index].y = 140 + row*128

    def ensure_map_visible(self, index):
        position = self.category_maps[self.category_index].index(index)
        start = self.map_scroll[self.category_index]
        if position < start:
            self.map_scroll[self.category_index] = position
        elif position >= start + 4:
            self.map_scroll[self.category_index] = position - 3
        self.layout_map_cards()

    def change_category(self, offset):
        # Browsing categories must not reset an active run or its timing.
        self.scroll_drag_offset = None
        self.category_index = (self.category_index + offset) % len(self.categories)
        self.layout_map_cards()

    def select_neighbor_map(self, offset):
        indices = self.category_maps[self.category_index]
        if self.map_index not in indices:
            index = 0 if offset > 0 else len(indices)-1
        else:
            index = (indices.index(self.map_index) + offset) % len(indices)
        if indices[index] != self.map_index:
            self.select_map(indices[index])

    def select_map(self, index):
        scenario = create_scenario(self.maps[index], self.truck.config)
        self.abandon_attempt()
        self.map_index = index
        self.category_index = self.categories.index(self.maps[index].category)
        self.scenario = scenario
        self.configure_map_view()
        self.ensure_map_visible(index)
        self.reset_truck()
        self.logger.event("scenario.selected", map_id=self.maps[index].id,
                          obstacles=len(scenario.definition.obstacles))

    def reset_truck(self):
        self.abandon_attempt()
        self.truck.reset()
        self.truck.x, self.truck.y, self.truck.heading = self.scenario.definition.start
        self.driving_seconds = 0.0
        self.attempt_started = False
        self.attempt_recorded = False
        self.attempt_algorithm = None
        self.accumulator = 0.0
        self.run_result = None
        self.result_message = None
        self.result_visible = True
        self.planner = None
        self.ai_player = None
        self.preview_truck = None
        self.preview_player = None
        self.ai_phase = "ready"
        self.ai_paused = False
        self.preview_accumulator = self.drive_accumulator = 0.0
        self.ghost_surface.fill((0, 0, 0, 0))
        self.recent_ghost_surface.fill((0, 0, 0, 0))
        self.route_surface.fill((0, 0, 0, 0))
        self.route_node_index = None
        self.ghost_positions.clear()
        self.ghost_keys.clear()
        self.ghost_node_index = 0
        self.search_surface.fill((0, 0, 0, 0))

    def set_mode(self, mode):
        if mode not in ("human", "ai"):
            raise ValueError("Mode must be human or ai")
        self.abandon_attempt()
        self.mode = mode
        self.browser_keys.clear()
        self.reset_truck()
        self.logger.event("controls.mode_changed", mode=mode)

    def save_attempt(self, result):
        if self.attempt_recorded:
            return
        self.records.record(self.scenario, self.truck.config, self.mode, result,
                            self.driving_seconds, self.planning_seconds,
                            algorithm=self.attempt_algorithm)
        self.attempt_recorded = True

    def abandon_attempt(self):
        if self.attempt_started and not self.attempt_recorded:
            self.save_attempt("aborted")

    def start_ai(self):
        if self.mode != "ai" or self.scenario.parking is None:
            return
        planner_type = UniformCostSearch if self.ai_algorithm == "ucs" else HybridAStar
        self.planner = planner_type(self.truck, self.scenario)
        self.logger.event("ai.search.started", algorithm=self.ai_algorithm,
                          map_id=self.scenario.definition.id,
                          max_nodes=self.planner.max_nodes, max_seconds=self.planner.max_seconds,
                          distance_progress_weight=(UCS_DISTANCE_PROGRESS_WEIGHT
                                                    if self.ai_algorithm == "ucs" else None),
                          orientation_reward_weight=(UCS_ORIENTATION_REWARD_WEIGHT
                                                     if self.ai_algorithm == "ucs" else None),
                          entrance_angle_reward_weight=(UCS_ENTRANCE_ANGLE_REWARD_WEIGHT
                                                        if self.ai_algorithm == "ucs" else None),
                          goal_reward=(UCS_GOAL_REWARD if self.ai_algorithm == "ucs" else None))
        self.attempt_started = True
        self.attempt_algorithm = "greedy_astar" if self.ai_algorithm == "astar" else "ucs"
        self.ai_phase = "searching"
        self.ai_paused = False
        self.preview_truck = copy_truck(self.truck)

    def retain_ghost(self, truck):
        """Keep every pose faintly visible, with a brighter recent copy."""
        state = snapshot(truck)
        key = tuple(round(value, 5) for value in state[:3] + state[4:])
        if key not in self.ghost_keys:
            self.ghost_keys.add(key)
            self.ghost_positions.append(state)
            self.draw_truck(truck, preview=True, surface=self.ghost_surface)
            self.draw_truck(truck, preview=True, surface=self.recent_ghost_surface)

    def highlight_latest_route(self):
        """Draw the current returned path above the older planning history."""
        if self.route_node_index == self.planner.best_index:
            return
        self.route_node_index = self.planner.best_index
        self.route_surface.fill((0, 0, 0, 0))
        truck = copy_truck(self.planner.start)
        indices = []
        index = self.planner.best_index
        while index is not None:
            indices.append(index)
            index = self.planner.nodes[index].parent
        for index in reversed(indices):
            restore(truck, self.planner.nodes[index].state)
            self.draw_truck(truck, preview=True, surface=self.route_surface)

    def collect_planning_ghosts(self):
        if self.ghost_node_index < len(self.planner.nodes) or self.planner.rejected_poses:
            # Age only when planning adds new routes, not while paused or driving.
            self.recent_ghost_surface.fill((255, 255, 255, 225),
                                           special_flags=pygame.BLEND_RGBA_MULT)
        truck = copy_truck(self.planner.start)
        for index in range(self.ghost_node_index, len(self.planner.nodes)):
            restore(truck, self.planner.nodes[index].state)
            self.retain_ghost(truck)
        self.ghost_node_index = len(self.planner.nodes)
        while self.planner.rejected_poses:
            restore(truck, self.planner.rejected_poses.popleft())
            self.retain_ghost(truck)
        self.highlight_latest_route()

    def update_ai(self, elapsed):
        if (self.mode != "ai" or not self.focused
                or self.run_result is not None or self.ai_paused):
            return
        if self.ai_phase == "searching":
            try:
                self.planner.step()
            except Exception as error:
                self.logger.exception("ai.search.error", error, algorithm=self.ai_algorithm,
                                      expanded=self.planner.expanded)
                self.finish_run("failure", f"Planner error: {error}")
                return
            self.logger.every("planner_batch", 100, "ai.search.progress",
                              status=self.planner.status, expanded=self.planner.expanded,
                              nodes=len(self.planner.nodes), frontier=len(self.planner.frontier),
                              pruned_actions=getattr(self.planner, "pruned_actions", 0),
                              compute_seconds=round(self.planner.compute_seconds, 3))
            self.collect_planning_ghosts()
            while self.planner.new_edges:
                points = [self.world_to_screen(*point) for point in self.planner.new_edges.popleft()]
                pygame.draw.lines(self.search_surface, (128, 167, 194, 65), False, points, 1)
            if self.planner.status == "failed":
                self.logger.event("ai.search.failed", reason=self.planner.message,
                                  expanded=self.planner.expanded)
                self.ai_phase = "finished"
                self.finish_run("failure", self.planner.message)
                return
            if self.planner.status == "found":
                self.logger.event("ai.search.found", expanded=self.planner.expanded,
                                  actions=len(self.planner.actions),
                                  planning_seconds=round(self.planner.compute_seconds, 3))
                if self.preview_truck is not None:
                    self.retain_ghost(self.preview_truck)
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
                        self.retain_ghost(self.preview_truck)
                        self.preview_player = None
                        self.preview_accumulator = 0.0
                        break
                    collision = advance_truck(self.preview_truck, self.scenario, SIMULATION_DT,
                                              *control, False, logger=self.logger)
                    self.preview_accumulator = max(0.0, self.preview_accumulator - SIMULATION_DT)
                    if collision:
                        self.retain_ghost(self.preview_truck)
                        self.preview_player = None
                        self.preview_accumulator = 0.0
                        break
        elif self.ai_phase == "driving":
            self.drive_accumulator += min(elapsed, 0.25)
            while self.drive_accumulator + 1e-12 >= SIMULATION_DT:
                control = self.ai_player.next_control()
                if control is None:
                    if self.scenario.is_parked(self.truck):
                        self.logger.event("ai.playback.completed", result="success",
                                          actions=self.ai_player.index)
                        self.finish_run("success")
                    else:
                        self.logger.event("ai.playback.incomplete", actions=self.ai_player.index,
                                          pose=snapshot(self.truck))
                        self.finish_run("failure", "Route ended outside the parking zone. Reset to retry.")
                    return
                self.advance_simulation(SIMULATION_DT, *control, False, ai_control=True)
                self.drive_accumulator = max(0.0, self.drive_accumulator - SIMULATION_DT)
                if self.run_result is not None:
                    return

    def finish_run(self, result, message=None):
        if self.run_result is not None:
            return
        if self.mode == "ai" and self.preview_truck is not None:
            self.retain_ghost(self.preview_truck)
        self.save_attempt(result)
        self.logger.event("run.outcome", result=result, message=message,
                          map_id=self.scenario.definition.id, mode=self.mode,
                          driving_seconds=round(self.driving_seconds, 4),
                          planning_seconds=round(self.planning_seconds, 4),
                          record_error=self.records.error)
        self.run_result = result
        self.result_message = message
        self.result_visible = True
        self.truck.speed = 0.0
        self.accumulator = 0.0
        if self.mode == "ai":
            self.ai_phase = "finished"

    def draw_result(self):
        if self.run_result is None or not self.result_visible:
            return
        success = self.run_result == "success"
        color = (35, 145, 70) if success else (190, 45, 45)
        overlay = pygame.Surface(self.map_rect.size, pygame.SRCALPHA)
        overlay.fill((255, 255, 255, 170))
        self.screen.blit(overlay, self.map_rect.topleft)
        panel = pygame.Rect(0, 0, 520, 220)
        panel.center = self.map_rect.center
        pygame.draw.rect(self.screen, (255, 255, 255), panel)
        pygame.draw.rect(self.screen, color, panel, 3)
        title = self.result_font.render("SUCCESS" if success else "FAILED", True, color)
        self.screen.blit(title, title.get_rect(center=(panel.centerx, panel.top + 50)))
        self.result_close_button.topleft = (panel.right - 70, panel.top + 12)
        pygame.draw.rect(self.screen, (235, 239, 242), self.result_close_button, border_radius=3)
        label = self.small_font.render("Close", True, (55, 65, 75))
        self.screen.blit(label, label.get_rect(center=self.result_close_button.center))
        message = self.result_message or ("The truck is completely inside the parking zone."
                                         if success else "You hit an object or the map boundary.")
        for text, y in (
            (message, panel.top + 105),
            (f"Driving: {self.driving_seconds:.2f} s" +
             (f"   |   AI planning: {self.planning_seconds:.2f} s" if self.mode == "ai" else
              "   |   " + ("Session time only" if self.records.error else "Time recorded")), panel.top + 136),
            ("Press Enter or R to reset. Enter again starts AI." if self.mode == "ai" else
             "Press Enter to continue or R to reset.", panel.top + 170),
            ("Close / H: view routes without resetting.", panel.top + 198),
        ):
            label = self.font.render(text, True, (65, 65, 65))
            self.screen.blit(label, label.get_rect(center=(panel.centerx, y)))

    def handle_event(self, event):
        """Return False only when the application should close."""
        if event.type == pygame.QUIT:
            self.logger.event("controls.quit", source="window")
            return False
        if event.type == pygame.MOUSEWHEEL:
            if pygame.mouse.get_pos()[0] >= 850:
                self.scroll_maps(-event.y)
        elif event.type == pygame.MOUSEMOTION:
            self.drag_map_scroll(event.pos[1])
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.scroll_drag_offset = None
        elif event.type == pygame.KEYUP and event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
            self.shift_keys.discard(event.key)
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.shift_keys.clear()
            self.scroll_drag_offset = None
            self.focused = False
            self.accumulator = 0.0
        elif event.type == pygame.WINDOWFOCUSGAINED:
            self.focused = True
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.logger.event("controls.quit", source="escape")
                return False
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                offset = 1 if event.key == pygame.K_RIGHT else -1
                self.change_category(offset)
            elif event.key in (pygame.K_UP, pygame.K_DOWN):
                self.select_neighbor_map(-1 if event.key == pygame.K_UP else 1)
            elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                if not self.shift_keys:
                    self.set_mode("ai" if self.mode == "human" else "human")
                self.shift_keys.add(event.key)
            elif event.key == pygame.K_r:
                self.reset_truck()
            elif event.key == pygame.K_h and self.run_result is not None:
                self.result_visible = not self.result_visible
            elif event.key == pygame.K_F2:
                self.set_mode("ai" if self.mode == "human" else "human")
            elif event.key == pygame.K_SPACE and self.mode == "ai":
                if self.ai_phase in ("searching", "driving"):
                    self.ai_paused = not self.ai_paused
                    self.logger.event("controls.ai_pause", paused=self.ai_paused,
                                      phase=self.ai_phase)
            elif event.key == pygame.K_RETURN and self.mode == "ai":
                if self.run_result is not None:
                    self.reset_truck()
                elif self.ai_phase == "ready":
                    self.start_ai()
            elif event.key == pygame.K_RETURN and self.run_result is not None:
                # Begin a new attempt on the same map and parking target.
                self.reset_truck()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if (self.run_result is not None and self.result_visible
                    and self.result_close_button.collidepoint(event.pos)):
                self.result_visible = False
            elif self.begin_scroll_drag(event.pos):
                pass
            elif any(rect.collidepoint(event.pos) for rect in self.category_buttons):
                target = next(i for i, rect in enumerate(self.category_buttons) if rect.collidepoint(event.pos))
                self.change_category(target-self.category_index)
            elif self.map_left_button.collidepoint(event.pos):
                self.change_category(-1)
            elif self.map_right_button.collidepoint(event.pos):
                self.change_category(1)
            elif self.human_mode_button.collidepoint(event.pos):
                if self.mode != "human":
                    self.set_mode("human")
            elif self.ai_mode_button.collidepoint(event.pos):
                if self.mode != "ai":
                    self.set_mode("ai")
            elif self.mode == "ai" and self.ucs_button.collidepoint(event.pos):
                if self.ai_algorithm != "ucs":
                    self.ai_algorithm = "ucs"
                    self.reset_truck()
                    self.logger.event("controls.algorithm_changed", algorithm="ucs")
            elif self.mode == "ai" and self.astar_button.collidepoint(event.pos):
                if self.ai_algorithm != "astar":
                    self.ai_algorithm = "astar"
                    self.reset_truck()
                    self.logger.event("controls.algorithm_changed", algorithm="astar")
            else:
                for index in self.visible_map_indices:
                    rect = self.map_cards[index]
                    if rect.collidepoint(event.pos) and index != self.map_index:
                        self.select_map(index)
                        break
        return True

    def draw(self):
        self.logger.every("render_frame", 600, "render.frame", mode=self.mode,
                          phase=self.ai_phase, size=WINDOW_SIZE)
        try:
            self._draw_frame()
        except Exception as error:
            self.logger.exception("render.error", error, mode=self.mode, phase=self.ai_phase)
            raise

    def _draw_frame(self):
        self.configure_map_view()
        self.screen.fill(BACKGROUND)
        self.draw_panels()
        self.draw_map()
        self.screen.set_clip(self.map_rect.inflate(-2, -2))
        try:
            if self.mode == "ai" and self.planner is not None:
                self.screen.blit(self.search_surface, (0, 0))
                path = [self.world_to_screen(*point) for point in self.planner.path_points()]
                if len(path) > 1:
                    pygame.draw.lines(self.screen, (75, 133, 178), False, path, 2)
            if self.mode == "ai":
                self.screen.blit(self.ghost_surface, (0, 0))
                self.screen.blit(self.recent_ghost_surface, (0, 0))
                self.screen.blit(self.route_surface, (0, 0))
                if self.preview_truck is not None and self.ai_phase == "searching":
                    self.preview_surface.fill((0, 0, 0, 0))
                    self.draw_truck(self.preview_truck, preview=True, surface=self.preview_surface)
                    self.screen.blit(self.preview_surface, (0, 0))
            self.draw_truck()
        finally:
            self.screen.set_clip(None)
        self.draw_status()
        self.draw_result()
        self.draw_map_controls()
        self.draw_keyboard_guide()
        pygame.display.flip()
        if self.browser_view is not None:
            self.browser_view.publish(self.screen)
            self.logger.every("browser_publish", 300, "browser.frame_published")

    def advance_simulation(self, elapsed, throttle, steering, brake, *, ai_control=False):
        if self.mode == "ai" and not ai_control:
            return
        if not self.focused or self.run_result is not None:
            return
        if self.scenario.is_parked(self.truck):
            self.finish_run("success")
            return
        self.logger.every("control_state", 600, "controls.simulation_state",
                          source="ai" if ai_control else "human",
                          throttle=throttle, steering=steering, brake=brake,
                          pose=snapshot(self.truck), phase=self.ai_phase)
        if self.mode == "human" and throttle and not brake:
            self.attempt_started = True
        # Cap stalled frames to avoid a large jump after dragging the window.
        self.accumulator += min(elapsed, 0.25)
        # Tolerate rounding at an exact step boundary (e.g. a 144 Hz display).
        while self.accumulator + 1e-12 >= SIMULATION_DT:
            if self.attempt_started:
                self.driving_seconds += SIMULATION_DT
            try:
                collision = advance_truck(self.truck, self.scenario, SIMULATION_DT,
                                          throttle, steering, brake, logger=self.logger)
            except Exception as error:
                self.logger.exception("simulation.motion.error", error, throttle=throttle,
                                      steering=steering, brake=brake, pose=snapshot(self.truck))
                raise
            if collision:
                self.logger.event("environment.collision", map_id=self.scenario.definition.id,
                                  pose=snapshot(self.truck), throttle=throttle,
                                  steering=steering, ai_control=ai_control)
                self.finish_run("failure")
                return
            if self.scenario.is_parked(self.truck):
                self.finish_run("success")
                return
            self.accumulator = max(0.0, self.accumulator - SIMULATION_DT)

    def run(self):
        """Render at up to 60 FPS and simulate with a fixed 1/120-second step."""
        running = True
        self.logger.event("application.loop.started", fps=TARGET_FPS,
                          simulation_dt=SIMULATION_DT,
                          view="browser" if self.browser_view else "native")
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
                        throttle = int(held(pygame.K_w)) - int(held(pygame.K_s))
                        steering = int(held(pygame.K_a)) - int(held(pygame.K_d))
                        self.advance_simulation(elapsed, throttle, steering, held(pygame.K_SPACE))
                self.draw()
        except Exception as error:
            self.logger.exception("application.loop.error", error, mode=self.mode,
                                  phase=self.ai_phase, map_id=self.scenario.definition.id)
            raise
        finally:
            self.logger.event("application.loop.stopped", mode=self.mode, phase=self.ai_phase)
            self.abandon_attempt()
            pygame.quit()
            if self.browser_view is not None:
                self.browser_view.close()
            self.logger.close("error" if sys.exc_info()[0] else "stopped")

    def handle_browser_event(self, event):
        key_codes = {"w": pygame.K_w, "a": pygame.K_a, "s": pygame.K_s,
                     "d": pygame.K_d, "r": pygame.K_r, "h": pygame.K_h,
                     "ArrowUp": pygame.K_UP, "ArrowDown": pygame.K_DOWN,
                     "ArrowLeft": pygame.K_LEFT, "ArrowRight": pygame.K_RIGHT,
                     " ": pygame.K_SPACE, "Enter": pygame.K_RETURN,
                     "Escape": pygame.K_ESCAPE, "F2": pygame.K_F2, "Shift": pygame.K_LSHIFT}
        kind = event.get("type")
        if kind in ("focus", "blur"):
            self.focused = kind == "focus"
            if not self.focused:
                self.browser_keys.clear()
                self.scroll_drag_offset = None
                self.shift_keys.clear()
                self.accumulator = 0.0
        elif kind == "wheel":
            try:
                if float(event.get("x", 0)) >= 850:
                    self.scroll_maps(1 if float(event.get("dy", 0)) > 0 else -1)
            except (ValueError, TypeError):
                return
        elif kind in ("pointerdown", "pointermove", "pointerup"):
            try:
                x, y = float(event["x"]), float(event["y"])
                if kind == "pointerup":
                    self.scroll_drag_offset = None
                elif kind == "pointerdown":
                    self.begin_scroll_drag((x, y))
                else:
                    self.drag_map_scroll(y)
            except (KeyError, ValueError, TypeError):
                return
        elif kind == "click":
            try:
                x, y = float(event["x"]), float(event["y"])
                if 0 <= x <= WINDOW_SIZE[0] and 0 <= y <= WINDOW_SIZE[1]:
                    self.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(x, y)))
                    self.scroll_drag_offset = None
            except (KeyError, ValueError, TypeError):
                return
        elif kind in ("keydown", "keyup"):
            key = event.get("key")
            code = key_codes.get(key) if isinstance(key, str) else None
            if code is None:
                return
            if kind == "keydown":
                if code not in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN, pygame.K_LSHIFT, pygame.K_RSHIFT):
                    self.browser_keys.add(code)
                if not self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=code)):
                    pygame.event.post(pygame.event.Event(pygame.QUIT))
            else:
                self.browser_keys.discard(code)
                self.handle_event(pygame.event.Event(pygame.KEYUP, key=code))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="Run in a local browser instead of a native window")
    parser.add_argument("--port", type=int, default=8765, help="Local browser port (default: 8765)")
    args = parser.parse_args()
    logger = RunLogger()
    logger.event("startup.arguments", browser=args.browser, port=args.port)
    view = None
    if args.browser:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        from browser_view import BrowserView

        try:
            view = BrowserView(args.port)
        except OSError as error:
            logger.exception("browser.start.error", error, port=args.port)
            logger.close("startup_error")
            parser.error(f"Could not start browser view: {error}")
        logger.event("browser.started", url=view.url)
        print(f"Truck simulator: {view.url} (Ctrl+C to stop)", flush=True)
    try:
        ParkingSimulator(browser_view=view, logger=logger).run()
    except KeyboardInterrupt:
        logger.event("application.interrupted", source="keyboard")
        logger.close("interrupted")
    except Exception as error:
        logger.exception("startup.error", error)
        logger.close("error")
        if view is not None:
            view.close()
        raise
