"""A lightweight, paged Pygame monitor for independent rollouts."""

from math import ceil, sqrt
from random import Random
from time import perf_counter

import pygame

from .batch import RolloutBatch
from .local import PLAYER_COLORS
from .simulation import Action


def demo_policy(seed):
    random = Random(seed)

    def choose(batch):
        return tuple(tuple(Action(
            move=random.choice((0, 1, 1, 1)),
            jump=random.random() < (0.33 if observation.previous_jump else 0.075),
        ) for observation in pair) for pair in batch)

    return choose


def format_progress(value, endless):
    return f"{value:,.0f} u" if endless else f"{value:.0%}"


def draw_tile(surface, slot, index, font):
    width, height = surface.get_size()
    state = slot.env.debug_state()
    players = state["players"]
    cx, cy = (sum(player[axis] for player in players) / 2 for axis in (0, 1))
    scale = min(width / 230, (height - 40) / 160)

    def point(x, y):
        return (round(width / 2 + (x - cx) * scale),
                round(height * 0.55 - (y - cy) * scale))

    def rect(bounds):
        left, bottom, right, top = bounds
        x, y = point(left, top)
        end_x, end_y = point(right, bottom)
        return pygame.Rect(x, y, end_x - x, end_y - y)

    surface.fill((24, 40, 53))
    for terrain in slot.env.terrain:
        platform = rect(terrain)
        pygame.draw.rect(surface, (84, 103, 111), platform)
        pygame.draw.line(surface, (180, 192, 185), platform.topleft, platform.topright)
    if slot.env.summit is not None:
        pygame.draw.rect(surface, (226, 193, 106), rect(slot.env.summit), 1)
    for gate in slot.env.closed_gates:
        pygame.draw.rect(surface, (205, 145, 82), rect(gate["barrier"]))
    for start, end in state["link_segments"]:
        pygame.draw.line(surface, (183, 174, 151), point(*start), point(*end), 2)
    for player, color in zip(players, PLAYER_COLORS, strict=True):
        pygame.draw.circle(surface, color, point(*player[:2]), max(2, round(14 * scale)))

    pygame.draw.rect(surface, (14, 24, 33), (0, 0, width, 23))
    pygame.draw.rect(surface, (14, 24, 33), (0, height - 24, width, 24))
    current = format_progress(slot.progress, slot.env.endless)
    best = format_progress(slot.best, slot.env.endless)
    surface.blit(font.render(f"#{index + 1}  ·  Episode {slot.episodes + 1}", True,
                             (224, 235, 240)), (6, 4))
    surface.blit(font.render(f"{current}  ·  Best {best}", True, (147, 222, 207)),
                 (6, height - 20))


def run_rollouts(level, count, *, seed, max_steps, tiles, fps, policy=None, on_step=None):
    choose = policy if policy is not None else demo_policy(seed)
    pygame.display.init()
    pygame.font.init()
    try:
        screen = pygame.display.set_mode((1200, 800), pygame.RESIZABLE)
        pygame.display.set_caption("ChainClimb Rollouts")
        font = pygame.font.Font(None, 19)
        title = pygame.font.Font(None, 25)
        page = 0
        page_count = ceil(count / tiles)
        paused = False
        running = True
        rate = 0
        rate_since = perf_counter()
        rate_decisions = 0
        with RolloutBatch(level, count, seed=seed, max_steps=max_steps) as batch:
            while running:
                frame_start = perf_counter()
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                    elif event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            running = False
                        elif event.key == pygame.K_SPACE:
                            paused = not paused
                        elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                            page = (page + (1 if event.key == pygame.K_RIGHT else -1)) % page_count
                if not running:
                    break
                if paused:
                    pygame.time.wait(max(1, 1000 // fps))
                else:
                    # Render at a capped rate while using the rest of each frame for decisions.
                    while True:
                        observations = batch.observations
                        actions = tuple(tuple(pair) for pair in choose(observations))
                        results = batch.step(actions)
                        if on_step is not None:
                            on_step(observations, actions, results)
                        if perf_counter() - frame_start >= 1 / fps:
                            break
                now = perf_counter()
                if now - rate_since >= 1:
                    rate = round((batch.decisions - rate_decisions) / (now - rate_since))
                    rate_since, rate_decisions = now, batch.decisions
                width, height = screen.get_size()
                screen.fill((10, 19, 28))
                best = format_progress(max(slot.best for slot in batch.slots), level == "tower_04")
                episodes = sum(slot.episodes for slot in batch.slots)
                summits = sum(slot.summits for slot in batch.slots)
                mode = "Demo" if policy is None else "Policy"
                status = "Paused" if paused else f"{rate:,} decisions/s"
                line = (f"{level}  ·  {mode}  ·  {count} running  ·  {episodes:,} finished"
                        f"  ·  {summits:,} summits  ·  Best {best}  ·  {status}")
                screen.blit(title.render(line, True, (234, 244, 248)), (12, 10))
                screen.blit(font.render(f"Page {page + 1}/{page_count}   ←/→ Browse   Space Pause",
                                        True, (166, 187, 199)), (12, 38))
                columns = ceil(sqrt(tiles * 1.5))
                rows = ceil(tiles / columns)
                tile_width = (width - 6) // columns - 6
                tile_height = (height - 60) // rows - 6
                if tile_width >= 24 and tile_height >= 48:
                    start = page * tiles
                    for visible, slot in enumerate(batch.slots[start:start + tiles]):
                        row, col = divmod(visible, columns)
                        area = pygame.Rect(6 + col * (tile_width + 6),
                                           60 + row * (tile_height + 6), tile_width, tile_height)
                        draw_tile(screen.subsurface(area), slot, start + visible, font)
                pygame.display.flip()
    finally:
        pygame.quit()
