import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from chainclimb import Action, ChainClimb
from chainclimb.benchmark import benchmark
from chainclimb.controllers import RecordedController, choose_action
from chainclimb.local import LocalGame
from chainclimb.replay import Recorder


def key(game, type_, value):
    game.handle_event(pygame.event.Event(type_, key=value))


def test_local_keyboard_callable_pause_single_step_and_render():
    pygame.display.init()
    pygame.font.init()
    try:
        surface = pygame.display.set_mode((900, 600))
        with ChainClimb("tower_01", practice=True) as env:
            game = LocalGame(env, (None, choose_action), seed=42)
            key(game, pygame.KEYDOWN, pygame.K_d)
            game.advance(0.04)
            assert game.actions == (Action(1), Action(1))
            assert game.info["steps"] == 1
            key(game, pygame.KEYUP, pygame.K_d)
            key(game, pygame.KEYDOWN, pygame.K_p)
            game.advance(0.1)
            assert game.info["steps"] == 1
            key(game, pygame.KEYDOWN, pygame.K_n)
            assert game.info["steps"] == 2
            assert game.actions == (Action(), Action(1))
            key(game, pygame.KEYDOWN, pygame.K_F1)
            game.draw(surface)
            assert game.debug
            key(game, pygame.KEYDOWN, pygame.K_c)
            assert game.info["steps"] == 0
    finally:
        pygame.quit()


def test_recorded_controller_uses_its_slot_and_rewinds():
    with ChainClimb() as env:
        observations, _ = env.reset(seed=0)
        recorder = Recorder(env)
        actions = (Action(1), Action(-1))
        recorder.append(actions, env.step(actions))
        controller = RecordedController(recorder.finish(), 1)
        assert controller(observations[1]) == Action(-1)
        assert controller(observations[1]) == Action()
        controller.reset()
        assert controller(observations[1]) == Action(-1)


def test_benchmark_counts_all_environments_and_ticks():
    result = benchmark("lab", environments=3, steps=5)
    assert result["controller_steps"] == 15
    assert result["physics_ticks"] == 60
    assert result["environments"] == 3
    assert result["steps_per_second"] > 0
    assert result["machine"]["python"]


@pytest.mark.parametrize("level", ["tower_01", "tower_02", "tower_03"])
def test_full_tower_through_pygame_key_events(level):
    from chainclimb.local import KEYS
    from examples.summit_route import ROUTES

    route = ROUTES[level]

    pygame.font.init()
    try:
        with ChainClimb(level) as env:
            game = LocalGame(env, seed=42, record=True)
            pressed = set()
            for actions in route():
                desired = set()
                for action, (left, right, jump) in zip(actions, KEYS):
                    if action.move:
                        desired.add(left if action.move < 0 else right)
                    if action.jump:
                        desired.add(jump)
                for released in pressed - desired:
                    key(game, pygame.KEYUP, released)
                for down in desired - pressed:
                    key(game, pygame.KEYDOWN, down)
                pressed = desired
                game.advance(1 / 30)
                assert game.actions == actions
            assert game.result == "summit"
            assert game.recorder.finish().outcome == "summit"
    finally:
        pygame.font.quit()


@pytest.mark.parametrize("slot", [0, 1])
def test_keyboard_jump_hold_adds_clear_height_with_idle_partner(slot):
    from chainclimb.local import DECISION_DT, KEYS

    def peak(held_steps):
        with ChainClimb("tower_01") as env:
            game = LocalGame(env)
            for _ in range(15):
                game.advance(DECISION_DT)
            jump_key = KEYS[slot][2]
            key(game, pygame.KEYDOWN, jump_key)
            heights = []
            for index in range(60):
                if index == held_steps:
                    key(game, pygame.KEYUP, jump_key)
                game.advance(DECISION_DT)
                heights.append(env.debug_state()["players"][slot][1])
            return max(heights)

    pygame.font.init()
    try:
        tap, short_hold, full_hold = (peak(steps) for steps in (1, 4, 10))
        assert tap + 8 < short_hold
        assert tap + 20 < full_hold
        assert short_hold < full_hold
    finally:
        pygame.font.quit()


def test_observations_and_debug_show_the_same_partner_offset(monkeypatch):
    pygame.font.init()
    try:
        with ChainClimb("lab") as env:
            game = LocalGame(env)
            for _ in range(15):
                game.step()
            key(game, pygame.KEYDOWN, pygame.K_UP)
            for _ in range(6):
                game.step()

            first, second = env.debug_state()["players"]
            expected = second[0] - first[0], second[1] - first[1]
            assert expected[1] > 10
            assert game.observations[0].partner_position == pytest.approx(expected)
            assert game.observations[1].partner_position == pytest.approx(tuple(-v for v in expected))

            labels = []
            monkeypatch.setattr(game, "_text", lambda surface, label, *args, **kwargs: labels.append(label))
            game._observations(pygame.Surface((900, 600)))
            assert f"Partner offset  x {expected[0]:+.1f}  y {expected[1]:+.1f}" in labels
            assert f"Partner offset  x {-expected[0]:+.1f}  y {-expected[1]:+.1f}" in labels
    finally:
        pygame.font.quit()
