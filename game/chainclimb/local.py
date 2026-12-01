"""Pygame front end. Wall-clock timing is confined to this module."""


from functools import lru_cache
from pathlib import Path

import pygame

from .controllers import RecordedController, resolve_actions
from .replay import Recorder, outcome
from .simulation import (
    Action, GATE_HOLD_STEPS, GRID_CELL, GRID_RADIUS, PHYSICS_DT, PLAYER_RADIUS, TICKS_PER_STEP,
)


ART_DIR = Path(__file__).with_name("assets") / "cableway"


class CablewayArt:
    def __init__(self, level):
        self.backdrop = pygame.image.load(ART_DIR / "mountain-cableway.jpg")
        self.players = tuple(pygame.image.load(ART_DIR / f"{color}-bot.png")
                             for color in ("amber", "teal"))
        material = "concrete-ledge" if level in ("tower_01", "lab") else "steel-catwalk"
        self.platform = pygame.image.load(ART_DIR / f"{material}.png")
        self.gate = pygame.image.load(ART_DIR / "safety-gate.png")
        self.background = lru_cache(maxsize=1)(self._background)
        self.scaled = lru_cache(maxsize=64)(pygame.transform.smoothscale)

    def _background(self, width, height):
        # Overscan leaves room for slow camera motion.
        scale = max((width + 96) / self.backdrop.get_width(),
                    (height + 48) / self.backdrop.get_height())
        size = tuple(round(dimension * scale) for dimension in self.backdrop.get_size())
        return pygame.transform.smoothscale(self.backdrop, size)

    def draw_background(self, surface, center_x, center_y):
        width, height = surface.get_size()
        backdrop = self.background(width, height)
        offset_x = round(44 * center_x / (abs(center_x) + 420))
        offset_y = round(20 * center_y / (abs(center_y) + 240))
        surface.blit(backdrop, ((width - backdrop.get_width()) // 2 - offset_x,
                                (height - backdrop.get_height()) // 2 + offset_y))

    def draw_platform(self, surface, rect, scale):
        visible = rect.clip(surface.get_rect())
        if not visible:
            return
        pygame.draw.rect(surface, (43, 48, 50), visible)
        panel_height = min(rect.height, max(1, round(66 * scale)))
        panel_width = max(1, round(320 * scale))
        panel = self.scaled(self.platform, (panel_width, panel_height))
        first = rect.left + ((visible.left - rect.left) // panel_width) * panel_width
        for x in range(first, visible.right, panel_width):
            surface.blit(panel, (x, rect.top),
                         (0, 0, min(panel_width, rect.right - x), panel_height))
        pygame.draw.line(surface, (207, 208, 184), rect.topleft, rect.topright, 2)

    def draw_gate(self, surface, rect):
        visible = rect.clip(surface.get_rect())
        if not visible:
            return
        pygame.draw.rect(surface, (74, 55, 41), visible)
        panel_height = min(rect.height, max(1, round(rect.width * 2.4)))
        panel = self.scaled(self.gate, (rect.width, panel_height))
        first = rect.top + ((visible.top - rect.top) // panel_height) * panel_height
        for y in range(first, visible.bottom, panel_height):
            surface.blit(panel, (rect.left, y),
                         (0, 0, rect.width, min(panel_height, rect.bottom - y)))

    def draw_player(self, surface, index, center, radius):
        sprite = self.scaled(self.players[index], (2 * radius, 2 * radius))
        surface.blit(sprite, sprite.get_rect(center=center))


DECISION_DT = PHYSICS_DT * TICKS_PER_STEP
PLAYER_COLORS = ((255, 177, 100), (107, 220, 206))
GRID_COLORS = (
    (25, 41, 53), (124, 142, 153), (114, 152, 223), (236, 189, 93),
    (107, 220, 206), (255, 177, 100), (197, 112, 74),
)
KEYS = ((pygame.K_a, pygame.K_d, pygame.K_w),
        (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP))
STATUS = {
    "summit": "Summit reached",
    "fall": "A climber fell",
    "time_limit": "Time limit reached",
    "replay": "Recording finished",
}


class LocalGame:
    def __init__(self, env, sources=(None, None), *, seed=42, record=False, replay=None):
        self.env = env
        self.sources = sources
        self.seed = seed
        self.art = CablewayArt(env.level)
        self.record = record
        self.replay = replay
        self.running = True
        self.debug = False
        self.paused = False
        self.held = set()
        self.pending_jump = set()
        self.title_font = pygame.font.Font(None, 29)
        self.font = pygame.font.Font(None, 21)
        self.small = pygame.font.Font(None, 17)
        self.restart()

    def restart(self, checkpoint=False):
        self.observations, self.info = (
            self.env.restart_checkpoint() if checkpoint else self.env.reset(seed=self.seed)
        )
        for source in self.sources:
            if isinstance(source, RecordedController):
                source.reset()
        self.actions = (Action(), Action())
        self.result = "open"
        if self.replay is not None and not self.replay.actions:
            self.result = "replay"
        self.accumulator = 0.0
        self.pending_jump.clear()
        self.recorder = Recorder(self.env) if self.record else None

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.held.clear()
            self.pending_jump.clear()
        elif event.type == pygame.KEYUP:
            self.held.discard(event.key)
        elif event.type == pygame.KEYDOWN and event.key not in self.held:
            key = event.key
            self.held.add(key)
            if key in (pygame.K_w, pygame.K_UP):
                self.pending_jump.add(key)
            elif key == pygame.K_ESCAPE:
                self.running = False
            elif key == pygame.K_p:
                self.paused = not self.paused
                self.accumulator = 0.0
            elif key == pygame.K_n and self.paused:
                self.step()
            elif key == pygame.K_r:
                self.restart()
            elif key == pygame.K_c and self.env.practice:
                self.restart(checkpoint=True)
            elif key == pygame.K_F1:
                self.debug = not self.debug

    def advance(self, seconds):
        if self.paused or self.result != "open":
            return
        self.accumulator += min(seconds, 0.15)
        while self.accumulator >= DECISION_DT and self.result == "open":
            self.accumulator -= DECISION_DT
            self.step()

    def step(self):
        if self.result != "open":
            return
        keyboard = tuple(
            Action(int(right in self.held) - int(left in self.held),
                   jump in self.held or jump in self.pending_jump)
            for left, right, jump in KEYS
        )
        self.pending_jump.clear()
        if self.replay is None:
            self.actions = resolve_actions(self.sources, self.observations, keyboard)
        else:
            self.actions = self.replay.actions[self.info["steps"]]
        result = self.env.step(self.actions)
        self.observations, _, _, _, self.info = result
        self.result = outcome(result)
        if self.recorder is not None:
            self.recorder.append(self.actions, result)
        if (self.replay is not None and self.result == "open"
                and self.info["steps"] == len(self.replay.actions)):
            self.result = "replay"

    def draw(self, surface):
        width, height = surface.get_size()
        state = self.env.debug_state()
        players = state["players"]
        center_x = sum(p[0] for p in players) / 2
        center_y = sum(p[1] for p in players) / 2
        dx, dy = (abs(players[1][axis] - players[0][axis]) for axis in (0, 1))
        scale = min(2.2, width / (dx + 140), max(1, height - 80) / (dy + 135))

        def point(x, y):
            return (round(width / 2 + (x - center_x) * scale),
                    round(height * 0.51 - (y - center_y) * scale))

        def box(rect):
            left, bottom, right, top = rect
            x, y = point(left, top)
            end_x, end_y = point(right, bottom)
            return pygame.Rect(x, y, end_x - x, end_y - y)

        self.art.draw_background(surface, center_x, center_y)
        viewport = surface.get_rect()
        for terrain in self.env.terrain:
            rect = box(terrain)
            self.art.draw_platform(surface, rect, scale)
            if self.debug and rect.colliderect(viewport):
                pygame.draw.rect(surface, (129, 206, 162), rect, 1)
        for index, region in enumerate(self.env.checkpoints):
            color = (137, 200, 248) if self.info["checkpoint"] >= index else (78, 119, 163)
            pygame.draw.rect(surface, color, box(region), 2, border_radius=4)
        if self.env.summit:
            pygame.draw.rect(surface, GRID_COLORS[3], box(self.env.summit), 3, border_radius=4)
        for index, gate in enumerate(self.env.closed_gates):
            barrier = box(gate["barrier"])
            if barrier.colliderect(viewport):
                plate = box(gate["plate"])
                approach = box(gate["approach"])
                self.art.draw_gate(surface, barrier)
                if self.debug:
                    pygame.draw.rect(surface, GRID_COLORS[6], barrier, 1)
                pygame.draw.rect(surface, GRID_COLORS[4], plate, 2, border_radius=4)
                pygame.draw.rect(surface, GRID_COLORS[5], approach, 2, border_radius=4)
                if index == 0:
                    progress = state["gate_progress"] / (1 if gate.get("jump") else GATE_HOLD_STEPS)
                    pygame.draw.rect(surface, GRID_COLORS[4],
                                     (plate.left, plate.bottom - 4, round(plate.width * progress), 4))
                    instruction = "jumps" if gate.get("jump") else "pushes"
                    label = f"One waits on the plate. The other {instruction} at the gate."
                    label_width, label_height = self.font.size(label)
                    hint = pygame.Rect(0, 0, label_width + 24, label_height + 12)
                    hint.center = (width // 2, 118)
                    pygame.draw.rect(surface, (14, 24, 33), hint, border_radius=6)
                    self._text(surface, label, hint.center, self.font, centered=True)
        for start, end in state["link_segments"]:
            a, b = point(*start), point(*end)
            pygame.draw.line(surface, (28, 35, 42), a, b, max(3, round(6 * scale)))
            pygame.draw.line(surface, (199, 186, 150), a, b, max(2, round(3 * scale)))
            pygame.draw.circle(surface, (240, 215, 166), a, max(1, round(2 * scale)))
        if self.debug:
            for x, y in state["chain_contacts"]:
                pygame.draw.circle(surface, (255, 85, 122), point(x, y), 4)
            for player in players:
                for row in range(-GRID_RADIUS, GRID_RADIUS + 1):
                    for col in range(-GRID_RADIUS, GRID_RADIUS + 1):
                        pygame.draw.circle(
                            surface, (142, 171, 186),
                            point(player[0] + col * GRID_CELL, player[1] + row * GRID_CELL), 1,
                        )
        centers = tuple(point(*player[:2]) for player in players)
        radius = max(1, round(PLAYER_RADIUS * scale))
        overlap = dx * dx + dy * dy < (2 * PLAYER_RADIUS) ** 2
        for index, center in enumerate(centers):
            self.art.draw_player(surface, index, center, radius)
            if self.debug:
                pygame.draw.circle(surface, PLAYER_COLORS[index], center, radius, 1)
        if overlap or self.debug:
            for index, center in enumerate(centers):
                marker = (center[0] + (2 * index - 1) * (radius + 10), center[1] - radius)
                pygame.draw.circle(surface, (14, 24, 33), marker, 10)
                self._text(surface, str(index + 1), marker, self.small,
                           color=PLAYER_COLORS[index], centered=True)

        pygame.draw.rect(surface, (14, 24, 33), (0, 0, width, 44))
        self._text(surface, "CHAINCLIMB", (18, 12), self.title_font)
        self._text(surface, self.env.level.replace("_", " ").title(), (187, 15), self.font)
        if self.env.endless:
            label = (f"Sections {self.info['sections_cleared']}  ·  Gates {self.info['gates_cleared']}"
                     f"  ·  Distance {self.info['distance']:.0f}")
            self._text(surface, label, (width // 2, 22), self.font, centered=True)
        elif self.info["progress"] >= 0:
            progress = self.info["progress"]
            self._text(surface, f"Completion {int(progress * 100)}%",
                       (width // 2, 16), self.font, centered=True)
            bar = pygame.Rect(width // 2 - 70, 34, 140, 4)
            pygame.draw.rect(surface, (51, 70, 84), bar, border_radius=2)
            fill = bar.copy()
            fill.width = round(bar.width * progress)
            pygame.draw.rect(surface, GRID_COLORS[4], fill, border_radius=2)
        if self.env.practice:
            self._text(surface, "Practice", (width - 83, 15), self.font, color=(137, 200, 248))
        elif self.recorder:
            self._text(surface, "Recording", (width - 99, 15), self.font, color=(255, 177, 100))
        if self.result != "open" or self.paused:
            label = STATUS.get(self.result, "Paused")
            banner = pygame.Rect(width // 2 - 140, 57, 280, 48)
            pygame.draw.rect(surface, (14, 24, 33), banner, border_radius=7)
            self._text(surface, label, banner.center, self.title_font, centered=True)
        if self.debug:
            self._observations(surface)
        pygame.draw.rect(surface, (14, 24, 33), (0, height - 35, width, 35))
        controls = "P1  A/D/W     P2  Left/Right/Up     P  Pause     N  Step     R  Restart     F1  Debug"
        if self.env.practice:
            controls += "     C  Checkpoint"
        self._text(surface, controls, (16, height - 24), self.small)

    def _observations(self, surface):
        width, height = surface.get_size()
        for index, (obs, action) in enumerate(zip(self.observations, self.actions)):
            x = 12 if index == 0 else width - 240
            y = height - 265
            pygame.draw.rect(surface, (14, 24, 33), (x, y, 228, 217), border_radius=6)
            self._text(surface, f"Player {index + 1} observation", (x + 10, y + 9), self.font,
                       color=PLAYER_COLORS[index])
            readings = [
                f"Partner offset  x {obs.partner_position[0]:+.1f}  y {obs.partner_position[1]:+.1f}",
                f"Action  {action.move:+d} / jump {int(action.jump)}",
                f"Ground  {int(obs.grounded)}     Last jump  {int(obs.previous_jump)}",
                f"Velocity  {format_pair(obs.velocity)}",
                f"Partner velocity  {format_pair(obs.partner_velocity)}",
                f"Partner ground  {int(obs.partner_grounded)}",
                f"Chain  {format_pair(obs.chain_direction, 2)}",
                f"Pull  {obs.chain_pull:.1f}",
            ]
            if obs.progress >= 0:
                readings.append(f"Completion  {obs.progress:.3f}")
            for line, reading in enumerate(readings):
                color = PLAYER_COLORS[1 - index] if line == 0 else (224, 231, 234)
                self._text(surface, reading, (x + 10, y + 34 + line * 15), self.small, color=color)
            for row, values in enumerate(obs.terrain):
                for col, value in enumerate(values):
                    pygame.draw.rect(surface, GRID_COLORS[value],
                                     (x + 155 + col * 8, y + 149 + row * 8, 7, 7))
            pygame.draw.rect(surface, PLAYER_COLORS[index],
                             (x + 179, y + 173, 7, 7), 1)
            dx, dy = obs.partner_position
            grid_scale = 8 / GRID_CELL
            partner = (round(x + 182 + dx * grid_scale), round(y + 176 - dy * grid_scale))
            if x + 155 <= partner[0] < x + 211 and y + 149 <= partner[1] < y + 205:
                pygame.draw.circle(surface, PLAYER_COLORS[1 - index], partner, 3)

    @staticmethod
    def _text(surface, value, position, font, color=(224, 231, 234), centered=False):
        text = font.render(value, True, color)
        surface.blit(text, text.get_rect(center=position) if centered else position)


def format_pair(pair, decimals=0):
    return " / ".join(f"{value:+.{decimals}f}" for value in pair)


def run_local(env, sources=(None, None), *, seed=42, record_path=None, replay=None):
    pygame.display.init()
    pygame.font.init()
    try:
        surface = pygame.display.set_mode((1100, 700), pygame.RESIZABLE)
        pygame.display.set_caption("ChainClimb")
        game = LocalGame(env, sources, seed=seed, record=record_path is not None, replay=replay)
        clock = pygame.time.Clock()
        while game.running:
            elapsed = clock.tick(90) / 1000
            for event in pygame.event.get():
                game.handle_event(event)
            if game.running:
                game.advance(elapsed)
                game.draw(surface)
                pygame.display.flip()
        if game.recorder is not None:
            game.recorder.finish().save(record_path)
    finally:
        pygame.quit()
