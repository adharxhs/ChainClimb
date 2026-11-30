import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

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
